from datetime import timedelta
from pathlib import Path
from typing import Dict

from docx import Document as DocxDocument
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.config_loader import get_config
from app.database import BASE_DIR, SessionLocal, engine, Base
from app.models import (
    AttendanceRecord,
    DocCategory,
    InternshipTask,
    StudentGrade,
    TaskDocument,
    TaskParticipant,
    TaskSignup,
    TaskStudent,
    User,
    WorkloadAllocation,
    WorkloadItem,
    now_local,
)
from app.services.grading import compute_final_grade, compute_student_attendance_summary
from app.services.workload import build_default_items, calculate_task_workload
from app.settings import get_seed_password, get_upload_root

UPLOAD_ROOT = get_upload_root()


def _create_sample_docx(task_id: int, file_name: str, heading: str, lines: list[str]) -> tuple[str, int]:
    task_dir = UPLOAD_ROOT / f"task_{task_id}"
    task_dir.mkdir(parents=True, exist_ok=True)
    target = task_dir / file_name
    doc = DocxDocument()
    doc.add_heading(heading, level=1)
    for line in lines:
        doc.add_paragraph(line)
    doc.save(str(target))
    if target.is_relative_to(UPLOAD_ROOT):
        rel = f"uploads/{target.relative_to(UPLOAD_ROOT).as_posix()}"
    elif target.is_relative_to(BASE_DIR):
        rel = target.relative_to(BASE_DIR).as_posix()
    else:
        rel = str(target)
    return rel, target.stat().st_size


def seed_initial_data(db: Session) -> None:
    if db.query(User).count() > 0:
        return

    now = now_local()
    admin_pw = hash_password(get_seed_password("admin"))
    teacher_pw = hash_password(get_seed_password("teacher"))
    student_pw = hash_password(get_seed_password("student"))

    # 1. Users (admin / teachers / students)
    admin = User(
        username="admin",
        password_hash=admin_pw,
        name="张教务",
        role="admin",
        department="教务处实践教学科",
        title="教务主管",
        phone="13805170001",
        email="jiaowu@hyit.edu.cn",
    )
    t1 = User(
        username="T1001",
        password_hash=teacher_pw,
        name="王教授",
        role="teacher",
        department="计算机与软件工程学院",
        title="教授",
        phone="13805171001",
        email="wang@hyit.edu.cn",
    )
    t2 = User(
        username="T1002",
        password_hash=teacher_pw,
        name="李副教授",
        role="teacher",
        department="计算机与软件工程学院",
        title="副教授",
        phone="13805171002",
        email="li@hyit.edu.cn",
    )
    t3 = User(
        username="T1003",
        password_hash=teacher_pw,
        name="陈讲师",
        role="teacher",
        department="计算机与软件工程学院",
        title="讲师",
        phone="13805171003",
        email="chen@hyit.edu.cn",
    )
    t4 = User(
        username="T1004",
        password_hash=teacher_pw,
        name="赵老师",
        role="teacher",
        department="机电工程训练中心",
        title="高级实验师",
        phone="13805171004",
        email="zhao@hyit.edu.cn",
    )

    students_spec = [
        ("20230101", "陈思远", "计算机2301班"),
        ("20230102", "林嘉豪", "计算机2301班"),
        ("20230103", "周雨晴", "计算机2301班"),
        ("20230104", "吴泽宇", "计算机2301班"),
        ("20230105", "郑欣怡", "计算机2301班"),
        ("20230106", "孙博文", "计算机2301班"),
        ("20230107", "许诺", "精英2301班"),
        ("20230108", "何子墨", "精英2301班"),
        ("20230109", "沈知意", "精英2301班"),
        ("20230110", "韩宇轩", "精英2301班"),
    ]
    students = [
        User(
            username=sno,
            password_hash=student_pw,
            name=sname,
            role="student",
            department="计算机与软件工程学院",
            class_name=cls,
            email=f"{sno}@stu.hyit.edu.cn",
        )
        for sno, sname, cls in students_spec
    ]

    db.add_all([admin, t1, t2, t3, t4, *students])
    db.flush()

    # 2. Global Document Category Tree
    cat_prep = DocCategory(
        name="教学准备材料",
        parent_id=None,
        is_required=False,
        is_system=True,
        sort_order=10,
        created_by=admin.id,
    )
    cat_proc = DocCategory(
        name="过程与总结材料",
        parent_id=None,
        is_required=False,
        is_system=True,
        sort_order=20,
        created_by=admin.id,
    )
    db.add_all([cat_prep, cat_proc])
    db.flush()

    cat_syllabus = DocCategory(
        name="实习大纲",
        parent_id=cat_prep.id,
        is_required=True,
        is_system=True,
        sort_order=11,
        created_by=admin.id,
    )
    cat_guide = DocCategory(
        name="实习任务书",
        parent_id=cat_prep.id,
        is_required=True,
        is_system=True,
        sort_order=12,
        created_by=admin.id,
    )
    cat_safety = DocCategory(
        name="实习安全预案",
        parent_id=cat_prep.id,
        is_required=True,
        is_system=True,
        sort_order=13,
        created_by=admin.id,
    )
    cat_ref = DocCategory(
        name="参考案例与源码",
        parent_id=cat_prep.id,
        is_required=False,
        is_system=True,
        sort_order=14,
        created_by=admin.id,
    )
    cat_log = DocCategory(
        name="实习指导记录",
        parent_id=cat_proc.id,
        is_required=True,
        is_system=True,
        sort_order=21,
        created_by=admin.id,
    )
    cat_summary = DocCategory(
        name="实习总结报告",
        parent_id=cat_proc.id,
        is_required=True,
        is_system=True,
        sort_order=22,
        created_by=admin.id,
    )
    db.add_all([cat_syllabus, cat_guide, cat_safety, cat_ref, cat_log, cat_summary])
    db.flush()

    cfg = get_config()

    def _save_workload(task: InternshipTask, teacher_pairs: list[tuple[User, str]], remark: str = "") -> None:
        calc = calculate_task_workload(task, cfg)
        teachers_meta = [
            {"teacher_id": u.id, "teacher_name": u.name, "role_type": r}
            for u, r in teacher_pairs
        ]
        items = build_default_items(teachers_meta, calc["total_workload"])
        alloc = WorkloadAllocation(
            task_id=task.id,
            total_workload=calc["total_workload"],
            standard_n=calc["standard_n"],
            formula_desc=calc["formula_desc"],
            remark=remark,
            generated_by=admin.id,
            generated_at=now - timedelta(days=1),
        )
        db.add(alloc)
        db.flush()
        for it in items:
            db.add(
                WorkloadItem(
                    allocation_id=alloc.id,
                    teacher_id=it["teacher_id"],
                    role_type=it["role_type"],
                    ratio=it["ratio"],
                    personal_workload=it["personal_workload"],
                )
            )

    # 3. 2025-2026-1 Historical Completed Tasks (4)
    old_deadline = now - timedelta(days=365)
    h1 = InternshipTask(
        semester="2025-2026-1",
        course_code="5105500",
        course_name="软件工程实习",
        course_nature="实践必修课",
        course_category="普通课",
        internship_type="其他实习（含社会实践）：包括实训和课程设计等",
        credits=1.0,
        class_name="计算机2201班",
        student_count=42,
        start_week=15,
        duration_weeks=1,
        requirements="完成企业级Web项目需求分析、架构设计、编码实现与答辩汇报。",
        remark="2025学年秋季学期软件工程集中实习",
        signup_deadline=old_deadline,
        responsible_teacher_id=t1.id,
        status="completed",
        created_by=admin.id,
    )
    h2 = InternshipTask(
        semester="2025-2026-1",
        course_code="5107160",
        course_name="数据库应用实习",
        course_nature="实践环节",
        course_category="翔宇创新精英班课程（小班化）",
        internship_type="翔宇创新精英班实习（实训）",
        credits=2.0,
        class_name="精英2201班",
        student_count=28,
        start_week=14,
        duration_weeks=2,
        requirements="基于MySQL完成高并发数据库表结构设计、索引调优与事务实践。",
        remark="翔宇创新精英班小班化实训",
        signup_deadline=old_deadline,
        responsible_teacher_id=t1.id,
        status="completed",
        created_by=admin.id,
    )
    h3 = InternshipTask(
        semester="2025-2026-1",
        course_code="5108201",
        course_name="汽车修理与金工实习",
        course_nature="实践必修课",
        course_category="普通课",
        internship_type="机电工程训练中心、汽车修理实习、创新实习",
        credits=2.0,
        class_name="机制2201班",
        student_count=40,
        start_week=12,
        duration_weeks=2,
        requirements="完成发动机拆装认知、数控加工安全规范与工艺实操考核。",
        remark="工程训练中心现场实操",
        signup_deadline=old_deadline,
        responsible_teacher_id=t4.id,
        status="completed",
        created_by=admin.id,
    )
    h4 = InternshipTask(
        semester="2025-2026-1",
        course_code="5109302",
        course_name="Java企业级开发实训",
        course_nature="实践必修课",
        course_category="普通课",
        internship_type="其他实习（含社会实践）：包括实训和课程设计等",
        credits=1.5,
        class_name="软件2201班",
        student_count=38,
        start_week=16,
        duration_weeks=2,
        requirements="采用Spring Boot与Vue3开发前后端分离业务系统并完成部署。",
        remark="校企联合实训项目",
        signup_deadline=old_deadline,
        responsible_teacher_id=t2.id,
        status="completed",
        created_by=admin.id,
    )
    db.add_all([h1, h2, h3, h4])
    db.flush()

    for task_obj, pairs in [
        (h1, [(t1, "responsible"), (t2, "participant")]),
        (h2, [(t1, "responsible"), (t3, "participant")]),
        (h3, [(t4, "responsible")]),
        (h4, [(t2, "responsible"), (t3, "participant")]),
    ]:
        for u, r in pairs:
            db.add(TaskParticipant(task_id=task_obj.id, teacher_id=u.id, role_type=r, added_by=admin.id))
            db.add(TaskSignup(task_id=task_obj.id, teacher_id=u.id, status="selected", note="2025学年任教"))
        _save_workload(task_obj, pairs, remark="历史学期工作量归档")

    # Create real downloadable .docx documents for historical tasks
    hist_docs_spec = [
        (h1, cat_syllabus, t1, "2025秋_软件工程实习大纲_v1.docx", "软件工程实习大纲（2025-2026-1）",
         ["一、实习目标：掌握软件工程全生命周期开发与团队协同。", "二、考核方式：过程考勤20% + 系统验收答辩80%。", "三、持续改进建议：下学期建议增加自动化接口测试要求。"]),
        (h1, cat_guide, t1, "2025秋_软件工程实习任务书.docx", "软件工程实习任务书（2025-2026-1）",
         ["1. 分组完成高校业务系统设计与实现。", "2. 提交完整需求规格说明书、数据库设计及源代码。"]),
        (h1, cat_summary, t2, "2025秋_软件工程实习总结报告.docx", "软件工程实习教学总结报告",
         ["总体完成度良好，42名同学平均成绩85.6分，建议下一届增加前后端联调里程碑检查。"]),
        (h2, cat_syllabus, t1, "2025秋_数据库应用实习大纲.docx", "数据库应用实习大纲（精英班）",
         ["针对翔宇创新精英班设置SQL性能优化与事务并发实验，共2周。"]),
        (h3, cat_safety, t4, "2025秋_金工及汽车实习安全操作规范.docx", "实习安全预案与规范",
         ["进入机电工程训练中心必须佩戴护目镜及防砸工鞋，严格执行双人监护。"]),
        (h4, cat_syllabus, t2, "2025秋_Java企业级实训大纲.docx", "Java企业级开发实训大纲",
         ["涵盖RESTful API设计、权限认证与容器化基础部署。"]),
    ]
    for task_obj, cat_obj, uploader, fname, heading, lines in hist_docs_spec:
        rel, size = _create_sample_docx(task_obj.id, fname, heading, lines)
        db.add(
            TaskDocument(
                task_id=task_obj.id,
                category_id=cat_obj.id,
                uploader_id=uploader.id,
                file_name=fname,
                stored_path=rel,
                file_size=size,
                mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                remark="历史学期归档教学文档",
                uploaded_at=old_deadline + timedelta(days=5),
            )
        )

    # 4. 2026-2027-1 Current Semester Tasks (5)
    # Task 5: 5105500 软件工程实习 (completed, matches screenshot 22.50 = 11.25 + 11.25)
    c1 = InternshipTask(
        semester="2026-2027-1",
        course_code="5105500",
        course_name="软件工程实习",
        course_nature="实践必修课",
        course_category="普通课",
        internship_type="其他实习（含社会实践）：包括实训和课程设计等",
        credits=1.0,
        class_name="计算机1184班",
        student_count=45,
        start_week=15,
        duration_weeks=1,
        requirements="参照任务书样例：1周、45人、标准班人数40，双师联合指导。",
        remark="与任务书表样算例一致（总工作量22.50，双师各11.25）",
        signup_deadline=now - timedelta(days=20),
        previous_task_id=h1.id,
        responsible_teacher_id=t1.id,
        status="completed",
        created_by=admin.id,
    )
    # Task 6: 5107160 数据库应用实习 (completed, matches screenshot 40.00 = 20.00 + 20.00)
    c2 = InternshipTask(
        semester="2026-2027-1",
        course_code="5107160",
        course_name="数据库应用实习",
        course_nature="实践环节",
        course_category="翔宇创新精英班课程（小班化）",
        internship_type="翔宇创新精英班实习（实训）",
        credits=2.0,
        class_name="精英2301班",
        student_count=28,
        start_week=14,
        duration_weeks=2,
        requirements="小班化数据库架构设计及查询优化专项实训。",
        remark="与任务书表样算例一致（精英班2周×20=40.00）",
        signup_deadline=now - timedelta(days=25),
        previous_task_id=h2.id,
        responsible_teacher_id=t1.id,
        status="completed",
        created_by=admin.id,
    )
    # Task 7: 5106108 软件工程课程综合实习 (in_progress, full interactive workspace with students, attendance, grades)
    c3 = InternshipTask(
        semester="2026-2027-1",
        course_code="5106108",
        course_name="软件工程课程综合实习",
        course_nature="实践必修课",
        course_category="普通课",
        internship_type="其他实习（含社会实践）：包括实训和课程设计等",
        credits=2.0,
        class_name="计算机2301班",
        student_count=40,
        start_week=15,
        duration_weeks=2,
        requirements="结合工程项目管理方法，使用主流前后端技术栈完成实习项目并提交设计报告。",
        remark="关联去年《软件工程实习》，用于全流程演示文档/团队/考勤/成绩/工作量",
        signup_deadline=now - timedelta(days=10),
        previous_task_id=h1.id,
        responsible_teacher_id=t1.id,
        status="in_progress",
        created_by=admin.id,
    )
    # Task 8: 5109302 Java企业级开发实训 (pending_audit, deadline passed, 3 teachers applied)
    c4 = InternshipTask(
        semester="2026-2027-1",
        course_code="5109302",
        course_name="Java企业级开发实训",
        course_nature="实践必修课",
        course_category="普通课",
        internship_type="其他实习（含社会实践）：包括实训和课程设计等",
        credits=1.5,
        class_name="计算机2301班",
        student_count=40,
        start_week=17,
        duration_weeks=2,
        requirements="Spring Boot 微服务基础与企业级接口开发实训。",
        remark="报名已截止，等待教务员审核选定负责教师",
        signup_deadline=now - timedelta(days=2),
        previous_task_id=h4.id,
        responsible_teacher_id=None,
        status="pending_audit",
        created_by=admin.id,
    )
    # Task 9: 5108201 汽车修理与金工创新实习 (open_signup, deadline +14 days)
    c5 = InternshipTask(
        semester="2026-2027-1",
        course_code="5108201",
        course_name="汽车修理与金工创新实习",
        course_nature="实践必修课",
        course_category="普通课",
        internship_type="机电工程训练中心、汽车修理实习、创新实习",
        credits=2.0,
        class_name="精英2301班",
        student_count=40,
        start_week=18,
        duration_weeks=2,
        requirements="机电工程训练中心实操训练，支持PC端与手机端报名。",
        remark="正在报名中（开放教师报名演示）",
        signup_deadline=now + timedelta(days=14),
        previous_task_id=h3.id,
        responsible_teacher_id=None,
        status="open_signup",
        created_by=admin.id,
    )
    db.add_all([c1, c2, c3, c4, c5])
    db.flush()

    # Participants & Workloads for c1, c2
    for task_obj, pairs, remark in [
        (c1, [(t1, "responsible"), (t2, "participant")], "工作量=1×(45÷40)×20=22.50，双师均分"),
        (c2, [(t1, "responsible"), (t3, "participant")], "工作量=2×20=40.00，双师均分"),
    ]:
        for u, r in pairs:
            db.add(TaskParticipant(task_id=task_obj.id, teacher_id=u.id, role_type=r, added_by=admin.id))
            db.add(TaskSignup(task_id=task_obj.id, teacher_id=u.id, status="selected", note="审核通过"))
        _save_workload(task_obj, pairs, remark=remark)

    # Participants & Signups for c3
    db.add(TaskParticipant(task_id=c3.id, teacher_id=t1.id, role_type="responsible", added_by=admin.id))
    db.add(TaskParticipant(task_id=c3.id, teacher_id=t2.id, role_type="participant", added_by=t1.id))
    db.add(TaskSignup(task_id=c3.id, teacher_id=t1.id, status="selected", note="连续多年讲授本课程，熟悉要求"))
    db.add(TaskSignup(task_id=c3.id, teacher_id=t3.id, status="rejected", note="具备Web全栈指导经验"))

    # Sample current document for c3
    rel_c3, size_c3 = _create_sample_docx(
        c3.id,
        "2026秋_软件工程课程综合实习任务书_初稿.docx",
        "2026-2027-1 软件工程课程综合实习任务书",
        ["本学期结合上次关联任务文档持续改进，增加了阶段里程碑与代码规范检查。"],
    )
    db.add(
        TaskDocument(
            task_id=c3.id,
            category_id=cat_guide.id,
            uploader_id=t1.id,
            file_name="2026秋_软件工程课程综合实习任务书_初稿.docx",
            stored_path=rel_c3,
            file_size=size_c3,
            mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            remark="根据2025年版本修订上传",
        )
    )

    # Signups for c4 (pending_audit)
    db.add_all([
        TaskSignup(task_id=c4.id, teacher_id=t1.id, status="applied", note="可负责架构设计与代码评审环节"),
        TaskSignup(task_id=c4.id, teacher_id=t2.id, status="applied", note="去年本课程主讲负责人，可延续教学文档"),
        TaskSignup(task_id=c4.id, teacher_id=t3.id, status="applied", note="熟悉企业级Spring Boot开发实践"),
    ])

    # Signup for c5 (open_signup) - t3 already signed up, others open for demo
    db.add(TaskSignup(task_id=c5.id, teacher_id=t3.id, status="applied", note="可协助工程训练中心智能控制部分教学"))

    # Attach students to tasks
    cs_students = [s for s in students if s.class_name == "计算机2301班"]
    elite_students = [s for s in students if s.class_name == "精英2301班"]

    for st in cs_students:
        for t_obj in (c1, c3, c4):
            db.add(
                TaskStudent(
                    task_id=t_obj.id,
                    student_id=st.id,
                    student_no=st.username,
                    student_name=st.name,
                    class_name=st.class_name,
                )
            )
    for st in elite_students:
        for t_obj in (c2, c5):
            db.add(
                TaskStudent(
                    task_id=t_obj.id,
                    student_id=st.id,
                    student_no=st.username,
                    student_name=st.name,
                    class_name=st.class_name,
                )
            )
    db.flush()

    # Attendance records for c3 (3 sessions)
    att_sessions = [
        ("2026-12-02", "上午", {"20230101": "present", "20230102": "present", "20230103": "late", "20230104": "present", "20230105": "leave", "20230106": "present"}),
        ("2026-12-03", "上午", {"20230101": "present", "20230102": "present", "20230103": "present", "20230104": "absent", "20230105": "present", "20230106": "present"}),
        ("2026-12-04", "下午", {"20230101": "present", "20230102": "present", "20230103": "present", "20230104": "present", "20230105": "present", "20230106": "early_leave"}),
    ]
    att_by_stu: Dict[int, list[AttendanceRecord]] = {}
    for d_str, sess_label, st_map in att_sessions:
        for st in cs_students:
            rec = AttendanceRecord(
                task_id=c3.id,
                student_id=st.id,
                attendance_date=d_str,
                session_label=sess_label,
                status=st_map[st.username],
                remark="" if st_map[st.username] == "present" else "过程记录",
                recorded_by=t1.id,
            )
            db.add(rec)
            att_by_stu.setdefault(st.id, []).append(rec)

    # Grades for first 4 students in c3 (and all elite students in c2 so students can inspect history too)
    sample_scores = {
        "20230101": (94.0, "架构清晰，文档规范，答辩表现优异"),
        "20230102": (88.0, "功能完整，积极参与团队协同"),
        "20230103": (82.0, "模块完成度较好，需注意考勤守时"),
        "20230104": (76.0, "基本完成核心任务，建议加强测试覆盖"),
    }
    for st in cs_students:
        if st.username in sample_scores:
            intern_sc, comment = sample_scores[st.username]
            att_sum = compute_student_attendance_summary(att_by_stu.get(st.id, []), cfg)
            fg = compute_final_grade(intern_sc, att_sum["attendance_score"], cfg)
            db.add(
                StudentGrade(
                    task_id=c3.id,
                    student_id=st.id,
                    internship_score=intern_sc,
                    attendance_score=att_sum["attendance_score"],
                    final_score=fg["final_score"],
                    grade_level=fg["grade_level"],
                    comment=comment,
                    updated_by=t1.id,
                )
            )

    for idx, st in enumerate(elite_students):
        intern_sc = 92.0 - idx * 3
        fg = compute_final_grade(intern_sc, 100.0, cfg)
        db.add(
            StudentGrade(
                task_id=c2.id,
                student_id=st.id,
                internship_score=intern_sc,
                attendance_score=100.0,
                final_score=fg["final_score"],
                grade_level=fg["grade_level"],
                comment="小班化数据库设计与调优表现良好",
                updated_by=t1.id,
            )
        )

    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
        print("Seed initial data completed.")
    finally:
        db.close()
