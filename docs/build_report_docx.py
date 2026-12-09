from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


def set_run_font(run, font_name="宋体", size_pt=11, bold=False, color=None):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:eastAsia"), font_name)
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_heading_1(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, font_name="黑体", size_pt=15, bold=True, color=RGBColor(23, 37, 84))
    return p


def add_heading_2(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, font_name="黑体", size_pt=12.5, bold=True, color=RGBColor(30, 64, 175))
    return p


def add_body_para(doc: Document, text: str, indent=True, bold_prefix: str = ""):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_after = Pt(5)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_font(r_pre, font_name="宋体", size_pt=11, bold=True)
    r = p.add_run(text)
    set_run_font(r, font_name="宋体", size_pt=11, bold=False)
    return p


def add_bullet(doc: Document, bold_prefix: str, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(3)
    if bold_prefix:
        r1 = p.add_run(bold_prefix)
        set_run_font(r1, font_name="宋体", size_pt=11, bold=True)
    r2 = p.add_run(text)
    set_run_font(r2, font_name="宋体", size_pt=11, bold=False)
    return p


def add_code_block(doc: Document, lines: list[str]):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_shading(cell, "F8FAFC")
    set_cell_margins(cell, top=100, bottom=100, left=140, right=140)
    p = cell.paragraphs[0]
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run("\n".join(lines))
    set_run_font(run, font_name="宋体", size_pt=9.5, bold=False, color=RGBColor(30, 41, 59))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths_cm: list[float] | None = None):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    for c_idx, h in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        set_cell_shading(cell, "DCE8F8")
        set_cell_margins(cell, top=80, bottom=80, left=90, right=90)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        set_run_font(r, font_name="黑体", size_pt=10, bold=True, color=RGBColor(15, 23, 42))

    for r_idx, row_vals in enumerate(rows, start=1):
        for c_idx, val in enumerate(row_vals):
            cell = tbl.cell(r_idx, c_idx)
            if r_idx % 2 == 0:
                set_cell_shading(cell, "F8FAFC")
            set_cell_margins(cell, top=65, bottom=65, left=90, right=90)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            set_run_font(r, font_name="宋体", size_pt=9.5, bold=False)

    if col_widths_cm:
        for row in tbl.rows:
            for c_idx, w in enumerate(col_widths_cm):
                row.cells[c_idx].width = Cm(w)

    doc.add_paragraph().paragraph_format.space_after = Pt(3)
    return tbl


def build_report_docx(out_path: Path):
    doc = Document()

    for section in doc.sections:
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.4)
        section.right_margin = Cm(2.2)

    # ==================== Cover Page ====================
    p_school = doc.add_paragraph()
    p_school.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_school.paragraph_format.space_before = Pt(36)
    r_sch = p_school.add_run("计算机与软件工程学院\n实践课程设计报告")
    set_run_font(r_sch, font_name="黑体", size_pt=22, bold=True, color=RGBColor(23, 37, 84))

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(28)
    p_sub.paragraph_format.space_after = Pt(36)
    r_title = p_sub.add_run("课题名称：高校实习管理系统设计与实现")
    set_run_font(r_title, font_name="黑体", size_pt=17, bold=True)

    cover_rows = [
        ["课程名称", "工程项目实习", "课程编号", "131003s"],
        ["开课学期", "2026-2027-1", "学时 / 学分", "6 周 / 6 学分"],
        ["适用专业", "计算机科学与技术", "选题编号", "附件 1 项目一"],
        ["学生姓名", "                  ", "学    号", "                  "],
        ["所在班级", "                  ", "指导教师", "                  "],
        ["完成日期", "2026 年 12 月", "成    绩", "                  "],
    ]
    tbl_cov = doc.add_table(rows=len(cover_rows), cols=4)
    tbl_cov.style = "Table Grid"
    tbl_cov.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r_i, row in enumerate(cover_rows):
        for c_i, val in enumerate(row):
            cell = tbl_cov.cell(r_i, c_i)
            set_cell_margins(cell, top=110, bottom=110, left=110, right=110)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if c_i in (0, 2):
                set_cell_shading(cell, "EEF2FF")
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(val)
            set_run_font(run, font_name="宋体", size_pt=11.5, bold=(c_i in (0, 2)))
    for row in tbl_cov.rows:
        for idx, w in enumerate([3.2, 4.4, 3.2, 4.4]):
            row.cells[idx].width = Cm(w)

    doc.add_page_break()

    # ==================== Abstract ====================
    add_heading_1(doc, "摘 要")
    add_body_para(
        doc,
        "针对高校实践教学环节中实习任务跨学年关联困难、教师报名渠道受限、教学文档缺乏持续改进链路以及工作量分配表核算繁琐易错等实际问题，本课题依据《工程项目实习》任务书要求，设计并实现了一套基于前后端分离架构的「高校实习管理系统」。系统后端基于 Python 3.13、FastAPI 与 SQLAlchemy 2.0 开发，默认采用免配置 SQLite 持久化并提供 MySQL 8.0 建表脚本与一键切换能力；标准班人数 N、实习环节系数与成绩权重统一由外部 YAML 配置文件管理，支持后台在线调整与实时生效。前端采用 Vue 3、Vite 与 Element Plus 构建，在同一工程内融合 PC 三端管理工作台（教务员、指导教师、学生）及适配手机/平板的 /m 移动端 H5 报名视图。系统完整实现了跨学年相似任务推荐、多端同步报名、截止后审核与历史任教超链接追溯、树形文档持续改进继承、参与教师选配、分场次考勤与成绩联动计算，以及 24 列双层合并表头工作量分配表生成与 Excel 导出。经端到端自动化测试与实机冒烟验证，各项核心算法与表样输出均精准符合任务书标准。",
    )
    add_body_para(doc, "FastAPI；Vue 3；高校实习管理；相似任务推荐；工作量核算", indent=False, bold_prefix="关键词：")

    # ==================== Chapter 1 ====================
    add_heading_1(doc, "第 1 章 引言与需求分析")
    add_heading_2(doc, "1.1 课题背景与目标")
    add_body_para(
        doc,
        "本科集中实习与毕业设计过程管理涉及教务处统筹、多系部教师申报与团队指导、教学大纲持续改进、日常考勤督导及期末工作量核算等多个环节。传统依托微信群和分散电子表格的管理模式存在信息孤岛、跨年历史数据难以复用、工作量公式更新不便以及移动端响应滞后等痛点。本系统旨在构建覆盖全流程的数字化协同平台，打通“发布—报名—审核—实施—考核—核算”闭环。",
    )

    add_heading_2(doc, "1.2 用户角色分析")
    add_bullet(doc, "教务员（admin）：", "负责发布实习任务与关联历史任务、提前或到期截止报名、查阅教师历史任教情况并审核确定负责教师、维护预设文档分类树与系统 YAML 配置、审核并导出全校工作量分配表。")
    add_bullet(doc, "指导教师（teacher）：", "可在 PC 或手机/平板浏览器报名实习任务；获选负责教师后，组建参与教师团队、管理实习文档（支持新建可选分类与继承上次任务文档）、批量记录学生考勤、评定实习成绩并分配工作量。")
    add_bullet(doc, "学生（student）：", "通过个人中心查看本人所属实习任务安排、指导教师团队、历次考勤记录与得分，以及最终加权综合成绩与教师评语。")

    add_heading_2(doc, "1.3 任务书 8 大核心功能需求清单")
    add_styled_table(
        doc,
        ["序号", "功能模块", "核心需求与验收要点"],
        [
            ["1", "实习任务发布", "包含开设学期、课程编号/名称/类别、学分、班级、人数、起始周、周数、要求、备注、报名截止日期；自动从一年前同学期检索最相似任务推荐关联"],
            ["2", "实习任务报名", "支持多教师报同一任务，截止前可取消；支持 PC 网页端与手机/平板移动端 H5 同步完成报名"],
            ["3", "实习任务审核", "仅在报名截止后开放审核以选定 1 名负责教师；为每位报名教师生成「历史实习任务任教情况」超链接"],
            ["4", "实习文档管理", "支持必须/可选两类与多级子分类；教师新建分类均归为可选；带「上次关联任务文档」超链接以支持持续改进"],
            ["5", "选择参与教师", "负责教师在所属任务中选定多名其他教师作为参与教师"],
            ["6", "学生考勤", "支持按日期与场次记录学生出勤、迟到、早退、请假、缺勤并计算考勤得分"],
            ["7", "成绩评定", "录入实习成绩并结合考勤自动计算综合成绩，支持 Excel 导出及学生个人查分"],
            ["8", "工作量分配表", "标准人数 N 置于配置文件；按表 1/表 2 计算总量并拆分至个人；按 24 列双层合并表头导出 Excel"],
        ],
        col_widths_cm=[1.3, 3.2, 10.7],
    )

    # ==================== Chapter 2 ====================
    add_heading_1(doc, "第 2 章 系统总体设计")
    add_heading_2(doc, "2.1 系统架构与技术栈")
    add_body_para(
        doc,
        "系统采用前后端分离 B/S 架构，后端以 Python 3.13 + FastAPI 提供无状态 RESTful 服务，并通过 PyJWT 与 bcrypt 实现安全鉴权；数据访问层借助 SQLAlchemy 2.0 统一支持 SQLite 与 MySQL 8.0；前端基于 Vue 3 + Vite + Element Plus 在单工程内集成了 PC 后台与 /m 移动端 H5 界面，构建产物由 FastAPI 统一托管于 8000 端口，实现开箱即用。",
    )
    add_styled_table(
        doc,
        ["层次", "核心技术选型", "职责说明"],
        [
            ["前端展示层", "Vue 3 + Vue Router + Pinia + Element Plus + Axios", "提供 PC 三端工作台与移动端 H5 响应式报名界面"],
            ["后端接口层", "FastAPI + Uvicorn + Pydantic v2 + PyJWT + bcrypt", "提供 REST API、RBAC 权限拦截、静态资源与二维码服务"],
            ["业务算法层", "PyYAML + difflib + openpyxl + python-docx + qrcode", "实现相似任务匹配、考勤成绩联动、YAML 读取及 24 列 Excel 导出"],
            ["数据存储层", "SQLite 3（默认）/ MySQL 8.0（可切换）", "持久化 11 张业务表，严格启用外键与联合唯一约束"],
        ],
        col_widths_cm=[2.8, 6.2, 6.2],
    )

    add_heading_2(doc, "2.2 系统功能结构与核心流转")
    add_code_block(
        doc,
        [
            "高校实习管理系统",
            "├── 1. 任务发布与审核子系统：发布任务 + 一年前同学期推荐 -> PC/移动端报名 -> 截止后审核(历史任教超链接)",
            "├── 2. 教学团队与文档子系统：负责教师选择参与教师 -> 多级文档分类树(必须/可选) -> 上次文档超链接继承",
            "├── 3. 考勤与综合评价子系统：分场次快速点名 -> 自动折算考勤分 -> 结合实习分合成综合成绩 -> 学生查分",
            "└── 4. 配置与工作量核算子系统：YAML 配置标准人数 N -> 表1/表2公式计算 -> 教师分摊校验 -> 24列 Excel 导出",
        ],
    )

    # ==================== Chapter 3 ====================
    add_heading_1(doc, "第 3 章 数据库设计")
    add_heading_2(doc, "3.1 数据库概念与表结构设计（11 张核心表）")
    add_body_para(
        doc,
        "结合任务书业务边界，系统设计并规范化实现了 11 张核心数据表（完整 MySQL 8.0 建表语句见 database/schema_mysql.sql），通过自关联外键实现跨学年任务继承与多级文档树，通过联合唯一约束保障报名、考勤与成绩数据的一致性。",
    )
    add_styled_table(
        doc,
        ["表名", "中文含义", "关键字段与主外键设计"],
        [
            ["users", "系统用户表", "id(PK), username(UNIQUE), password_hash, name, role, department, title, class_name"],
            ["internship_tasks", "实习任务表", "id(PK), semester, course_code, course_name, course_category, internship_type, credits, class_name, student_count, start_week, duration_weeks, signup_deadline, previous_task_id(FK), responsible_teacher_id(FK), status"],
            ["task_signups", "任务报名表", "id(PK), task_id(FK), teacher_id(FK), note, status, applied_at, audited_at；UNIQUE(task_id, teacher_id)"],
            ["task_participants", "参与教师表", "id(PK), task_id(FK), teacher_id(FK), role_type；UNIQUE(task_id, teacher_id)"],
            ["doc_categories", "文档分类树", "id(PK), name, parent_id(FK self), is_required, is_system, task_id(FK nullable), sort_order"],
            ["task_documents", "实习文档表", "id(PK), task_id(FK), category_id(FK), uploader_id(FK), file_name, stored_path, file_size, source_doc_id"],
            ["task_students", "参训学生表", "id(PK), task_id(FK), student_id(FK), student_no, student_name, class_name；UNIQUE(task_id, student_id)"],
            ["attendance_records", "学生考勤表", "id(PK), task_id(FK), student_id(FK), attendance_date, session_label, status；UNIQUE(4字段)"],
            ["student_grades", "综合成绩表", "id(PK), task_id(FK), student_id(FK), internship_score, attendance_score, final_score, grade_level"],
            ["workload_allocations", "工作量主表", "id(PK), task_id(UNIQUE FK), total_workload, standard_n, formula_desc, remark, generated_at"],
            ["workload_items", "个人工作量表", "id(PK), allocation_id(FK CASCADE), teacher_id(FK), role_type, ratio, personal_workload"],
        ],
        col_widths_cm=[3.3, 2.7, 9.2],
    )

    # ==================== Chapter 4 ====================
    add_heading_1(doc, "第 4 章 核心模块算法与数据结构设计")
    add_heading_2(doc, "4.1 一年前同学期相似任务推荐算法")
    add_body_para(
        doc,
        "发布任务时，系统解析当前学期字符串（如 2026-2027-1）自动定位一年前同学期（2025-2026-1），提取该学期历史任务集合后，采用融合相似度算法计算匹配分值（0~100 分）：",
    )
    add_body_para(
        doc,
        "综合相似度 = 0.55 × SequenceMatcher(课程名) + 0.35 × 字符二元组 Jaccard(课程名) + 0.10 × 课程编号前缀匹配度（未填编号时按 0.60 / 0.40 归一化）。结果按降序排列并高亮最佳匹配项，亦支持不选表示首次任务。",
    )

    add_heading_2(doc, "4.2 多级文档分类树与持续改进机制")
    add_body_para(
        doc,
        "数据库通过 doc_categories.parent_id 表达无限层级分类结构，后端在查询时通过一次查询和内存哈希索引以 O(N) 复杂度构建分类树。为严格落实“教师新建类别下文档均属于可选文档”的要求，服务端在创建分类及在线上传创建分类接口中对教师角色强制置 is_required = False。若当前任务关联了 previous_task_id，系统按分类 ID 与同名分类双重匹配历史任务文档，在各分类节点渲染「上次关联任务文档」超链接，支持下载及一键复制继承。",
    )

    add_heading_2(doc, "4.3 考勤量化与综合成绩联动算法")
    add_body_para(
        doc,
        "学生考勤得分从配置基础分 100 分起算，按迟到 -3、早退 -3、请假 -1、缺勤 -10 扣减（下限 0 分）；当缺勤比例达到 1/3 时标记缺勤预警。综合成绩按「实习成绩 × 0.8 + 考勤得分 × 0.2」自动计算并评定五级等级。教师增删或修改考勤记录时，后端自动调用同步函数刷新该任务所有已评定学生的考勤分与最终综合成绩，避免数据不同步。",
    )

    add_heading_2(doc, "4.4 配置文件驱动的工作量核算与 24 列合并导出")
    add_body_para(
        doc,
        "标准班人数 N 与各实习环节公式系数均持久化在 backend/config/workload_config.yaml 中，后台支持在线修改校验与回写。生成分配表时，先根据表 1 规则计算任务总工作量，再按参与教师人数均分（尾差自动归并至最后一位保证总和绝对相等），并支持负责人按规则手动微调（后端强制校验个人工作量之和等于总工作量）。导出模块使用 openpyxl 构建严格对齐任务书样例的 24 列双层合并表头，并自动对同一任务的多个教师行执行列 1~21 及列 24 的纵向合并。",
    )

    # ==================== Chapter 5 ====================
    add_heading_1(doc, "第 5 章 系统详细设计与实现")
    add_heading_2(doc, "5.1 后端服务与配置文件结构")
    add_body_para(
        doc,
        "后端分为认证路由（auth）、用户与履历路由（users）、任务与团队路由（tasks）、报名审核路由（signups）、文档树路由（documents）、考勤路由（attendance）、成绩路由（grades）、工作量路由（workloads）以及系统配置与二维码路由（config）。其中文件与表格下载接口均采用 RFC 5987 规范对中文文件名进行 UTF-8 编码处理，保证跨浏览器下载中文文件名不乱码。",
    )
    add_code_block(
        doc,
        [
            "# backend/config/workload_config.yaml 核心片段",
            "standard_class_size:",
            "  普通课: 40",
            "  外语类课(不含大学英语、各专业的专业英语): 35",
            "  体育类课程、艺术类课程: 30",
            "  翔宇创新精英班课程（小班化）: 30",
            "  翔宇竞赛实验班课程: 35",
            "internship_type_rules:",
            "  机电工程训练中心、汽车修理实习、创新实习: { mode: ratio, factor: 25 }",
            "  翔宇创新精英班实习（实训）: { mode: fixed, factor: 20 }",
            "  其他实习（含社会实践）：包括实训和课程设计等: { mode: ratio, factor: 20 }",
        ],
    )

    add_heading_2(doc, "5.2 PC 端与移动端 H5 双界面实现")
    add_body_para(
        doc,
        "PC 端提供登录页（附演示账号一键填充）、系统概览 8 步流程导航、任务发布推荐弹窗、教务员审核双栏视图（右侧内置「历史实习任务任教情况」抽屉）、5 标签任务工作台、24 列工作量总表、YAML 参数管理及学生个人中心。移动端在 /m/tasks 与 /m/my-signups 路由下采用卡片流与底部导航栏设计，PC 端右上角集成动态二维码弹窗，教师扫码即可使用手机或平板完成任务报名。",
    )

    # ==================== Chapter 6 ====================
    add_heading_1(doc, "第 6 章 系统测试与验收")
    add_heading_2(doc, "6.1 自动化测试与表样算例核对")
    add_body_para(
        doc,
        "在 backend/tests/test_e2e_api.py 中使用 FastAPI TestClient 结合独立临时数据库与临时配置文件，对三角色越权拦截、相似任务推荐、报名与截止校验、教师历史任教检索、教师新建分类强制可选、中文档案上传下载与继承、考勤触发成绩重算、工作量动态公式及 24 列 Excel 解析进行了全面断言测试。",
    )
    add_styled_table(
        doc,
        ["测试项 / 算例", "测试输入条件", "预期结果", "实测结果"],
        [
            ["相似任务推荐", "2026-2027-1 查「软件工程实习」", "推荐 2025-2026-1 同名任务，100分", "通过（100.0分）"],
            ["算例 5105500", "普通课(N=40)、其他实习、1周、45人、2教师", "总量 22.50，个人各 11.25", "通过（22.50 / 11.25）"],
            ["算例 5107160", "翔宇创新精英班、2周、2教师", "总量 40.00，个人各 20.00", "通过（40.00 / 20.00）"],
            ["算例 机电/创新", "普通课(N=40)、机电实习、2周、40人", "2×(40÷40)×25 = 50.00", "通过（50.00）"],
            ["YAML 配置联动", "将普通课 N 从 40 调为 50", "机电实习重算为 40.00", "通过（40.00）"],
            ["教师自建分类", "教师传 is_required=True 创建分类", "服务端强制改为可选 (False)", "通过（is_required=False）"],
            ["考勤联动成绩", "实习80分，缺勤由1次增至2次", "考勤 90→80，综评 82.0→80.0", "通过（80.0）"],
            ["24 列 Excel 导出", "导出 2026-2027-1 工作量分配表", "24列双层合并表头，数据精确", "通过（max_column=24）"],
        ],
        col_widths_cm=[3.2, 5.2, 4.0, 2.8],
    )

    add_heading_2(doc, "6.2 验收结论")
    add_body_para(
        doc,
        "全部后端端到端测试用例一次通过（ALL E2E API TESTS PASSED!），前端 Vite 生产包顺利编译生成至 frontend/dist，实机启动 Uvicorn 服务后 PC 页面、移动端 /m 页面、健康检查、二维码接口及 Excel 导出均正常返回 HTTP 200，达到课程答辩与上线演示标准。",
    )

    # ==================== Chapter 7 ====================
    add_heading_1(doc, "第 7 章 总结与展望")
    add_body_para(
        doc,
        "通过本次《工程项目实习》完整实践，团队按照需求分析、系统设计、编码实现与自动化测试的规范软件工程流程，将业务规则抽象、外部配置解耦与前后端协作落到了实处，全面实现了高校实习管理系统的核心功能与数据闭环。未来可在此基础上进一步集成校园统一身份认证（SSO）、移动消息推送以及在线文档预览功能，持续提升平台在真实教务场景下的使用体验。",
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"Generated report docx at: {out_path}")


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "高校实习管理系统设计报告.docx"
    build_report_docx(target)
