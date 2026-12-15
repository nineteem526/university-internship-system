import io
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import openpyxl

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def run_all_tests() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="internship_e2e_"))
    tmp_db = tmp_dir / "test.db"
    tmp_cfg = tmp_dir / "workload_config.yaml"
    shutil.copy2(BACKEND_DIR / "config" / "workload_config.yaml", tmp_cfg)

    os.environ["ENV_FILE"] = str(tmp_dir / ".env.test")
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_db.as_posix()}"
    os.environ["WORKLOAD_CONFIG_PATH"] = str(tmp_cfg)
    os.environ["UPLOAD_ROOT"] = str(tmp_dir / "uploads")
    os.environ["PUBLIC_BASE_URL"] = "http://42.121.217.198:8001"
    os.environ["EXPOSE_DEMO_PASSWORDS"] = "false"
    os.environ["SEED_ADMIN_PASSWORD"] = "TestAdmin#2026!"
    os.environ["SEED_TEACHER_PASSWORD"] = "TestTeacher#2026!"
    os.environ["SEED_STUDENT_PASSWORD"] = "TestStudent#2026!"
    os.environ["JWT_SECRET"] = "test-jwt-secret-key-for-e2e-suite-2026"

    import seed_data
    from app.routers import documents
    tmp_uploads = tmp_dir / "uploads"
    tmp_uploads.mkdir(parents=True, exist_ok=True)
    seed_data.UPLOAD_ROOT = tmp_uploads
    documents.UPLOAD_ROOT = tmp_uploads

    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        # 1. Health check (GET and HEAD)
        r = client.get("/api/health")
        assert r.status_code == 200 and r.json()["status"] == "ok", r.text
        assert r.json()["public_url_configured"] is True
        assert client.head("/api/health").status_code == 200

        # 2. Auth, hidden demo password & RBAC
        demo_r = client.get("/api/auth/demo-accounts")
        assert demo_r.status_code == 200
        assert demo_r.json()["default_password"] == ""

        # Legacy weak password must fail when custom seed passwords are used
        assert client.post("/api/auth/login", json={"username": "admin", "password": "123456"}).status_code == 401
        r_bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
        assert r_bad.status_code == 401

        def login(username: str, password: str) -> dict:
            resp = client.post("/api/auth/login", json={"username": username, "password": password})
            assert resp.status_code == 200, f"Login failed for {username}: {resp.text}"
            return resp.json()

        admin_auth = login("admin", "TestAdmin#2026!")
        t1_auth = login("T1001", "TestTeacher#2026!")
        t2_auth = login("T1002", "TestTeacher#2026!")
        t3_auth = login("T1003", "TestTeacher#2026!")
        stu_auth = login("20230101", "TestStudent#2026!")

        admin_hdr = {"Authorization": f"Bearer {admin_auth['access_token']}"}
        t1_hdr = {"Authorization": f"Bearer {t1_auth['access_token']}"}
        t2_hdr = {"Authorization": f"Bearer {t2_auth['access_token']}"}
        t3_hdr = {"Authorization": f"Bearer {t3_auth['access_token']}"}
        stu_hdr = {"Authorization": f"Bearer {stu_auth['access_token']}"}

        # RBAC block check
        assert (
            client.post(
                "/api/tasks",
                headers=stu_hdr,
                json={
                    "semester": "2026-2027-1",
                    "course_code": "X",
                    "course_name": "X",
                    "course_category": "普通课",
                    "internship_type": "其他实习（含社会实践）：包括实训和课程设计等",
                    "credits": 1,
                    "class_name": "计算机2301班",
                    "student_count": 30,
                    "start_week": 1,
                    "duration_weeks": 1,
                    "signup_deadline": (datetime.now() + timedelta(days=5)).isoformat(),
                },
            ).status_code
            == 403
        )

        # 3. Similar task recommendation (1 year ago same semester)
        rec_r = client.get(
            "/api/tasks/recommend-previous",
            params={"semester": "2026-2027-1", "course_name": "软件工程实习", "course_code": "5105500"},
            headers=admin_hdr,
        )
        assert rec_r.status_code == 200, rec_r.text
        rec_data = rec_r.json()
        assert rec_data["target_semester"] == "2025-2026-1"
        assert rec_data["candidates"][0]["course_name"] == "软件工程实习"
        assert rec_data["candidates"][0]["similarity_score"] == 100.0
        assert rec_data["candidates"][0]["is_recommended"] is True

        # 4. Create new task
        future_deadline = (datetime.now() + timedelta(days=5)).replace(microsecond=0).isoformat()
        create_r = client.post(
            "/api/tasks",
            headers=admin_hdr,
            json={
                "semester": "2026-2027-1",
                "course_code": "5109999",
                "course_name": "智能制造创新实训",
                "course_nature": "实践必修课",
                "course_category": "普通课",
                "internship_type": "机电工程训练中心、汽车修理实习、创新实习",
                "credits": 2.0,
                "class_name": "计算机2301班",
                "student_count": 40,
                "start_week": 17,
                "duration_weeks": 2,
                "requirements": "自动化测试全流程任务",
                "signup_deadline": future_deadline,
                "previous_task_id": rec_data["recommended_task_id"],
            },
        )
        assert create_r.status_code == 200, create_r.text
        new_task = create_r.json()
        new_task_id = new_task["id"]
        assert new_task["status"] == "open_signup"
        assert new_task["student_actual_count"] == 6  # auto-attached 计算机2301班 6 students

        # 5. Teacher signup, duplicate reject, cancel & re-apply
        assert client.post(f"/api/tasks/{new_task_id}/signup", headers=t1_hdr, json={"note": "T1报名"}).status_code == 200
        assert client.post(f"/api/tasks/{new_task_id}/signup", headers=t1_hdr, json={"note": "重复"}).status_code == 400
        assert client.post(f"/api/tasks/{new_task_id}/signup", headers=t2_hdr, json={"note": "T2报名"}).status_code == 200
        assert client.delete(f"/api/tasks/{new_task_id}/signup", headers=t2_hdr).status_code == 200
        assert client.post(f"/api/tasks/{new_task_id}/signup", headers=t2_hdr, json={"note": "T2重报"}).status_code == 200

        my_signups = client.get("/api/signups/my", headers=t1_hdr).json()
        assert any(s["task_id"] == new_task_id and s["signup_status"] == "applied" for s in my_signups)

        # 6. Audit before deadline must fail; early close unlocks audit
        assert (
            client.post(f"/api/tasks/{new_task_id}/audit", headers=admin_hdr, json={"teacher_id": t1_auth["user"]["id"]}).status_code
            == 400
        )
        assert client.post(f"/api/tasks/{new_task_id}/close-signup", headers=admin_hdr).status_code == 200

        # Check teacher history link endpoint
        hist_r = client.get(f"/api/teachers/{t1_auth['user']['id']}/history", headers=admin_hdr)
        assert hist_r.status_code == 200
        assert hist_r.json()["stats"]["total_tasks"] >= 4
        assert hist_r.json()["stats"]["total_workload"] > 0

        # Audit select T1001
        audit_r = client.post(
            f"/api/tasks/{new_task_id}/audit",
            headers=admin_hdr,
            json={"teacher_id": t1_auth["user"]["id"]},
        )
        assert audit_r.status_code == 200 and audit_r.json()["status"] == "in_progress"

        # 7. Document tree, teacher custom optional category enforcement, upload/download Chinese filename, copy from prev
        cat_create_r = client.post(
            "/api/doc-categories",
            headers=t1_hdr,
            json={"name": "教师扩展实验指导", "is_required": True, "task_id": new_task_id},
        )
        assert cat_create_r.status_code == 200
        custom_cat = cat_create_r.json()
        assert custom_cat["is_required"] is False  # Backend forces teacher-created category to optional
        assert custom_cat["is_system"] is False

        tree_r = client.get("/api/doc-categories/tree", params={"task_id": new_task_id}, headers=t1_hdr)
        assert tree_r.status_code == 200
        tree_data = tree_r.json()
        assert tree_data["has_previous_task"] is True
        assert len(tree_data["all_previous_documents"]) >= 1

        sample_bytes = "中文测试文档内容 - 持续改进版本\n".encode("utf-8")
        up_r = client.post(
            f"/api/tasks/{new_task_id}/documents/upload",
            headers=t1_hdr,
            data={"category_id": str(custom_cat["id"]), "remark": "测试上传"},
            files={"file": ("中文持续改进方案_测试.txt", io.BytesIO(sample_bytes), "text/plain")},
        )
        assert up_r.status_code == 200, up_r.text
        uploaded_doc = up_r.json()

        dl_r = client.get(f"/api/documents/{uploaded_doc['id']}/download", headers=t1_hdr)
        assert dl_r.status_code == 200
        assert dl_r.content == sample_bytes
        assert "filename*=UTF-8''" in dl_r.headers.get("content-disposition", "")

        prev_doc_id = tree_data["all_previous_documents"][0]["id"]
        copy_r = client.post(
            f"/api/tasks/{new_task_id}/documents/copy-from-previous",
            headers=t1_hdr,
            json={"source_doc_id": prev_doc_id},
        )
        assert copy_r.status_code == 200
        assert copy_r.json()["source_doc_id"] == prev_doc_id

        # Student roster: admin and responsible teacher may sync; unrelated roles cannot.
        roster_url = f"/api/tasks/{new_task_id}/students"
        original_roster = client.get(roster_url, headers=admin_hdr).json()
        roster_ids = [row["student_id"] for row in original_roster]
        for hdr in (admin_hdr, t1_hdr):
            response = client.put(roster_url, headers=hdr, json={"student_ids": roster_ids})
            assert response.status_code == 200, response.text
            assert response.json() == original_roster
        for hdr in (t2_hdr, stu_hdr):
            response = client.put(roster_url, headers=hdr, json={"student_ids": []})
            assert response.status_code == 403, response.text
            assert client.get(roster_url, headers=admin_hdr).json() == original_roster

        # 8. Select participant teachers
        part_r = client.put(
            f"/api/tasks/{new_task_id}/participants",
            headers=t1_hdr,
            json={"participant_teacher_ids": [t2_auth["user"]["id"], t3_auth["user"]["id"]]},
        )
        assert part_r.status_code == 200
        assert len(part_r.json()) == 3
        response = client.put(roster_url, headers=t2_hdr, json={"student_ids": roster_ids})
        assert response.status_code == 200, response.text
        assert response.json() == original_roster

        # 9. Attendance + Grades sync + Student inquiry
        task_students = client.get(f"/api/tasks/{new_task_id}/students", headers=t1_hdr).json()
        stu_map = {s["student_no"]: s["student_id"] for s in task_students}
        stu1_id = stu_map["20230101"]
        stu2_id = stu_map["20230102"]

        att_records_1 = [
            {"student_id": s["student_id"], "status": "absent" if s["student_no"] == "20230102" else "present", "remark": ""}
            for s in task_students
        ]
        assert (
            client.post(
                f"/api/tasks/{new_task_id}/attendance/batch",
                headers=t1_hdr,
                json={"attendance_date": "2026-12-09", "session_label": "上午", "records": att_records_1},
            ).status_code
            == 200
        )

        # Save grades: stu1=95 (att=100 -> 96.0), stu2=80 (att=90 -> 82.0)
        gr_r = client.post(
            f"/api/tasks/{new_task_id}/grades/batch",
            headers=t1_hdr,
            json={
                "grades": [
                    {"student_id": stu1_id, "internship_score": 95, "comment": "优秀"},
                    {"student_id": stu2_id, "internship_score": 80, "comment": "良好"},
                ]
            },
        )
        assert gr_r.status_code == 200
        rows_by_id = {row["student_id"]: row for row in gr_r.json()["rows"]}
        assert rows_by_id[stu1_id]["final_score"] == 96.0
        assert rows_by_id[stu2_id]["final_score"] == 82.0

        # Add another absent session for stu2 (att drops to 80 -> final drops to 80.0)
        att_records_2 = [
            {"student_id": s["student_id"], "status": "absent" if s["student_no"] == "20230102" else "present", "remark": ""}
            for s in task_students
        ]
        assert (
            client.post(
                f"/api/tasks/{new_task_id}/attendance/batch",
                headers=t1_hdr,
                json={"attendance_date": "2026-12-09", "session_label": "下午", "records": att_records_2},
            ).status_code
            == 200
        )
        gr_r2 = client.get(f"/api/tasks/{new_task_id}/grades", headers=t1_hdr).json()
        rows_by_id2 = {row["student_id"]: row for row in gr_r2["rows"]}
        assert rows_by_id2[stu2_id]["attendance_score"] == 80.0
        assert rows_by_id2[stu2_id]["final_score"] == 80.0

        # Student checks own grades
        stu_my = client.get("/api/student/my-internships", headers=stu_hdr).json()
        matched_stu_task = next(i for i in stu_my["internships"] if i["task_id"] == new_task_id)
        assert matched_stu_task["grade"]["final_score"] == 96.0

        # 10. Workload formulas & config update & 24-col Excel export
        all_wl = client.get("/api/workloads", params={"semester": "2026-2027-1"}, headers=admin_hdr).json()["rows"]
        wl_5105500 = next(w for w in all_wl if w["course_code"] == "5105500")
        assert wl_5105500["total_workload"] == 22.5
        assert [i["personal_workload"] for i in wl_5105500["items"]] == [11.25, 11.25]

        wl_5107160 = next(w for w in all_wl if w["course_code"] == "5107160")
        assert wl_5107160["total_workload"] == 40.0
        assert [i["personal_workload"] for i in wl_5107160["items"]] == [20.0, 20.0]

        # Preview new task: 2 weeks * (40/40) * 25 = 50.0
        prev_wl = client.get(f"/api/tasks/{new_task_id}/workload/preview", headers=t1_hdr).json()
        assert prev_wl["calculated"]["total_workload"] == 50.0

        # Mismatched sum must be rejected (400)
        bad_gen = client.post(
            f"/api/tasks/{new_task_id}/workload/generate",
            headers=t1_hdr,
            json={
                "items": [
                    {"teacher_id": t1_auth["user"]["id"], "role_type": "responsible", "personal_workload": 20.0},
                    {"teacher_id": t2_auth["user"]["id"], "role_type": "participant", "personal_workload": 20.0},
                    {"teacher_id": t3_auth["user"]["id"], "role_type": "participant", "personal_workload": 20.0},
                ]
            },
        )
        assert bad_gen.status_code == 400

        # Valid split: 20 + 15 + 15 = 50
        good_gen = client.post(
            f"/api/tasks/{new_task_id}/workload/generate",
            headers=t1_hdr,
            json={
                "remark": "按指导组人数分配",
                "items": [
                    {"teacher_id": t1_auth["user"]["id"], "role_type": "responsible", "personal_workload": 20.0},
                    {"teacher_id": t2_auth["user"]["id"], "role_type": "participant", "personal_workload": 15.0},
                    {"teacher_id": t3_auth["user"]["id"], "role_type": "participant", "personal_workload": 15.0},
                ],
            },
        )
        assert good_gen.status_code == 200 and good_gen.json()["total_workload"] == 50.0

        # Dynamic config update: change 普通课 N from 40 -> 50 => 2 * (40/50) * 25 = 40.0
        cfg_data = client.get("/api/config/workload", headers=admin_hdr).json()["config"]
        cfg_data["standard_class_size"]["普通课"] = 50
        assert client.put("/api/config/workload", headers=admin_hdr, json=cfg_data).status_code == 200
        prev_wl2 = client.get(f"/api/tasks/{new_task_id}/workload/preview", headers=t1_hdr).json()
        assert prev_wl2["calculated"]["standard_n"] == 50
        assert prev_wl2["calculated"]["total_workload"] == 40.0

        # Restore 普通课 N = 40
        cfg_data["standard_class_size"]["普通课"] = 40
        assert client.put("/api/config/workload", headers=admin_hdr, json=cfg_data).status_code == 200

        # Export 24-col Excel & inspect cells
        exp_r = client.get("/api/workloads/export", params={"semester": "2026-2027-1"}, headers=admin_hdr)
        assert exp_r.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(exp_r.content))
        ws = wb.active
        assert ws.max_column == 24
        assert ws.cell(1, 22).value == "实践指导教师个人工作量"
        assert ws.cell(2, 22).value == "姓名"
        assert ws.cell(2, 23).value == "个人工作量"
        all_values = [ws.cell(r_i, c_i).value for r_i in range(3, ws.max_row + 1) for c_i in range(1, 25)]
        assert 22.5 in all_values
        assert 11.25 in all_values
        assert 50 in all_values or 50.0 in all_values

        # QR endpoint check (must use configured PUBLIC_BASE_URL)
        qr_r = client.get("/api/system/mobile-qr")
        assert qr_r.status_code == 200
        assert qr_r.json()["url"] == "http://42.121.217.198:8001/m/tasks"
        assert qr_r.json()["qr_data_url"].startswith("data:image/png;base64,")

        # SPA routes check
        if (BACKEND_DIR.parent / "frontend" / "dist" / "index.html").is_file():
            assert client.get("/").status_code == 200
            assert client.head("/").status_code == 200
            assert client.get("/m/tasks").status_code == 200
            assert client.get("/tasks/1").status_code == 200
            assert client.get("/api/not-found-endpoint").status_code == 404

    # Cleanup temp directory safely
    shutil.rmtree(tmp_dir, ignore_errors=True)
    print("ALL E2E API TESTS PASSED!")


if __name__ == "__main__":
    run_all_tests()
