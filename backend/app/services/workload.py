from io import BytesIO
from typing import Any, Dict, List

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from ..config_loader import get_config
from ..models import InternshipTask

WORKLOAD_COLUMNS = [
    "课程代码",
    "课程名称",
    "课程性质",
    "合班信息",
    "学分",
    "总学时",
    "讲课学时",
    "已选人数",
    "人数系数",
    "课程系数",
    "教师姓名",
    "理论工作量",
    "批次",
    "学时数(周数)",
    "第i批实际实验人数Ri",
    "1+系数k1",
    "人数系数k2",
    "实验类型系数k3",
    "指导程度系数k4",
    "每批工作量",
    "实践工作总量",
    "姓名",
    "个人工作量",
    "备注",
]


def calculate_task_workload(task: InternshipTask, cfg: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if cfg is None:
        cfg = get_config()

    standard_map = cfg["standard_class_size"]
    type_rules = cfg["internship_type_rules"]

    if task.course_category not in standard_map:
        raise ValueError(f"配置文件中未找到课程类别 [{task.course_category}] 的标准班人数 N")
    if task.internship_type not in type_rules:
        raise ValueError(f"配置文件中未找到实习环节 [{task.internship_type}] 的计算规则")

    standard_n = float(standard_map[task.course_category])
    rule = type_rules[task.internship_type]
    mode = rule["mode"]
    factor = float(rule["factor"])
    weeks = float(task.duration_weeks)
    students = float(task.student_count)

    if mode == "fixed":
        total = round(weeks * factor, 2)
        formula_desc = f"{_fmt_num(weeks)}周 × {_fmt_num(factor)} = {total:.2f}"
    else:
        total = round(weeks * (students / standard_n) * factor, 2)
        formula_desc = (
            f"{_fmt_num(weeks)}周 × ({_fmt_num(students)} ÷ {_fmt_num(standard_n)})"
            f" × {_fmt_num(factor)} = {total:.2f}"
        )

    return {
        "total_workload": total,
        "standard_n": int(standard_n) if standard_n.is_integer() else standard_n,
        "mode": mode,
        "factor": int(factor) if factor.is_integer() else factor,
        "formula_desc": formula_desc,
    }


def _fmt_num(val: float) -> str:
    return str(int(val)) if float(val).is_integer() else f"{val:g}"


def build_default_items(teachers: List[Dict[str, Any]], total_workload: float) -> List[Dict[str, Any]]:
    if not teachers:
        return []
    count = len(teachers)
    total = round(float(total_workload), 2)
    base_share = round(total / count, 2)
    items: List[Dict[str, Any]] = []
    running = 0.0
    for idx, t in enumerate(teachers):
        if idx == count - 1:
            personal = round(total - running, 2)
        else:
            personal = base_share
            running = round(running + personal, 2)
        ratio = round((personal / total), 4) if total > 0 else round(1.0 / count, 4)
        items.append(
            {
                "teacher_id": t["teacher_id"],
                "teacher_name": t["teacher_name"],
                "role_type": t["role_type"],
                "ratio": ratio,
                "personal_workload": personal,
                "remark": "",
            }
        )
    return items


def export_workload_excel(rows_data: List[Dict[str, Any]], title: str = "高校实习教学工作量分配表") -> BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "工作量分配表"

    thin = Side(style="thin", color="445566")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_fill = PatternFill(start_color="E8F1FA", end_color="E8F1FA", fill_type="solid")
    header_font = Font(name="SimSun", size=10, bold=True)
    body_font = Font(name="SimSun", size=10)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Row 1 & Row 2: 24-column two-row header matching 4任务书.docx image2.png
    ws.row_dimensions[1].height = 30
    ws.row_dimensions[2].height = 24

    top_headers = WORKLOAD_COLUMNS[:21] + ["实践指导教师个人工作量", "", "备注"]
    for col_idx in range(1, 25):
        c1 = ws.cell(row=1, column=col_idx, value=top_headers[col_idx - 1])
        c2 = ws.cell(row=2, column=col_idx, value="")
        for c in (c1, c2):
            c.fill = header_fill
            c.font = header_font
            c.border = border
            c.alignment = center

    # Vertical merge for cols 1..21 and col 24
    for col_idx in list(range(1, 22)) + [24]:
        ws.merge_cells(start_row=1, start_column=col_idx, end_row=2, end_column=col_idx)

    # Horizontal merge for cols 22..23 on row 1, sub-headers on row 2
    ws.merge_cells(start_row=1, start_column=22, end_row=1, end_column=23)
    ws.cell(row=2, column=22, value="姓名")
    ws.cell(row=2, column=23, value="个人工作量")

    current_row = 3
    for entry in rows_data:
        items = entry.get("items") or []
        if not items:
            items = [{"teacher_name": entry.get("teacher_names", ""), "personal_workload": entry.get("total_workload", 0)}]

        span = len(items)
        start_row = current_row
        end_row = current_row + span - 1

        # Build base 24 cells for first row of this task
        base_values = [
            entry["course_code"],
            entry["course_name"],
            entry["course_nature"],
            entry["class_name"],
            entry["credits"],
            entry["duration_weeks"],  # 总学时/周数列（与任务书截图5105500/5107160一致）
            "",  # 讲课学时
            entry["student_count"],
            "",  # 人数系数
            "",  # 课程系数
            entry["teacher_names"],
            "",  # 理论工作量
            "",  # 批次
            "",  # 学时数(周数)
            "",  # 第i批实际实验人数Ri
            "",  # 1+系数k1
            "",  # 人数系数k2
            "",  # 实验类型系数k3
            "",  # 指导程度系数k4
            "",  # 每批工作量
            round(float(entry["total_workload"]), 2),
        ]

        for offset, item in enumerate(items):
            r = start_row + offset
            ws.row_dimensions[r].height = 22
            for col_idx in range(1, 25):
                cell = ws.cell(row=r, column=col_idx)
                cell.font = body_font
                cell.border = border
                cell.alignment = center

            if offset == 0:
                for col_idx, val in enumerate(base_values, start=1):
                    ws.cell(row=r, column=col_idx, value=val)
                ws.cell(row=r, column=24, value=entry.get("remark") or entry.get("formula_desc", ""))

            ws.cell(row=r, column=22, value=item["teacher_name"])
            ws.cell(row=r, column=23, value=round(float(item["personal_workload"]), 2))

        if span > 1:
            for col_idx in list(range(1, 22)) + [24]:
                ws.merge_cells(start_row=start_row, start_column=col_idx, end_row=end_row, end_column=col_idx)

        current_row += span

    col_widths = [
        11, 22, 13, 18, 7, 8, 9, 9, 9, 9, 18,
        10, 7, 11, 14, 9, 10, 11, 11, 11, 13,
        12, 12, 28,
    ]
    for idx, w in enumerate(col_widths, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

    ws.freeze_panes = "A3"
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
