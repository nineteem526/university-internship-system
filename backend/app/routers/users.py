from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import get_current_user, hash_password, require_roles
from ..database import get_db
from ..models import InternshipTask, StudentGrade, TaskParticipant, User, WorkloadAllocation, WorkloadItem
from ..schemas import UserBrief, UserCreate, UserUpdate

router = APIRouter(prefix="/api", tags=["用户与教师履历"])


@router.get("/users", response_model=list[UserBrief])
def list_users(
    role: Optional[str] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    if keyword:
        kw = f"%{keyword.strip()}%"
        q = q.filter((User.username.ilike(kw)) | (User.name.ilike(kw)) | (User.class_name.ilike(kw)))
    return q.order_by(User.role, User.id).all()


@router.get("/teachers", response_model=list[UserBrief])
def list_teachers(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(User).filter(User.role == "teacher").order_by(User.username).all()


@router.get("/students", response_model=list[UserBrief])
def list_students(
    class_name: Optional[str] = Query(default=None),
    _user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    q = db.query(User).filter(User.role == "student")
    if class_name:
        q = q.filter(User.class_name.ilike(f"%{class_name.strip()}%"))
    return q.order_by(User.username).all()


@router.post("/users", response_model=UserBrief)
def create_user(
    payload: UserCreate,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    exists = db.query(User).filter(User.username == payload.username.strip()).first()
    if exists:
        raise HTTPException(status_code=400, detail=f"账号 {payload.username} 已存在")
    user = User(
        username=payload.username.strip(),
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        role=payload.role,
        department=payload.department,
        title=payload.title,
        phone=payload.phone,
        email=payload.email,
        class_name=payload.class_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.put("/users/{user_id}", response_model=UserBrief)
def update_user(
    user_id: int,
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="无权修改其他用户信息")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    for field in ("name", "department", "title", "phone", "email", "class_name"):
        val = getattr(payload, field)
        if val is not None:
            setattr(user, field, val)
    if payload.password:
        user.password_hash = hash_password(payload.password)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="不能删除当前登录管理员账号")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    db.delete(user)
    db.commit()
    return {"message": "用户已删除"}


@router.get("/teachers/{teacher_id}/history")
def get_teacher_history(
    teacher_id: int,
    _user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    teacher = db.query(User).filter(User.id == teacher_id, User.role == "teacher").first()
    if not teacher:
        raise HTTPException(status_code=404, detail="教师不存在")

    participations = (
        db.query(TaskParticipant)
        .filter(TaskParticipant.teacher_id == teacher_id)
        .all()
    )
    role_by_task = {p.task_id: p.role_type for p in participations}

    resp_tasks = (
        db.query(InternshipTask)
        .filter(InternshipTask.responsible_teacher_id == teacher_id)
        .all()
    )
    for t in resp_tasks:
        role_by_task.setdefault(t.id, "responsible")

    task_ids = list(role_by_task.keys())
    if not task_ids:
        return {
            "teacher": UserBrief.model_validate(teacher),
            "stats": {
                "total_tasks": 0,
                "responsible_count": 0,
                "participant_count": 0,
                "completed_count": 0,
                "total_students": 0,
                "total_workload": 0.0,
            },
            "history": [],
        }

    tasks = (
        db.query(InternshipTask)
        .filter(InternshipTask.id.in_(task_ids))
        .order_by(InternshipTask.semester.desc(), InternshipTask.id.desc())
        .all()
    )

    allocations = (
        db.query(WorkloadAllocation)
        .filter(WorkloadAllocation.task_id.in_(task_ids))
        .all()
    )
    alloc_by_task = {a.task_id: a for a in allocations}
    alloc_ids = [a.id for a in allocations]
    workload_by_alloc = {}
    if alloc_ids:
        items = (
            db.query(WorkloadItem)
            .filter(WorkloadItem.allocation_id.in_(alloc_ids), WorkloadItem.teacher_id == teacher_id)
            .all()
        )
        workload_by_alloc = {it.allocation_id: it.personal_workload for it in items}

    history = []
    responsible_count = 0
    participant_count = 0
    completed_count = 0
    total_students = 0
    total_workload = 0.0

    for t in tasks:
        rtype = "responsible" if t.responsible_teacher_id == teacher_id else role_by_task.get(t.id, "participant")
        if rtype == "responsible":
            responsible_count += 1
        else:
            participant_count += 1
        if t.status == "completed":
            completed_count += 1
        total_students += t.student_count

        alloc = alloc_by_task.get(t.id)
        p_workload = workload_by_alloc.get(alloc.id) if alloc else None
        if p_workload is not None:
            total_workload = round(total_workload + float(p_workload), 2)

        grades = db.query(StudentGrade).filter(StudentGrade.task_id == t.id).all()
        avg_score = round(sum(g.final_score for g in grades) / len(grades), 2) if grades else None

        history.append(
            {
                "task_id": t.id,
                "semester": t.semester,
                "course_code": t.course_code,
                "course_name": t.course_name,
                "course_category": t.course_category,
                "class_name": t.class_name,
                "student_count": t.student_count,
                "duration_weeks": t.duration_weeks,
                "role_type": rtype,
                "role_label": "负责教师" if rtype == "responsible" else "参与教师",
                "status": t.status,
                "personal_workload": p_workload,
                "avg_final_score": avg_score,
            }
        )

    return {
        "teacher": UserBrief.model_validate(teacher),
        "stats": {
            "total_tasks": len(tasks),
            "responsible_count": responsible_count,
            "participant_count": participant_count,
            "completed_count": completed_count,
            "total_students": total_students,
            "total_workload": total_workload,
        },
        "history": history,
    }
