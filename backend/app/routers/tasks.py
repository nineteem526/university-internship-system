from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config_loader import get_config
from ..database import get_db
from ..models import (
    InternshipTask,
    TaskParticipant,
    TaskSignup,
    TaskStudent,
    User,
    WorkloadAllocation,
    now_local,
)
from ..schemas import ParticipantsUpdateRequest, TaskCreate, TaskStudentsSyncRequest, TaskUpdate
from ..services.similarity import recommend_previous_tasks
from ..services.workload import calculate_task_workload

router = APIRouter(prefix="/api/tasks", tags=["实习任务"])


def refresh_expired_signups(db: Session) -> None:
    now = now_local()
    expired = (
        db.query(InternshipTask)
        .filter(InternshipTask.status == "open_signup", InternshipTask.signup_deadline <= now)
        .all()
    )
    if expired:
        for t in expired:
            t.status = "pending_audit"
        db.commit()


def _serialize_task(db: Session, task: InternshipTask, current_user: User) -> Dict[str, Any]:
    signups = db.query(TaskSignup).filter(TaskSignup.task_id == task.id).all()
    active_signups = [s for s in signups if s.status != "cancelled"]
    my_signup = next((s for s in signups if s.teacher_id == current_user.id), None)

    participants = (
        db.query(TaskParticipant)
        .filter(TaskParticipant.task_id == task.id)
        .order_by(TaskParticipant.role_type.desc(), TaskParticipant.id)
        .all()
    )
    participant_list = [
        {
            "teacher_id": p.teacher_id,
            "username": p.teacher.username,
            "name": p.teacher.name,
            "title": p.teacher.title,
            "department": p.teacher.department,
            "role_type": p.role_type,
        }
        for p in participants
        if p.teacher
    ]

    prev_summary = None
    if task.previous_task:
        prev_summary = {
            "id": task.previous_task.id,
            "semester": task.previous_task.semester,
            "course_code": task.previous_task.course_code,
            "course_name": task.previous_task.course_name,
            "class_name": task.previous_task.class_name,
            "responsible_teacher_name": (
                task.previous_task.responsible_teacher.name if task.previous_task.responsible_teacher else ""
            ),
        }

    alloc = db.query(WorkloadAllocation).filter(WorkloadAllocation.task_id == task.id).first()
    student_rows_count = db.query(TaskStudent).filter(TaskStudent.task_id == task.id).count()

    now = now_local()
    can_audit = task.status == "pending_audit" or (task.status == "open_signup" and now >= task.signup_deadline)

    return {
        "id": task.id,
        "semester": task.semester,
        "course_code": task.course_code,
        "course_name": task.course_name,
        "course_nature": task.course_nature,
        "course_category": task.course_category,
        "internship_type": task.internship_type,
        "credits": task.credits,
        "class_name": task.class_name,
        "student_count": task.student_count,
        "start_week": task.start_week,
        "duration_weeks": task.duration_weeks,
        "requirements": task.requirements,
        "remark": task.remark,
        "signup_deadline": task.signup_deadline.isoformat(sep=" "),
        "previous_task_id": task.previous_task_id,
        "previous_task_summary": prev_summary,
        "responsible_teacher_id": task.responsible_teacher_id,
        "responsible_teacher_name": task.responsible_teacher.name if task.responsible_teacher else None,
        "status": task.status,
        "created_at": task.created_at.isoformat(sep=" "),
        "signup_count": len(active_signups),
        "my_signup_status": my_signup.status if my_signup else None,
        "participants": participant_list,
        "student_actual_count": student_rows_count,
        "has_workload": alloc is not None,
        "total_workload": alloc.total_workload if alloc else None,
        "can_audit": can_audit,
        "is_my_task": (
            task.responsible_teacher_id == current_user.id
            or any(p.teacher_id == current_user.id for p in participants)
        ),
    }


def _auto_attach_students(db: Session, task: InternshipTask, student_ids: Optional[List[int]]) -> None:
    if student_ids is not None:
        students = db.query(User).filter(User.role == "student", User.id.in_(student_ids)).all()
    else:
        all_students = db.query(User).filter(User.role == "student").all()
        students = [s for s in all_students if s.class_name and s.class_name in task.class_name]
    for st in students:
        db.add(
            TaskStudent(
                task_id=task.id,
                student_id=st.id,
                student_no=st.username,
                student_name=st.name,
                class_name=st.class_name,
            )
        )


@router.get("/recommend-previous")
def recommend_previous(
    semester: str = Query(...),
    course_name: str = Query(...),
    course_code: str = Query(default=""),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return recommend_previous_tasks(db, semester=semester, course_name=course_name, course_code=course_code)


@router.get("")
def list_tasks(
    semester: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
    my_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    refresh_expired_signups(db)
    q = db.query(InternshipTask)
    if semester:
        q = q.filter(InternshipTask.semester == semester)
    if status:
        q = q.filter(InternshipTask.status == status)
    if keyword:
        kw = f"%{keyword.strip()}%"
        q = q.filter(
            (InternshipTask.course_name.ilike(kw))
            | (InternshipTask.course_code.ilike(kw))
            | (InternshipTask.class_name.ilike(kw))
        )

    tasks = q.order_by(InternshipTask.semester.desc(), InternshipTask.id.desc()).all()
    result = [_serialize_task(db, t, current_user) for t in tasks]

    if my_only:
        if current_user.role == "teacher":
            result = [r for r in result if r["is_my_task"] or r["my_signup_status"] in ("applied", "selected")]
        elif current_user.role == "student":
            stu_task_ids = {
                ts.task_id
                for ts in db.query(TaskStudent).filter(TaskStudent.student_id == current_user.id).all()
            }
            result = [r for r in result if r["id"] in stu_task_ids]
    return result


@router.get("/{task_id}")
def get_task_detail(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    refresh_expired_signups(db)
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")

    data = _serialize_task(db, task, current_user)
    students = (
        db.query(TaskStudent)
        .filter(TaskStudent.task_id == task_id)
        .order_by(TaskStudent.student_no)
        .all()
    )
    data["students"] = [
        {
            "student_id": s.student_id,
            "student_no": s.student_no,
            "student_name": s.student_name,
            "class_name": s.class_name,
        }
        for s in students
    ]
    try:
        data["workload_preview"] = calculate_task_workload(task, get_config())
    except ValueError as e:
        data["workload_preview"] = {"error": str(e)}
    return data


@router.post("")
def create_task(
    payload: TaskCreate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.previous_task_id is not None:
        prev = db.query(InternshipTask).filter(InternshipTask.id == payload.previous_task_id).first()
        if not prev:
            raise HTTPException(status_code=400, detail="选择的关联上次任务不存在")

    cfg = get_config()
    if payload.course_category not in cfg["standard_class_size"]:
        raise HTTPException(status_code=400, detail=f"课程类别 [{payload.course_category}] 未在配置文件中定义")
    if payload.internship_type not in cfg["internship_type_rules"]:
        raise HTTPException(status_code=400, detail=f"实习环节类型 [{payload.internship_type}] 未在配置文件中定义")

    status_val = "pending_audit" if payload.signup_deadline <= now_local() else "open_signup"
    task = InternshipTask(
        semester=payload.semester.strip(),
        course_code=payload.course_code.strip(),
        course_name=payload.course_name.strip(),
        course_nature=payload.course_nature.strip(),
        course_category=payload.course_category,
        internship_type=payload.internship_type,
        credits=payload.credits,
        class_name=payload.class_name.strip(),
        student_count=payload.student_count,
        start_week=payload.start_week,
        duration_weeks=payload.duration_weeks,
        requirements=payload.requirements,
        remark=payload.remark,
        signup_deadline=payload.signup_deadline,
        previous_task_id=payload.previous_task_id,
        status=status_val,
        created_by=admin.id,
    )
    db.add(task)
    db.flush()
    _auto_attach_students(db, task, payload.student_ids)
    db.commit()
    db.refresh(task)
    return _serialize_task(db, task, admin)


@router.put("/{task_id}")
def update_task(
    task_id: int,
    payload: TaskUpdate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    if payload.previous_task_id is not None:
        if payload.previous_task_id == task_id:
            raise HTTPException(status_code=400, detail="不能关联任务自身")
        prev = db.query(InternshipTask).filter(InternshipTask.id == payload.previous_task_id).first()
        if not prev:
            raise HTTPException(status_code=400, detail="关联的上次任务不存在")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(task, k, v)
    if task.status in ("open_signup", "pending_audit") and task.responsible_teacher_id is None:
        task.status = "pending_audit" if task.signup_deadline <= now_local() else "open_signup"

    db.commit()
    db.refresh(task)
    return _serialize_task(db, task, admin)


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    db.delete(task)
    db.commit()
    return {"message": "实习任务已删除"}


@router.post("/{task_id}/close-signup")
def close_signup_early(
    task_id: int,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    if task.status != "open_signup":
        raise HTTPException(status_code=400, detail="当前任务不在报名中状态")
    task.signup_deadline = now_local()
    task.status = "pending_audit"
    db.commit()
    db.refresh(task)
    return _serialize_task(db, task, admin)


@router.post("/{task_id}/complete")
def complete_task(
    task_id: int,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    if current_user.role == "teacher" and task.responsible_teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="仅教务员或该任务负责教师可标记结课")
    if not task.responsible_teacher_id:
        raise HTTPException(status_code=400, detail="请先完成任务审核并确定负责教师")
    task.status = "completed"
    db.commit()
    db.refresh(task)
    return _serialize_task(db, task, current_user)


@router.get("/{task_id}/participants")
def get_participants(
    task_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    parts = (
        db.query(TaskParticipant)
        .filter(TaskParticipant.task_id == task_id)
        .order_by(TaskParticipant.role_type.desc(), TaskParticipant.id)
        .all()
    )
    return [
        {
            "teacher_id": p.teacher_id,
            "username": p.teacher.username,
            "name": p.teacher.name,
            "department": p.teacher.department,
            "title": p.teacher.title,
            "role_type": p.role_type,
        }
        for p in parts
        if p.teacher
    ]


@router.put("/{task_id}/participants")
def update_participants(
    task_id: int,
    payload: ParticipantsUpdateRequest,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    if current_user.role == "teacher" and task.responsible_teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="仅任务负责教师或教务员可选择参与教师")
    if not task.responsible_teacher_id:
        raise HTTPException(status_code=400, detail="该任务尚未审核确定负责教师")

    clean_ids = []
    for tid in payload.participant_teacher_ids:
        if tid != task.responsible_teacher_id and tid not in clean_ids:
            clean_ids.append(tid)

    if clean_ids:
        valid_teachers = db.query(User).filter(User.id.in_(clean_ids), User.role == "teacher").all()
        valid_ids = {t.id for t in valid_teachers}
        if len(valid_ids) != len(clean_ids):
            raise HTTPException(status_code=400, detail="包含无效的教师ID")

    # Ensure responsible teacher row exists
    resp_row = (
        db.query(TaskParticipant)
        .filter(TaskParticipant.task_id == task_id, TaskParticipant.teacher_id == task.responsible_teacher_id)
        .first()
    )
    if not resp_row:
        db.add(
            TaskParticipant(
                task_id=task_id,
                teacher_id=task.responsible_teacher_id,
                role_type="responsible",
                added_by=current_user.id,
            )
        )
    else:
        resp_row.role_type = "responsible"

    # Remove old participant rows (keep responsible)
    db.query(TaskParticipant).filter(
        TaskParticipant.task_id == task_id,
        TaskParticipant.teacher_id != task.responsible_teacher_id,
    ).delete(synchronize_session=False)

    for tid in clean_ids:
        db.add(
            TaskParticipant(
                task_id=task_id,
                teacher_id=tid,
                role_type="participant",
                added_by=current_user.id,
            )
        )

    db.commit()
    return get_participants(task_id=task_id, _user=current_user, db=db)


@router.get("/{task_id}/students")
def get_task_students(
    task_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    students = (
        db.query(TaskStudent)
        .filter(TaskStudent.task_id == task_id)
        .order_by(TaskStudent.student_no)
        .all()
    )
    return [
        {
            "student_id": s.student_id,
            "student_no": s.student_no,
            "student_name": s.student_name,
            "class_name": s.class_name,
        }
        for s in students
    ]


@router.put("/{task_id}/students")
def sync_task_students(
    task_id: int,
    payload: TaskStudentsSyncRequest,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    if current_user.role == "teacher":
        is_participant = (
            db.query(TaskParticipant)
            .filter(TaskParticipant.task_id == task.id, TaskParticipant.teacher_id == current_user.id)
            .first()
            is not None
        )
        if task.responsible_teacher_id != current_user.id and not is_participant:
            raise HTTPException(status_code=403, detail="仅教务员或该任务指导教师可维护学生名册")
    students = db.query(User).filter(User.role == "student", User.id.in_(payload.student_ids)).all()
    db.query(TaskStudent).filter(TaskStudent.task_id == task_id).delete(synchronize_session=False)
    for st in students:
        db.add(
            TaskStudent(
                task_id=task_id,
                student_id=st.id,
                student_no=st.username,
                student_name=st.name,
                class_name=st.class_name,
            )
        )
    db.commit()
    return get_task_students(task_id=task_id, _user=current_user, db=db)
