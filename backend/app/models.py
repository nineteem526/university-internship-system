from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def now_local() -> datetime:
    return datetime.now().replace(microsecond=0)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # admin / teacher / student
    department: Mapped[str] = mapped_column(String(128), default="计算机与软件工程学院")
    title: Mapped[str] = mapped_column(String(64), default="")
    phone: Mapped[str] = mapped_column(String(32), default="")
    email: Mapped[str] = mapped_column(String(128), default="")
    class_name: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)


class InternshipTask(Base):
    __tablename__ = "internship_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    semester: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    course_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    course_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    course_nature: Mapped[str] = mapped_column(String(64), default="实践必修课")
    course_category: Mapped[str] = mapped_column(String(128), nullable=False)
    internship_type: Mapped[str] = mapped_column(String(128), nullable=False)
    credits: Mapped[float] = mapped_column(Float, default=1.0)
    class_name: Mapped[str] = mapped_column(String(128), nullable=False)
    student_count: Mapped[int] = mapped_column(Integer, nullable=False)
    start_week: Mapped[int] = mapped_column(Integer, default=1)
    duration_weeks: Mapped[int] = mapped_column(Integer, default=1)
    requirements: Mapped[str] = mapped_column(Text, default="")
    remark: Mapped[str] = mapped_column(Text, default="")
    signup_deadline: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    previous_task_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("internship_tasks.id", ondelete="SET NULL"), nullable=True
    )
    responsible_teacher_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default="open_signup", index=True
    )  # open_signup / pending_audit / in_progress / completed
    created_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)

    previous_task: Mapped[Optional["InternshipTask"]] = relationship("InternshipTask", remote_side=[id], post_update=True)
    responsible_teacher: Mapped[Optional[User]] = relationship("User", foreign_keys=[responsible_teacher_id])
    signups: Mapped[list["TaskSignup"]] = relationship("TaskSignup", back_populates="task", cascade="all, delete-orphan")
    participants: Mapped[list["TaskParticipant"]] = relationship(
        "TaskParticipant", back_populates="task", cascade="all, delete-orphan"
    )


class TaskSignup(Base):
    __tablename__ = "task_signups"
    __table_args__ = (UniqueConstraint("task_id", "teacher_id", name="uq_signup_task_teacher"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("internship_tasks.id", ondelete="CASCADE"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="applied")  # applied / selected / rejected / cancelled
    applied_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)
    audited_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    task: Mapped[InternshipTask] = relationship("InternshipTask", back_populates="signups")
    teacher: Mapped[User] = relationship("User", foreign_keys=[teacher_id])


class TaskParticipant(Base):
    __tablename__ = "task_participants"
    __table_args__ = (UniqueConstraint("task_id", "teacher_id", name="uq_participant_task_teacher"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("internship_tasks.id", ondelete="CASCADE"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_type: Mapped[str] = mapped_column(String(32), default="participant")  # responsible / participant
    added_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)

    task: Mapped[InternshipTask] = relationship("InternshipTask", back_populates="participants")
    teacher: Mapped[User] = relationship("User", foreign_keys=[teacher_id])


class DocCategory(Base):
    __tablename__ = "doc_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    parent_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("doc_categories.id", ondelete="CASCADE"), nullable=True
    )
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=True)
    task_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("internship_tasks.id", ondelete="CASCADE"), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=100)
    created_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)


class TaskDocument(Base):
    __tablename__ = "task_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("internship_tasks.id", ondelete="CASCADE"), nullable=False)
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("doc_categories.id", ondelete="CASCADE"), nullable=False)
    uploader_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    mime_type: Mapped[str] = mapped_column(String(128), default="application/octet-stream")
    source_doc_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    remark: Mapped[str] = mapped_column(Text, default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)

    uploader: Mapped[Optional[User]] = relationship("User", foreign_keys=[uploader_id])
    category: Mapped[DocCategory] = relationship("DocCategory", foreign_keys=[category_id])


class TaskStudent(Base):
    __tablename__ = "task_students"
    __table_args__ = (UniqueConstraint("task_id", "student_id", name="uq_task_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("internship_tasks.id", ondelete="CASCADE"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    student_no: Mapped[str] = mapped_column(String(64), nullable=False)
    student_name: Mapped[str] = mapped_column(String(64), nullable=False)
    class_name: Mapped[str] = mapped_column(String(64), nullable=False)

    student: Mapped[User] = relationship("User", foreign_keys=[student_id])


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("task_id", "student_id", "attendance_date", "session_label", name="uq_attendance_slot"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("internship_tasks.id", ondelete="CASCADE"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    attendance_date: Mapped[str] = mapped_column(String(20), nullable=False)
    session_label: Mapped[str] = mapped_column(String(64), default="上午")
    status: Mapped[str] = mapped_column(String(20), default="present")  # present / late / early_leave / leave / absent
    remark: Mapped[str] = mapped_column(Text, default="")
    recorded_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)


class StudentGrade(Base):
    __tablename__ = "student_grades"
    __table_args__ = (UniqueConstraint("task_id", "student_id", name="uq_grade_task_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("internship_tasks.id", ondelete="CASCADE"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    internship_score: Mapped[float] = mapped_column(Float, nullable=False)
    attendance_score: Mapped[float] = mapped_column(Float, nullable=False)
    final_score: Mapped[float] = mapped_column(Float, nullable=False)
    grade_level: Mapped[str] = mapped_column(String(16), nullable=False)
    comment: Mapped[str] = mapped_column(Text, default="")
    updated_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)


class WorkloadAllocation(Base):
    __tablename__ = "workload_allocations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("internship_tasks.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    total_workload: Mapped[float] = mapped_column(Float, nullable=False)
    standard_n: Mapped[float] = mapped_column(Float, nullable=False)
    formula_desc: Mapped[str] = mapped_column(String(255), nullable=False)
    remark: Mapped[str] = mapped_column(Text, default="")
    generated_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)

    task: Mapped[InternshipTask] = relationship("InternshipTask", foreign_keys=[task_id])
    items: Mapped[list["WorkloadItem"]] = relationship(
        "WorkloadItem", back_populates="allocation", cascade="all, delete-orphan"
    )


class WorkloadItem(Base):
    __tablename__ = "workload_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    allocation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("workload_allocations.id", ondelete="CASCADE"), nullable=False
    )
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_type: Mapped[str] = mapped_column(String(32), default="participant")
    ratio: Mapped[float] = mapped_column(Float, default=1.0)
    personal_workload: Mapped[float] = mapped_column(Float, nullable=False)
    remark: Mapped[str] = mapped_column(Text, default="")

    allocation: Mapped[WorkloadAllocation] = relationship("WorkloadAllocation", back_populates="items")
    teacher: Mapped[User] = relationship("User", foreign_keys=[teacher_id])
