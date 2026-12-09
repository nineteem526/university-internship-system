import base64
import socket
from io import BytesIO
from typing import Optional

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config_loader import get_config, get_config_path, get_raw_yaml, save_config
from ..database import DATABASE_URL, get_db
from ..models import InternshipTask, TaskDocument, TaskSignup, User, WorkloadAllocation, now_local
from ..schemas import ConfigUpdateRequest
from .tasks import refresh_expired_signups

router = APIRouter(prefix="/api", tags=["系统配置与概览"])


def _detect_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    try:
        hostname = socket.gethostname()
        ip = socket.gethostbyname(hostname)
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


@router.get("/health")
def health_check():
    db_type = "sqlite" if DATABASE_URL.startswith("sqlite") else "mysql"
    return {
        "status": "ok",
        "database": db_type,
        "time": now_local().isoformat(sep=" "),
    }


@router.get("/config/workload")
def read_workload_config(_user: User = Depends(get_current_user)):
    return {
        "config": get_config(),
        "raw_yaml": get_raw_yaml(),
        "config_path": str(get_config_path()),
    }


@router.put("/config/workload")
def update_workload_config(
    payload: ConfigUpdateRequest,
    _admin: User = Depends(require_roles("admin")),
):
    try:
        saved = save_config(payload.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "message": "配置文件已更新并生效",
        "config": saved,
        "raw_yaml": get_raw_yaml(),
    }


@router.get("/system/mobile-qr")
def get_mobile_qr(
    request: Request,
    format: Optional[str] = Query(default="json"),
):
    lan_ip = _detect_lan_ip()
    port = request.url.port or 8000
    scheme = request.url.scheme or "http"
    mobile_url = f"{scheme}://{lan_ip}:{port}/m/tasks"

    img = qrcode.make(mobile_url)
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    if format == "png":
        return StreamingResponse(buf, media_type="image/png")

    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "url": mobile_url,
        "local_url": f"{scheme}://127.0.0.1:{port}/m/tasks",
        "qr_data_url": f"data:image/png;base64,{b64}",
    }


@router.get("/dashboard/stats")
def dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    refresh_expired_signups(db)
    all_tasks = db.query(InternshipTask).order_by(InternshipTask.semester.desc(), InternshipTask.id.desc()).all()
    status_counts = {"open_signup": 0, "pending_audit": 0, "in_progress": 0, "completed": 0}
    for t in all_tasks:
        if t.status in status_counts:
            status_counts[t.status] += 1

    teacher_count = db.query(User).filter(User.role == "teacher").count()
    student_count = db.query(User).filter(User.role == "student").count()
    doc_count = db.query(TaskDocument).count()
    alloc_count = db.query(WorkloadAllocation).count()
    total_workload = round(
        sum(float(a.total_workload) for a in db.query(WorkloadAllocation).all()),
        2,
    )

    my_signup_count = 0
    if current_user.role == "teacher":
        my_signup_count = (
            db.query(TaskSignup)
            .filter(TaskSignup.teacher_id == current_user.id, TaskSignup.status != "cancelled")
            .count()
        )

    recent_tasks = [
        {
            "id": t.id,
            "semester": t.semester,
            "course_code": t.course_code,
            "course_name": t.course_name,
            "class_name": t.class_name,
            "student_count": t.student_count,
            "duration_weeks": t.duration_weeks,
            "status": t.status,
            "responsible_teacher_name": t.responsible_teacher.name if t.responsible_teacher else "待定",
        }
        for t in all_tasks[:8]
    ]

    return {
        "total_tasks": len(all_tasks),
        "status_counts": status_counts,
        "teacher_count": teacher_count,
        "student_count": student_count,
        "doc_count": doc_count,
        "alloc_count": alloc_count,
        "total_workload": total_workload,
        "my_signup_count": my_signup_count,
        "recent_tasks": recent_tasks,
    }
