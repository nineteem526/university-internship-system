from typing import Any, Dict, List
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config_loader import get_config
from ..database import get_db
from ..models import (
    AttendanceRecord,
    InternshipTask,
    StudentGrade,
    TaskParticipant,
    TaskStudent,
    User,
    now_local,
)
from ..schemas import GradesBatchRequest
from ..services.grading import (
    compute_final_grade,
    compute_student_attendance_summary,
    export_grades_excel,
)

router = APIRouter(prefix="/api", tags=["成绩评定"])


def _check_task_teacher(db: Session, task: InternshipTask, user: User) -> None:
    if user.role == "admin":
        return
    if user.role != "teacher":
        raise HTTPException(status_code=403, detail="无权评定成绩")
    is_part = (
        db.query(TaskParticipant)
        .filter(TaskParticipant.task_id == task.id, TaskParticipant.teacher_id == user.id)
        .first()
        is not None
    )
    if task.responsible_teacher_id != user.id and not is_part:
        raise HTTPException(status_code=403, detail="仅教务员或该任务指导教师可录入成绩")


def _build_task_grade_rows(db: Session, task_id: int) -> Dict[str, Any]:
    cfg = get_config()
    students = (
        db.query(TaskStudent)
        .filter(TaskStudent.task_id == task_id)
        .order_by(TaskStudent.student_no)
        .all()
    )
    att_records = db.query(AttendanceRecord).filter(AttendanceRecord.task_id == task_id).all()
    att_by_stu: Dict[int, List[AttendanceRecord]] = {}
    for r in att_records:
        att_by_stu.setdefault(r.student_id, []).append(r)

    grade_rows = db.query(StudentGrade).filter(StudentGrade.task_id == task_id).all()
    grade_by_stu = {g.student_id: g for g in grade_rows}

    rows: List[Dict[str, Any]] = []
    final_scores: List[float] = []
    level_counts = {"优秀": 0, "良好": 0, "中等": 0, "及格": 0, "不及格": 0}

    for s in students:
        att_sum = compute_student_attendance_summary(att_by_stu.get(s.student_id, []), cfg)
        g = grade_by_stu.get(s.student_id)
        if g:
            final_scores.append(g.final_score)
            if g.grade_level in level_counts:
                level_counts[g.grade_level] += 1
        rows.append(
            {
                "student_id": s.student_id,
                "student_no": s.student_no,
                "student_name": s.student_name,
                "class_name": s.class_name,
                **att_sum,
                "internship_score": g.internship_score if g else None,
                "final_score": g.final_score if g else None,
                "grade_level": g.grade_level if g else "",
                "comment": g.comment if g else "",
                "updated_at": g.updated_at.isoformat(sep=" ") if g else None,
            }
        )

    graded_count = len(final_scores)
    avg_final = round(sum(final_scores) / graded_count, 2) if graded_count else 0.0
    pass_count = sum(1 for sc in final_scores if sc >= 60)
    pass_rate = round((pass_count / graded_count) * 100.0, 1) if graded_count else 0.0

    return {
        "task_id": task_id,
        "grade_weights": cfg["grade_weights"],
        "attendance_rules": cfg["attendance_rules"],
        "stats": {
            "total_students": len(students),
            "graded_count": graded_count,
            "avg_final_score": avg_final,
            "pass_rate": pass_rate,
            "level_counts": level_counts,
        },
        "rows": rows,
    }


@router.get("/tasks/{task_id}/grades")
def get_task_grades(
    task_id: int,
    _user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    return _build_task_grade_rows(db, task_id)


@router.post("/tasks/{task_id}/grades/batch")
def batch_save_grades(
    task_id: int,
    payload: GradesBatchRequest,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    _check_task_teacher(db, task, current_user)

    cfg = get_config()
    valid_student_ids = {
        s.student_id for s in db.query(TaskStudent).filter(TaskStudent.task_id == task_id).all()
    }
    att_records = db.query(AttendanceRecord).filter(AttendanceRecord.task_id == task_id).all()
    att_by_stu: Dict[int, List[AttendanceRecord]] = {}
    for r in att_records:
        att_by_stu.setdefault(r.student_id, []).append(r)

    now = now_local()
    for entry in payload.grades:
        if entry.student_id not in valid_student_ids:
            raise HTTPException(status_code=400, detail=f"学生 ID {entry.student_id} 不在本任务名单中")
        att_sum = compute_student_attendance_summary(att_by_stu.get(entry.student_id, []), cfg)
        att_score = att_sum["attendance_score"]
        res = compute_final_grade(entry.internship_score, att_score, cfg)

        existing = (
            db.query(StudentGrade)
            .filter(StudentGrade.task_id == task_id, StudentGrade.student_id == entry.student_id)
            .first()
        )
        if existing:
            existing.internship_score = round(float(entry.internship_score), 2)
            existing.attendance_score = att_score
            existing.final_score = res["final_score"]
            existing.grade_level = res["grade_level"]
            existing.comment = entry.comment
            existing.updated_by = current_user.id
            existing.updated_at = now
        else:
            db.add(
                StudentGrade(
                    task_id=task_id,
                    student_id=entry.student_id,
                    internship_score=round(float(entry.internship_score), 2),
                    attendance_score=att_score,
                    final_score=res["final_score"],
                    grade_level=res["grade_level"],
                    comment=entry.comment,
                    updated_by=current_user.id,
                    updated_at=now,
                )
            )

    db.commit()
    return _build_task_grade_rows(db, task_id)


@router.get("/tasks/{task_id}/grades/export")
def export_task_grades(
    task_id: int,
    _user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    data = _build_task_grade_rows(db, task_id)
    buf = export_grades_excel(task, data["rows"])
    filename = f"{task.semester}_{task.course_name}_综合成绩表.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
