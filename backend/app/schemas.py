from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=4, max_length=64)


class UserBrief(BaseModel):
    id: int
    username: str
    name: str
    role: str
    department: str
    title: str
    phone: str
    email: str
    class_name: str

    model_config = {"from_attributes": True}


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserBrief


class UserCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(default="123456", min_length=4, max_length=64)
    name: str = Field(..., min_length=1, max_length=64)
    role: str = Field(..., pattern="^(admin|teacher|student)$")
    department: str = "计算机与软件工程学院"
    title: str = ""
    phone: str = ""
    email: str = ""
    class_name: str = ""


class UserUpdate(BaseModel):
    name: Optional[str] = None
    department: Optional[str] = None
    title: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    class_name: Optional[str] = None
    password: Optional[str] = None


class TaskCreate(BaseModel):
    semester: str = Field(..., min_length=5, max_length=32)
    course_code: str = Field(..., min_length=1, max_length=32)
    course_name: str = Field(..., min_length=1, max_length=128)
    course_nature: str = "实践必修课"
    course_category: str = Field(..., min_length=1, max_length=128)
    internship_type: str = Field(..., min_length=1, max_length=128)
    credits: float = Field(..., gt=0)
    class_name: str = Field(..., min_length=1, max_length=128)
    student_count: int = Field(..., gt=0)
    start_week: int = Field(..., ge=1, le=30)
    duration_weeks: int = Field(..., ge=1, le=30)
    requirements: str = ""
    remark: str = ""
    signup_deadline: datetime
    previous_task_id: Optional[int] = None
    student_ids: Optional[List[int]] = None

    @field_validator("signup_deadline", mode="before")
    @classmethod
    def _strip_tz(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.replace("Z", "")
            dt = datetime.fromisoformat(v)
            return dt.replace(tzinfo=None)
        if isinstance(v, datetime) and v.tzinfo is not None:
            return v.replace(tzinfo=None)
        return v


class TaskUpdate(BaseModel):
    semester: Optional[str] = None
    course_code: Optional[str] = None
    course_name: Optional[str] = None
    course_nature: Optional[str] = None
    course_category: Optional[str] = None
    internship_type: Optional[str] = None
    credits: Optional[float] = None
    class_name: Optional[str] = None
    student_count: Optional[int] = None
    start_week: Optional[int] = None
    duration_weeks: Optional[int] = None
    requirements: Optional[str] = None
    remark: Optional[str] = None
    signup_deadline: Optional[datetime] = None
    previous_task_id: Optional[int] = None

    @field_validator("signup_deadline", mode="before")
    @classmethod
    def _strip_tz(cls, v: Any) -> Any:
        if v is None:
            return v
        if isinstance(v, str):
            v = v.replace("Z", "")
            dt = datetime.fromisoformat(v)
            return dt.replace(tzinfo=None)
        if isinstance(v, datetime) and v.tzinfo is not None:
            return v.replace(tzinfo=None)
        return v


class SignupRequest(BaseModel):
    note: str = ""


class AuditSelectRequest(BaseModel):
    teacher_id: int


class ParticipantsUpdateRequest(BaseModel):
    participant_teacher_ids: List[int] = Field(default_factory=list)


class TaskStudentsSyncRequest(BaseModel):
    student_ids: List[int] = Field(default_factory=list)


class DocCategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    parent_id: Optional[int] = None
    is_required: bool = False
    task_id: Optional[int] = None
    sort_order: int = 100


class DocCategoryUpdate(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[int] = None
    is_required: Optional[bool] = None
    sort_order: Optional[int] = None


class CopyFromPreviousRequest(BaseModel):
    source_doc_id: int
    target_category_id: Optional[int] = None
    remark: str = ""


class AttendanceEntry(BaseModel):
    student_id: int
    status: str = Field(..., pattern="^(present|late|early_leave|leave|absent)$")
    remark: str = ""


class AttendanceBatchRequest(BaseModel):
    attendance_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    session_label: str = Field(default="上午", min_length=1, max_length=64)
    records: List[AttendanceEntry]


class GradeEntry(BaseModel):
    student_id: int
    internship_score: float = Field(..., ge=0, le=100)
    comment: str = ""


class GradesBatchRequest(BaseModel):
    grades: List[GradeEntry]


class WorkloadItemSave(BaseModel):
    teacher_id: int
    role_type: str = "participant"
    personal_workload: float = Field(..., ge=0)
    remark: str = ""


class WorkloadSaveRequest(BaseModel):
    remark: str = ""
    items: Optional[List[WorkloadItemSave]] = None


class ConfigUpdateRequest(BaseModel):
    standard_class_size: Dict[str, Any]
    internship_type_rules: Dict[str, Any]
    attendance_rules: Dict[str, Any]
    grade_weights: Dict[str, Any]
