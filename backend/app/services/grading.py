from io import BytesIO
from typing import Any, Dict, List

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from sqlalchemy.orm import Session

from ..config_loader import get_config
from ..models import AttendanceRecord, InternshipTask, StudentGrade, now_local

STATUS_LABELS = {
    "present": "出勤",
    "late": "迟到",
    "early_leave": "早退",
    "leave": "请假",
    "absent": "缺勤",
}


def compute_student_attendance_summary(
    records: List[AttendanceRecord],
    cfg: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    if cfg is None:
        cfg = get_config()
    rules = cfg["attendance_rules"]
    base_score = float(rules["base_score"])
    deductions = rules["deductions"]
    warn_ratio = float(rules.get("absent_warning_ratio", 0.333))

    counts = {
        "present": 0,
        "late": 0,
        "early_leave": 0,
        "leave": 0,
        "absent": 0,
    }
    total_deduction = 0.0
    for rec in records:
        st = rec.status if rec.status in counts else "present"
        counts[st] += 1
        total_deduction += float(deductions.get(st, 0))

    total = len(records)
    score = max(0.0, round(base_score - total_deduction, 2))
    attendance_rate = round((counts["present"] / total) * 100.0, 1) if total > 0 else 100.0
    absent_warning = bool(total > 0 and (counts["absent"] / total) >= warn_ratio)

    return {
        "total_sessions": total,
        "present_count": counts["present"],
        "late_count": counts["late"],
        "early_leave_count": counts["early_leave"],
        "leave_count": counts["leave"],
        "absent_count": counts["absent"],
        "attendance_rate": attendance_rate,
        "attendance_score": score,
        "absent_warning": absent_warning,
    }


def score_to_level(score: float) -> str:
    if score >= 90:
        return "优秀"
    if score >= 80:
        return "良好"
    if score >= 70:
        return "中等"
    if score >= 60:
        return "及格"
    return "不及格"


def compute_final_grade(
    internship_score: float,
    attendance_score: float,
    cfg: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    if cfg is None:
        cfg = get_config()
    weights = cfg["grade_weights"]
    w_intern = float(weights["internship"])
    w_attend = float(weights["attendance"])
    final_score = round(float(internship_score) * w_intern + float(attendance_score) * w_attend, 2)
    return {
        "final_score": final_score,
        "grade_level": score_to_level(final_score),
    }


def sync_task_grades_with_attendance(db: Session, task_id: int) -> None:
    cfg = get_config()
    records = db.query(AttendanceRecord).filter(AttendanceRecord.task_id == task_id).all()
    by_student: Dict[int, List[AttendanceRecord]] = {}
    for rec in records:
        by_student.setdefault(rec.student_id, []).append(rec)

    grades = db.query(StudentGrade).filter(StudentGrade.task_id == task_id).all()
    for grade in grades:
        summary = compute_student_attendance_summary(by_student.get(grade.student_id, []), cfg)
        res = compute_final_grade(grade.internship_score, summary["attendance_score"], cfg)
        grade.attendance_score = summary["attendance_score"]
        grade.final_score = res["final_score"]
        grade.grade_level = res["grade_level"]
        grade.updated_at = now_local()


def export_grades_excel(task: InternshipTask, rows: List[Dict[str, Any]]) -> BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "实习成绩汇总表"

    thin = Side(style="thin", color="8899AA")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    title_font = Font(name="Microsoft YaHei", size=14, bold=True)
    header_fill = PatternFill(start_color="D9E8F6", end_color="D9E8F6", fill_type="solid")
    header_font = Font(name="Microsoft YaHei", size=10, bold=True)
    body_font = Font(name="Microsoft YaHei", size=10)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws.merge_cells("A1:K1")
    ws["A1"] = f"{task.semester} 《{task.course_name}》({task.course_code}) 学生综合成绩表"
    ws["A1"].font = title_font
    ws["A1"].alignment = center
    ws.row_dimensions[1].height = 28

    headers = [
        "学号",
        "姓名",
        "班级",
        "出勤次数",
        "迟到/早退",
        "请假",
        "缺勤",
        "考勤得分",
        "实习成绩",
        "综合成绩",
        "评定等级",
    ]
    ws.row_dimensions[2].height = 24
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=2, column=col_idx, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.border = border
        cell.alignment = center

    for idx, row in enumerate(rows, start=3):
        vals = [
            row["student_no"],
            row["student_name"],
            row["class_name"],
            row["present_count"],
            row["late_count"] + row["early_leave_count"],
            row["leave_count"],
            row["absent_count"],
            row["attendance_score"],
            row["internship_score"] if row["internship_score"] is not None else "未录入",
            row["final_score"] if row["final_score"] is not None else "未评定",
            row["grade_level"] or "-",
        ]
        ws.row_dimensions[idx].height = 21
        for col_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=idx, column=col_idx, value=val)
            cell.font = body_font
            cell.border = border
            cell.alignment = center

    widths = [15, 12, 16, 10, 12, 8, 8, 11, 11, 11, 11]
    for idx, w in enumerate(widths, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
