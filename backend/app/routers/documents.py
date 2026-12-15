import mimetypes
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import BASE_DIR, get_db
from ..models import DocCategory, InternshipTask, TaskDocument, TaskParticipant, User
from ..schemas import CopyFromPreviousRequest, DocCategoryCreate, DocCategoryUpdate
from ..settings import get_upload_root

router = APIRouter(prefix="/api", tags=["实习文档与分类"])

UPLOAD_ROOT = get_upload_root()


def _to_stored_path(path: Path) -> str:
    if path.is_relative_to(UPLOAD_ROOT):
        return f"uploads/{path.relative_to(UPLOAD_ROOT).as_posix()}"
    if path.is_relative_to(BASE_DIR):
        return path.relative_to(BASE_DIR).as_posix()
    return str(path)


def _resolve_stored_path(stored_path: str) -> Path:
    p = Path(stored_path)
    if p.is_absolute():
        return p
    if stored_path.startswith("uploads/"):
        rel = stored_path[len("uploads/") :]
        cand = UPLOAD_ROOT / rel
        if cand.exists():
            return cand
    cand_root = UPLOAD_ROOT / stored_path
    if cand_root.exists():
        return cand_root
    return BASE_DIR / p


def _can_access_task_documents(db: Session, task: Optional[InternshipTask], user: User) -> bool:
    if task is None:
        return False
    if user.role == "admin":
        return True
    if user.role != "teacher":
        return False
    if task.responsible_teacher_id == user.id:
        return True
    return db.query(TaskParticipant).filter(
        TaskParticipant.task_id == task.id, TaskParticipant.teacher_id == user.id
    ).first() is not None


def _require_task_documents(db: Session, task: Optional[InternshipTask], user: User) -> None:
    # A missing object and an inaccessible object have the same response.
    if not _can_access_task_documents(db, task, user):
        raise HTTPException(status_code=404, detail="资源不存在")


def _check_task_doc_write_permission(db: Session, task: InternshipTask, user: User) -> None:
    _require_task_documents(db, task, user)


def _target_category(db: Session, category_id: int, task_id: int) -> DocCategory:
    category = db.query(DocCategory).filter(DocCategory.id == category_id).first()
    if category is None or category.task_id not in (None, task_id):
        raise HTTPException(status_code=404, detail="资源不存在")
    return category


def _serialize_doc(doc: TaskDocument, category_name: str = "") -> Dict[str, Any]:
    return {
        "id": doc.id,
        "task_id": doc.task_id,
        "category_id": doc.category_id,
        "category_name": category_name or (doc.category.name if doc.category else ""),
        "uploader_id": doc.uploader_id,
        "uploader_name": doc.uploader.name if doc.uploader else "系统",
        "file_name": doc.file_name,
        "file_size": doc.file_size,
        "mime_type": doc.mime_type,
        "source_doc_id": doc.source_doc_id,
        "remark": doc.remark,
        "uploaded_at": doc.uploaded_at.isoformat(sep=" "),
    }


@router.get("/doc-categories/tree")
def get_doc_category_tree(
    task_id: Optional[int] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = None
    if task_id is not None:
        task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
        _require_task_documents(db, task, _user)

    q = db.query(DocCategory)
    if task_id is not None:
        q = q.filter((DocCategory.task_id.is_(None)) | (DocCategory.task_id == task_id))
    else:
        q = q.filter(DocCategory.task_id.is_(None))

    categories = q.order_by(DocCategory.sort_order.asc(), DocCategory.id.asc()).all()

    docs_by_cat: Dict[int, List[Dict[str, Any]]] = {}
    prev_docs_by_cat_id: Dict[int, List[Dict[str, Any]]] = {}
    prev_docs_by_cat_name: Dict[str, List[Dict[str, Any]]] = {}
    all_prev_docs: List[Dict[str, Any]] = []

    if task is not None:
        curr_docs = (
            db.query(TaskDocument)
            .filter(TaskDocument.task_id == task.id)
            .order_by(TaskDocument.uploaded_at.desc())
            .all()
        )
        for d in curr_docs:
            docs_by_cat.setdefault(d.category_id, []).append(_serialize_doc(d))

        previous_task = db.query(InternshipTask).filter(
            InternshipTask.id == task.previous_task_id
        ).first() if task.previous_task_id else None
        if _can_access_task_documents(db, previous_task, _user):
            prev_docs = (
                db.query(TaskDocument)
                .filter(TaskDocument.task_id == task.previous_task_id)
                .order_by(TaskDocument.uploaded_at.desc())
                .all()
            )
            for pd in prev_docs:
                sd = _serialize_doc(pd)
                all_prev_docs.append(sd)
                prev_docs_by_cat_id.setdefault(pd.category_id, []).append(sd)
                if pd.category:
                    prev_docs_by_cat_name.setdefault(pd.category.name.strip(), []).append(sd)

    previous_task_accessible = bool(task and task.previous_task_id and _can_access_task_documents(
        db, db.query(InternshipTask).filter(InternshipTask.id == task.previous_task_id).first(), _user
    ))
    node_map: Dict[int, Dict[str, Any]] = {}
    for c in categories:
        # Match previous docs by category_id or same category name
        matched_prev: List[Dict[str, Any]] = []
        seen_ids: set[int] = set()
        for item in prev_docs_by_cat_id.get(c.id, []) + prev_docs_by_cat_name.get(c.name.strip(), []):
            if item["id"] not in seen_ids:
                seen_ids.add(item["id"])
                matched_prev.append(item)

        node_map[c.id] = {
            "id": c.id,
            "name": c.name,
            "parent_id": c.parent_id,
            "is_required": c.is_required,
            "is_system": c.is_system,
            "task_id": c.task_id,
            "sort_order": c.sort_order,
            "documents": docs_by_cat.get(c.id, []),
            "previous_documents": matched_prev,
            "children": [],
        }

    roots: List[Dict[str, Any]] = []
    for c in categories:
        node = node_map[c.id]
        if c.parent_id and c.parent_id in node_map:
            node_map[c.parent_id]["children"].append(node)
        else:
            roots.append(node)

    return {
        "task_id": task_id,
        "has_previous_task": bool(task and task.previous_task_id and previous_task_accessible),
        "previous_task_id": task.previous_task_id if task and previous_task_accessible else None,
        "tree": roots,
        "all_previous_documents": all_prev_docs,
    }


@router.post("/doc-categories")
def create_doc_category(
    payload: DocCategoryCreate,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    if payload.parent_id is not None:
        parent = db.query(DocCategory).filter(DocCategory.id == payload.parent_id).first()
        if not parent:
            raise HTTPException(status_code=400, detail="父级分类不存在")

    if current_user.role == "teacher":
        if payload.task_id is None:
            raise HTTPException(status_code=400, detail="教师新建分类必须关联具体实习任务")
        task = db.query(InternshipTask).filter(InternshipTask.id == payload.task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="实习任务不存在")
        _check_task_doc_write_permission(db, task, current_user)
        # Task requirement: teacher-created categories MUST be optional
        is_required = False
        is_system = False
        task_id = payload.task_id
    else:
        is_required = payload.is_required
        is_system = True
        task_id = payload.task_id

    cat = DocCategory(
        name=payload.name.strip(),
        parent_id=payload.parent_id,
        is_required=is_required,
        is_system=is_system,
        task_id=task_id,
        sort_order=payload.sort_order,
        created_by=current_user.id,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return {
        "id": cat.id,
        "name": cat.name,
        "parent_id": cat.parent_id,
        "is_required": cat.is_required,
        "is_system": cat.is_system,
        "task_id": cat.task_id,
        "sort_order": cat.sort_order,
    }


@router.put("/doc-categories/{cat_id}")
def update_doc_category(
    cat_id: int,
    payload: DocCategoryUpdate,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    cat = db.query(DocCategory).filter(DocCategory.id == cat_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="分类不存在")
    if current_user.role != "admin" and (cat.is_system or cat.created_by != current_user.id):
        raise HTTPException(status_code=403, detail="无权修改教务员预设或他人创建的分类")

    if payload.name is not None:
        cat.name = payload.name.strip()
    if payload.parent_id is not None:
        if payload.parent_id == cat_id:
            raise HTTPException(status_code=400, detail="不能将自身设为父分类")
        cat.parent_id = payload.parent_id
    if payload.sort_order is not None:
        cat.sort_order = payload.sort_order
    if payload.is_required is not None and current_user.role == "admin":
        cat.is_required = payload.is_required

    db.commit()
    db.refresh(cat)
    return {
        "id": cat.id,
        "name": cat.name,
        "parent_id": cat.parent_id,
        "is_required": cat.is_required,
        "is_system": cat.is_system,
        "task_id": cat.task_id,
        "sort_order": cat.sort_order,
    }


@router.delete("/doc-categories/{cat_id}")
def delete_doc_category(
    cat_id: int,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    cat = db.query(DocCategory).filter(DocCategory.id == cat_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="分类不存在")
    if current_user.role != "admin" and (cat.is_system or cat.created_by != current_user.id):
        raise HTTPException(status_code=403, detail="无权删除系统预设或他人创建的分类")
    db.delete(cat)
    db.commit()
    return {"message": "分类已删除"}


@router.post("/tasks/{task_id}/documents/upload")
async def upload_task_document(
    task_id: int,
    file: UploadFile = File(...),
    category_id: Optional[int] = Form(default=None),
    new_category_name: Optional[str] = Form(default=None),
    parent_category_id: Optional[int] = Form(default=None),
    remark: str = Form(default=""),
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    _require_task_documents(db, task, current_user)

    target_cat: Optional[DocCategory] = None
    if new_category_name and new_category_name.strip():
        if parent_category_id is not None:
            _target_category(db, parent_category_id, task_id)
        target_cat = DocCategory(
            name=new_category_name.strip(),
            parent_id=parent_category_id,
            is_required=False,  # Teacher-created (or inline) category is optional
            is_system=(current_user.role == "admin"),
            task_id=task_id,
            sort_order=200,
            created_by=current_user.id,
        )
        db.add(target_cat)
        db.flush()
    elif category_id is not None:
        target_cat = _target_category(db, category_id, task_id)
    else:
        raise HTTPException(status_code=400, detail="请选择已有分类或输入新分类名称")

    orig_name = Path(file.filename or "document.bin").name
    ext = Path(orig_name).suffix
    task_dir = UPLOAD_ROOT / f"task_{task_id}"
    task_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = task_dir / stored_name

    content = await file.read()
    with open(stored_path, "wb") as f:
        f.write(content)

    mime = file.content_type or mimetypes.guess_type(orig_name)[0] or "application/octet-stream"
    rel_path = _to_stored_path(stored_path)

    doc = TaskDocument(
        task_id=task_id,
        category_id=target_cat.id,
        uploader_id=current_user.id,
        file_name=orig_name,
        stored_path=rel_path,
        file_size=len(content),
        mime_type=mime,
        remark=remark,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return _serialize_doc(doc, target_cat.name)


@router.post("/tasks/{task_id}/documents/copy-from-previous")
def copy_document_from_previous(
    task_id: int,
    payload: CopyFromPreviousRequest,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    task = db.query(InternshipTask).filter(InternshipTask.id == task_id).first()
    _require_task_documents(db, task, current_user)

    src = db.query(TaskDocument).filter(TaskDocument.id == payload.source_doc_id).first()
    source_task = db.query(InternshipTask).filter(
        InternshipTask.id == src.task_id
    ).first() if src else None
    if not src or src.task_id != task.previous_task_id:
        raise HTTPException(status_code=404, detail="资源不存在")
    _require_task_documents(db, source_task, current_user)

    src_abs = _resolve_stored_path(src.stored_path)
    if not src_abs.exists():
        raise HTTPException(status_code=404, detail="源文档物理文件不存在")

    target_cat_id = payload.target_category_id
    if target_cat_id is not None:
        _target_category(db, target_cat_id, task_id)
    if target_cat_id is None:
        # Match global category or same name category for current task
        if src.category and src.category.task_id is None:
            target_cat_id = src.category_id
        elif src.category:
            same_name = (
                db.query(DocCategory)
                .filter(
                    DocCategory.name == src.category.name,
                    (DocCategory.task_id.is_(None)) | (DocCategory.task_id == task_id),
                )
                .first()
            )
            if same_name:
                target_cat_id = same_name.id
            else:
                parent = db.query(DocCategory).filter(DocCategory.id == src.category.parent_id).first()
                safe_parent_id = parent.id if parent and parent.task_id in (None, task_id) else None
                new_cat = DocCategory(
                    name=src.category.name,
                    parent_id=safe_parent_id,
                    is_required=False,
                    is_system=False,
                    task_id=task_id,
                    sort_order=200,
                    created_by=current_user.id,
                )
                db.add(new_cat)
                db.flush()
                target_cat_id = new_cat.id
        else:
            raise HTTPException(status_code=400, detail="请指定目标分类")

    ext = Path(src.file_name).suffix
    task_dir = UPLOAD_ROOT / f"task_{task_id}"
    task_dir.mkdir(parents=True, exist_ok=True)
    dst_abs = task_dir / f"{uuid.uuid4().hex}{ext}"
    shutil.copy2(src_abs, dst_abs)

    new_doc = TaskDocument(
        task_id=task_id,
        category_id=target_cat_id,
        uploader_id=current_user.id,
        file_name=src.file_name,
        stored_path=_to_stored_path(dst_abs),
        file_size=src.file_size,
        mime_type=src.mime_type,
        source_doc_id=src.id,
        remark=payload.remark or f"继承自历史文档 #{src.id}",
    )
    db.add(new_doc)
    db.commit()
    db.refresh(new_doc)
    return _serialize_doc(new_doc)


@router.get("/documents/{doc_id}/download")
def download_document(
    doc_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(TaskDocument).filter(TaskDocument.id == doc_id).first()
    task = db.query(InternshipTask).filter(InternshipTask.id == doc.task_id).first() if doc else None
    _require_task_documents(db, task, _user)
    abs_path = _resolve_stored_path(doc.stored_path)
    if not abs_path.exists():
        raise HTTPException(status_code=404, detail="文档物理文件不存在")

    encoded_name = quote(doc.file_name)
    return FileResponse(
        path=str(abs_path),
        media_type=doc.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}"},
    )


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: int,
    current_user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    doc = db.query(TaskDocument).filter(TaskDocument.id == doc_id).first()
    task = db.query(InternshipTask).filter(InternshipTask.id == doc.task_id).first() if doc else None
    _require_task_documents(db, task, current_user)

    abs_path = _resolve_stored_path(doc.stored_path)
    db.delete(doc)
    db.commit()
    if abs_path.exists():
        try:
            abs_path.unlink()
        except OSError:
            pass
    return {"message": "文档已删除"}
