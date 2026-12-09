from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import InternshipTask, TaskParticipant, TaskSignup, User, now_local
from ..schemas import AuditSelectRequest, SignupRequest
from .tasks import refresh_expired_signups

router = APIRouter(prefix="/api", tags=["任务报名与审核"])


@router.post("/tasks/{task_id}/signup")
def signup_task(
    task_id: int,
    payload: SignupRequest,
    teacher: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    refresh_expired_signups(db)
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    if task.status != "open_signup" or now_local() >= task.signup_deadline:
        raise HTTPException(status_code=400, detail="该任务报名已截止或当前不在报名阶段")

    existing = (
        db.query(TaskSignup)
        .filter(TaskSignup.task_id == task_id, TaskSignup.teacher_id == teacher.id)
        .first()
    )
    if existing:
        if existing.status == "cancelled":
            existing.status = "applied"
            existing.note = payload.note
            existing.applied_at = now_local()
            db.commit()
            db.refresh(existing)
            return {"message": "重新报名成功", "signup_id": existing.id, "status": existing.status}
        raise HTTPException(status_code=400, detail="您已报名该实习任务，请勿重复报名")

    signup = TaskSignup(
        task_id=task_id,
        teacher_id=teacher.id,
        note=payload.note,
        status="applied",
    )
    db.add(signup)
    db.commit()
    db.refresh(signup)
    return {"message": "报名成功", "signup_id": signup.id, "status": signup.status}


@router.delete("/tasks/{task_id}/signup")
def cancel_signup(
    task_id: int,
    teacher: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    refresh_expired_signups(db)
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    if task.status != "open_signup" or now_local() >= task.signup_deadline:
        raise HTTPException(status_code=400, detail="报名已截止或任务已进入审核，无法取消报名")

    signup = (
        db.query(TaskSignup)
        .filter(
            TaskSignup.task_id == task_id,
            TaskSignup.teacher_id == teacher.id,
            TaskSignup.status == "applied",
        )
        .first()
    )
    if not signup:
        raise HTTPException(status_code=404, detail="未找到可取消的报名记录")
    signup.status = "cancelled"
    db.commit()
    return {"message": "已取消报名"}


@router.get("/signups/my")
def my_signups(
    teacher: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    refresh_expired_signups(db)
    signups = (
        db.query(TaskSignup)
        .filter(TaskSignup.teacher_id == teacher.id)
        .order_by(TaskSignup.applied_at.desc())
        .all()
    )
    result = []
    for s in signups:
        t = s.task
        if not t:
            continue
        result.append(
            {
                "signup_id": s.id,
                "task_id": t.id,
                "semester": t.semester,
                "course_code": t.course_code,
                "course_name": t.course_name,
                "class_name": t.class_name,
                "student_count": t.student_count,
                "credits": t.credits,
                "duration_weeks": t.duration_weeks,
                "signup_deadline": t.signup_deadline.isoformat(sep=" "),
                "task_status": t.status,
                "signup_status": s.status,
                "note": s.note,
                "applied_at": s.applied_at.isoformat(sep=" "),
                "audited_at": s.audited_at.isoformat(sep=" ") if s.audited_at else None,
            }
        )
    return result


@router.get("/tasks/{task_id}/signups")
def list_task_signups(
    task_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    refresh_expired_signups(db)
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")

    signups = (
        db.query(TaskSignup)
        .filter(TaskSignup.task_id == task_id, TaskSignup.status != "cancelled")
        .order_by(TaskSignup.applied_at.asc())
        .all()
    )

    items = []
    for s in signups:
        t_user = s.teacher
        history_count = (
            db.query(TaskParticipant)
            .filter(TaskParticipant.teacher_id == t_user.id)
            .count()
        )
        items.append(
            {
                "id": s.id,
                "task_id": s.task_id,
                "teacher_id": t_user.id,
                "username": t_user.username,
                "teacher_name": t_user.name,
                "department": t_user.department,
                "title": t_user.title,
                "phone": t_user.phone,
                "email": t_user.email,
                "note": s.note,
                "status": s.status,
                "applied_at": s.applied_at.isoformat(sep=" "),
                "audited_at": s.audited_at.isoformat(sep=" ") if s.audited_at else None,
                "history_task_count": history_count,
            }
        )
    return items


@router.post("/tasks/{task_id}/audit")
def audit_select_responsible_teacher(
    task_id: int,
    payload: AuditSelectRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    refresh_expired_signups(db)
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")

    now = now_local()
    if task.status == "open_signup" and now < task.signup_deadline:
        raise HTTPException(
            status_code=400,
            detail="尚未到报名截止日期，请待截止后再审核（或点击“提前截止报名”）",
        )
    if task.status not in ("pending_audit", "open_signup"):
        raise HTTPException(status_code=400, detail="该任务已完成审核，当前状态不支持重复审核")

    active_signups = (
        db.query(TaskSignup)
        .filter(TaskSignup.task_id == task_id, TaskSignup.status != "cancelled")
        .all()
    )
    chosen = next((s for s in active_signups if s.teacher_id == payload.teacher_id), None)
    if not chosen:
        raise HTTPException(status_code=400, detail="所选教师未在本次任务有效报名名单中")

    for s in active_signups:
        s.status = "selected" if s.teacher_id == payload.teacher_id else "rejected"
        s.audited_at = now

    task.responsible_teacher_id = payload.teacher_id
    task.status = "in_progress"

    # Sync TaskParticipant responsible record
    db.query(TaskParticipant).filter(
        TaskParticipant.task_id == task_id,
        TaskParticipant.role_type == "responsible",
    ).delete(synchronize_session=False)

    existing_part = (
        db.query(TaskParticipant)
        .filter(TaskParticipant.task_id == task_id, TaskParticipant.teacher_id == payload.teacher_id)
        .first()
    )
    if existing_part:
        existing_part.role_type = "responsible"
    else:
        db.add(
            TaskParticipant(
                task_id=task_id,
                teacher_id=payload.teacher_id,
                role_type="responsible",
                added_by=admin.id,
            )
        )

    db.commit()
    return {
        "message": f"审核完成，已确定 {chosen.teacher.name} 为本次实习负责教师",
        "task_id": task.id,
        "responsible_teacher_id": task.responsible_teacher_id,
        "status": task.status,
    }
