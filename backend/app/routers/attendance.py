from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query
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
from ..schemas import AttendanceBatchRequest
from ..services.grading import (
    STATUS_LABELS,
    compute_student_attendance_summary,
    sync_task_grades_with_attendance,
)

router = APIRouter(prefix="/api", tags=["学生考勤"])


def _check_task_teacher(db: Session, task: InternshipTask, user: User) -> None:
    if user.role == "admin":
        return
    if user.role != "teacher":
        raise HTTPException(status_code=403, detail="无权操作考勤")
    is_part = (
        db.query(TaskParticipant)
        .filter(TaskParticipant.task_id == task.id, TaskParticipant.teacher_id == user.id)
        .first()
        is not None
    )
    if task.responsible_teacher_id != user.id and not is_part:
        raise HTTPException(status_code=403, detail="仅教务员或该任务指导教师可登记考勤")


@router.get("/tasks/{task_id}/attendance")
def get_task_attendance(
    task_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")

    cfg = get_config()
    students = (
        db.query(TaskStudent)
        .filter(TaskStudent.task_id == task_id)
        .order_by(TaskStudent.student_no)
        .all()
    )
    records = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.task_id == task_id)
        .order_by(AttendanceRecord.attendance_date.desc(), AttendanceRecord.id.asc())
        .all()
    )

    by_student: Dict[int, List[AttendanceRecord]] = {}
    session_map: Dict[tuple[str, str], List[AttendanceRecord]] = {}
    for rec in records:
        by_student.setdefault(rec.student_id, []).append(rec)
        session_map.setdefault((rec.attendance_date, rec.session_label), []).append(rec)

    stu_map = {s.student_id: s for s in students}
    sessions = []
    for (att_date, label), recs in sorted(session_map.items(), key=lambda x: (x[0][0], x[0][1]), reverse=True):
        counts = {"present": 0, "late": 0, "early_leave": 0, "leave": 0, "absent": 0}
        details = []
        for r in recs:
            counts[r.status] = counts.get(r.status, 0) + 1
            stu = stu_map.get(r.student_id)
            details.append(
                {
                    "student_id": r.student_id,
                    "student_no": stu.student_no if stu else "",
                    "student_name": stu.student_name if stu else "",
                    "class_name": stu.class_name if stu else "",
                    "status": r.status,
                    "status_label": STATUS_LABELS.get(r.status, r.status),
                    "remark": r.remark,
                }
            )
        sessions.append(
            {
                "attendance_date": att_date,
                "session_label": label,
                "total": len(recs),
                "counts": counts,
                "records": details,
            }
        )

    summaries = []
    for s in students:
        summary = compute_student_attendance_summary(by_student.get(s.student_id, []), cfg)
        summaries.append(
            {
                "student_id": s.student_id,
                "student_no": s.student_no,
                "student_name": s.student_name,
                "class_name": s.class_name,
                **summary,
            }
        )

    return {
        "task_id": task_id,
        "rules": cfg["attendance_rules"],
        "sessions": sessions,
        "summaries": summaries,
    }


@router.post("/tasks/{task_id}/attendance/batch")
def batch_save_attendance(
    task_id: int,
    payload: AttendanceBatchRequest,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    _check_task_teacher(db, task, current_user)

    valid_student_ids = {
        s.student_id for s in db.query(TaskStudent).filter(TaskStudent.task_id == task_id).all()
    }
    for entry in payload.records:
        if entry.student_id not in valid_student_ids:
            raise HTTPException(status_code=400, detail=f"学生 ID {entry.student_id} 不在本任务名单中")

    now = now_local()
    for entry in payload.records:
        existing = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.task_id == task_id,
                AttendanceRecord.student_id == entry.student_id,
                AttendanceRecord.attendance_date == payload.attendance_date,
                AttendanceRecord.session_label == payload.session_label.strip(),
            )
            .first()
        )
        if existing:
            existing.status = entry.status
            existing.remark = entry.remark
            existing.recorded_by = current_user.id
            existing.recorded_at = now
        else:
            db.add(
                AttendanceRecord(
                    task_id=task_id,
                    student_id=entry.student_id,
                    attendance_date=payload.attendance_date,
                    session_label=payload.session_label.strip(),
                    status=entry.status,
                    remark=entry.remark,
                    recorded_by=current_user.id,
                    recorded_at=now,
                )
            )

    db.flush()
    sync_task_grades_with_attendance(db, task_id)
    db.commit()
    return {"message": f"已保存 {payload.attendance_date} {payload.session_label} 共 {len(payload.records)} 条考勤记录"}


@router.delete("/tasks/{task_id}/attendance/session")
def delete_attendance_session(
    task_id: int,
    attendance_date: str = Query(...),
    session_label: str = Query(...),
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    _check_task_teacher(db, task, current_user)

    deleted = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.task_id == task_id,
            AttendanceRecord.attendance_date == attendance_date,
            AttendanceRecord.session_label == session_label,
        )
        .delete(synchronize_session=False)
    )
    if deleted == 0:
        raise HTTPException(status_code=404, detail="未找到指定考勤场次")

    db.flush()
    sync_task_grades_with_attendance(db, task_id)
    db.commit()
    return {"message": "已删除该考勤场次并重新同步综合成绩"}


@router.get("/student/my-internships")
def get_my_internships(
    student: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    cfg = get_config()
    enrollments = (
        db.query(TaskStudent)
        .filter(TaskStudent.student_id == student.id)
        .order_by(TaskStudent.task_id.desc())
        .all()
    )
    items: List[Dict[str, Any]] = []
    for enr in enrollments:
        task = db.query(InternshipTask).filter(InternshipTask.id == enr.task_id).first()
        if not task:
            continue
        recs = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.task_id == task.id, AttendanceRecord.student_id == student.id)
            .order_by(AttendanceRecord.attendance_date.desc())
            .all()
        )
        att_summary = compute_student_attendance_summary(recs, cfg)
        grade = (
            db.query(StudentGrade)
            .filter(StudentGrade.task_id == task.id, StudentGrade.student_id == student.id)
            .first()
        )
        teachers = (
            db.query(TaskParticipant)
            .filter(TaskParticipant.task_id == task.id)
            .order_by(TaskParticipant.role_type.desc())
            .all()
        )
        items.append(
            {
                "task_id": task.id,
                "semester": task.semester,
                "course_code": task.course_code,
                "course_name": task.course_name,
                "credits": task.credits,
                "class_name": task.class_name,
                "start_week": task.start_week,
                "duration_weeks": task.duration_weeks,
                "requirements": task.requirements,
                "status": task.status,
                "responsible_teacher_name": task.responsible_teacher.name if task.responsible_teacher else "待定",
                "teachers": [
                    {"name": tp.teacher.name, "role_type": tp.role_type}
                    for tp in teachers
                    if tp.teacher
                ],
                "attendance_summary": att_summary,
                "attendance_records": [
                    {
                        "attendance_date": r.attendance_date,
                        "session_label": r.session_label,
                        "status": r.status,
                        "status_label": STATUS_LABELS.get(r.status, r.status),
                        "remark": r.remark,
                    }
                    for r in recs
                ],
                "grade": (
                    {
                        "internship_score": grade.internship_score,
                        "attendance_score": grade.attendance_score,
                        "final_score": grade.final_score,
                        "grade_level": grade.grade_level,
                        "comment": grade.comment,
                        "updated_at": grade.updated_at.isoformat(sep=" "),
                    }
                    if grade
                    else None
                ),
            }
        )
    return {
        "student": {
            "id": student.id,
            "username": student.username,
            "name": student.name,
            "class_name": student.class_name,
            "department": student.department,
        },
        "grade_weights": cfg["grade_weights"],
        "internships": items,
    }
