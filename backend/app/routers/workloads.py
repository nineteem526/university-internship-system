from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config_loader import get_config
from ..database import get_db
from ..models import (
    InternshipTask,
    TaskParticipant,
    User,
    WorkloadAllocation,
    WorkloadItem,
    now_local,
)
from ..schemas import WorkloadSaveRequest
from ..services.workload import (
    build_default_items,
    calculate_task_workload,
    export_workload_excel,
)

router = APIRouter(prefix="/api", tags=["工作量分配表"])


def _get_task_teachers(db: Session, task: InternshipTask) -> List[Dict[str, Any]]:
    parts = (
        db.query(TaskParticipant)
        .filter(TaskParticipant.task_id == task.id)
        .order_by(TaskParticipant.role_type.desc(), TaskParticipant.id.asc())
        .all()
    )
    teachers = [
        {
            "teacher_id": p.teacher_id,
            "teacher_name": p.teacher.name,
            "role_type": p.role_type,
        }
        for p in parts
        if p.teacher
    ]
    if not teachers and task.responsible_teacher:
        teachers = [
            {
                "teacher_id": task.responsible_teacher.id,
                "teacher_name": task.responsible_teacher.name,
                "role_type": "responsible",
            }
        ]
    return teachers


def _serialize_allocation(alloc: WorkloadAllocation) -> Dict[str, Any]:
    task = alloc.task
    sorted_items = sorted(
        alloc.items,
        key=lambda x: (0 if x.role_type == "responsible" else 1, x.id),
    )
    teacher_names = "、".join(it.teacher.name for it in sorted_items if it.teacher)
    return {
        "allocation_id": alloc.id,
        "task_id": task.id,
        "semester": task.semester,
        "course_code": task.course_code,
        "course_name": task.course_name,
        "course_nature": task.course_nature,
        "course_category": task.course_category,
        "internship_type": task.internship_type,
        "class_name": task.class_name,
        "credits": task.credits,
        "duration_weeks": task.duration_weeks,
        "student_count": task.student_count,
        "teacher_names": teacher_names,
        "total_workload": round(float(alloc.total_workload), 2),
        "standard_n": alloc.standard_n,
        "formula_desc": alloc.formula_desc,
        "remark": alloc.remark,
        "generated_at": alloc.generated_at.isoformat(sep=" "),
        "items": [
            {
                "id": it.id,
                "teacher_id": it.teacher_id,
                "teacher_name": it.teacher.name if it.teacher else "",
                "role_type": it.role_type,
                "ratio": it.ratio,
                "personal_workload": round(float(it.personal_workload), 2),
                "remark": it.remark,
            }
            for it in sorted_items
        ],
    }


@router.get("/workloads")
def list_workloads(
    semester: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(WorkloadAllocation).join(InternshipTask, WorkloadAllocation.task_id == InternshipTask.id)
    if semester:
        q = q.filter(InternshipTask.semester == semester)
    allocs = q.order_by(InternshipTask.semester.desc(), InternshipTask.id.asc()).all()
    rows = [_serialize_allocation(a) for a in allocs]

    allocated_ids = {a.task_id for a in allocs}
    pending_q = db.query(InternshipTask).filter(
        InternshipTask.status.in_(["in_progress", "completed"]),
        InternshipTask.responsible_teacher_id.isnot(None),
    )
    if semester:
        pending_q = pending_q.filter(InternshipTask.semester == semester)
    pending_tasks = [
        {
            "id": t.id,
            "semester": t.semester,
            "course_code": t.course_code,
            "course_name": t.course_name,
            "class_name": t.class_name,
            "status": t.status,
            "responsible_teacher_name": t.responsible_teacher.name if t.responsible_teacher else "",
        }
        for t in pending_q.order_by(InternshipTask.semester.desc(), InternshipTask.id.desc()).all()
        if t.id not in allocated_ids
    ]

    return {
        "rows": rows,
        "pending_tasks": pending_tasks,
    }


@router.get("/tasks/{task_id}/workload/preview")
def preview_task_workload(
    task_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")

    cfg = get_config()
    calc = calculate_task_workload(task, cfg)
    teachers = _get_task_teachers(db, task)
    default_items = build_default_items(teachers, calc["total_workload"])
    existing = db.query(WorkloadAllocation).filter(WorkloadAllocation.task_id == task_id).first()

    return {
        "task_id": task.id,
        "semester": task.semester,
        "course_code": task.course_code,
        "course_name": task.course_name,
        "course_category": task.course_category,
        "internship_type": task.internship_type,
        "duration_weeks": task.duration_weeks,
        "student_count": task.student_count,
        "calculated": calc,
        "default_items": default_items,
        "saved_allocation": _serialize_allocation(existing) if existing else None,
    }


@router.post("/tasks/{task_id}/workload/generate")
def generate_task_workload(
    task_id: int,
    payload: WorkloadSaveRequest,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="实习任务不存在")
    if current_user.role == "teacher" and task.responsible_teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="仅教务员或任务负责教师可生成工作量分配表")

    teachers = _get_task_teachers(db, task)
    if not teachers and not payload.items:
        raise HTTPException(status_code=400, detail="尚未确定负责教师或参与教师，无法生成工作量分配表")

    cfg = get_config()
    calc = calculate_task_workload(task, cfg)
    total_workload = round(float(calc["total_workload"]), 2)

    items_to_save: List[Dict[str, Any]] = []
    if payload.items:
        sum_personal = round(sum(float(it.personal_workload) for it in payload.items), 2)
        if abs(sum_personal - total_workload) > 0.02:
            raise HTTPException(
                status_code=400,
                detail=f"各教师个人工作量之和 ({sum_personal:.2f}) 必须等于任务总工作量 ({total_workload:.2f})",
            )
        t_ids = [it.teacher_id for it in payload.items]
        valid_teachers = db.query(User).filter(User.id.in_(t_ids), User.role == "teacher").all()
        if len(valid_teachers) != len(set(t_ids)):
            raise HTTPException(status_code=400, detail="分配名单中包含无效的教师ID")

        for it in payload.items:
            pw = round(float(it.personal_workload), 2)
            items_to_save.append(
                {
                    "teacher_id": it.teacher_id,
                    "role_type": it.role_type,
                    "ratio": round(pw / total_workload, 4) if total_workload > 0 else 0.0,
                    "personal_workload": pw,
                    "remark": it.remark,
                }
            )
    else:
        items_to_save = build_default_items(teachers, total_workload)

    existing = db.query(WorkloadAllocation).filter(WorkloadAllocation.task_id == task_id).first()
    if existing:
        db.delete(existing)
        db.flush()

    alloc = WorkloadAllocation(
        task_id=task_id,
        total_workload=total_workload,
        standard_n=calc["standard_n"],
        formula_desc=calc["formula_desc"],
        remark=payload.remark,
        generated_by=current_user.id,
        generated_at=now_local(),
    )
    db.add(alloc)
    db.flush()

    for it in items_to_save:
        db.add(
            WorkloadItem(
                allocation_id=alloc.id,
                teacher_id=it["teacher_id"],
                role_type=it["role_type"],
                ratio=it["ratio"],
                personal_workload=it["personal_workload"],
                remark=it.get("remark", ""),
            )
        )

    db.commit()
    db.refresh(alloc)
    return _serialize_allocation(alloc)


@router.get("/workloads/export")
def export_workloads(
    semester: Optional[str] = Query(default=None),
    task_id: Optional[int] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(WorkloadAllocation).join(InternshipTask, WorkloadAllocation.task_id == InternshipTask.id)
    if task_id is not None:
        q = q.filter(WorkloadAllocation.task_id == task_id)
    elif semester:
        q = q.filter(InternshipTask.semester == semester)

    allocs = q.order_by(InternshipTask.semester.desc(), InternshipTask.id.asc()).all()
    if not allocs:
        raise HTTPException(status_code=404, detail="当前筛选条件下暂无已生成的工作量分配表")

    rows = [_serialize_allocation(a) for a in allocs]
    buf = export_workload_excel(rows)
    suffix = f"_{semester}" if semester else ""
    filename = f"高校实习教学工作量分配表{suffix}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
