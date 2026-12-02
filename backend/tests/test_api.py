"""12 kịch bản nghiệm thu + các ca kiểm thử bổ sung chạy xuyên 4 vai trò qua HTTP thật (TestClient)."""
import pytest

P = "/api/v1"


def test_01_login_ok_and_wrong_password(client, login):
    assert client.post(f"{P}/auth/login", json={"username": "admin", "password": "x"}).status_code == 401
    assert client.get(f"{P}/auth/me", headers=login("admin", "Admin@123")).json()["role"] == "ADMIN"


def test_02_rbac_403_for_wrong_role(client, login):
    s_hdr = login("student1", "Student@123")
    assert client.get(f"{P}/users", headers=s_hdr).status_code == 403
    assert client.post(f"{P}/rooms", json={"room_code": "P999", "capacity": 10}, headers=s_hdr).status_code == 403
    assert client.get(f"{P}/tuitions", headers=login("teacher1", "Teacher@123")).status_code == 403
    assert client.get(f"{P}/users").status_code == 401


def test_03_locked_account_cannot_login_or_reuse_token(client, login):
    old_tok = login("student2", "Student@123")
    h = login("admin", "Admin@123")
    uid = next(u["id"] for u in client.get(f"{P}/users", headers=h).json() if u["username"] == "student2")
    assert client.patch(f"{P}/users/{uid}", json={"is_active": False}, headers=h).status_code == 200
    assert client.post(f"{P}/auth/login", json={"username": "student2", "password": "Student@123"}).status_code == 403
    assert client.get(f"{P}/students/me/grades", headers=old_tok).status_code == 401


def test_04_idor_student_sees_only_own_data(client, login):
    h = login("student1", "Student@123")
    g = client.get(f"{P}/students/me/grades", headers=h).json()
    assert g and all(x["student"] == "Nguyễn Minh Anh" for x in g)
    assert client.get(f"{P}/students/me/roadmap", headers=h).status_code == 200
    assert client.get(f"{P}/students/me/timetable", headers=h).status_code == 200
    assert client.get(f"{P}/students/me/tuitions", headers=h).status_code == 200
    assert client.get(f"{P}/students/2/roadmap", headers=h).status_code == 403  # đường dẫn quản trị bị chặn


def test_04b_admin_creates_teacher_and_assigns_class_tc04(client, login):
    h = login("admin", "Admin@123")
    rt = client.post(
        f"{P}/teachers",
        json={
            "username": "teacher4",
            "email": "teacher4@center.vn",
            "full_name": "Thầy Nam",
            "specialization": "IELTS",
            "certification": "IELTS 8.0",
            "hourly_rate": 400000,
        },
        headers=h,
    )
    assert rt.status_code == 201, rt.text
    tid = rt.json()["id"]
    rc = client.post(
        f"{P}/classes",
        json={
            "class_code": "IELTS-NEW",
            "course_id": 2,
            "teacher_id": tid,
            "default_room_id": 1,
            "start_date": "2026-10-01",
            "end_date": "2027-01-31",
            "max_students": 12,
        },
        headers=h,
    )
    assert rc.status_code == 201, rc.text
    th = login("teacher4", "Teacher@123")
    my_classes = client.get(f"{P}/classes", headers=th).json()
    assert [c["class_code"] for c in my_classes] == ["IELTS-NEW"]


def test_05_enroll_creates_three_records_and_blocks_duplicates_and_capacity(client, login):
    h = login("staff", "Staff@123")
    cid = next(c["id"] for c in client.get(f"{P}/classes", headers=h).json() if c["class_code"] == "GT-K05")
    r = client.post(f"{P}/classes/{cid}/enroll", json={"student_id": 6, "discount_amount": 100000, "due_date": "2026-12-30"}, headers=h)
    assert r.status_code == 201 and r.json()["tuition_id"]
    assert client.post(f"{P}/classes/{cid}/enroll", json={"student_id": 6}, headers=h).status_code == 400
    assert any(t["id"] == r.json()["tuition_id"] and t["net_amount"] == 3400000 for t in client.get(f"{P}/tuitions", headers=h).json())
    # Lớp sĩ số tối đa = 1 -> ghi danh học viên thứ 2 phải bị chặn 400
    c_small = client.post(
        f"{P}/classes",
        json={
            "class_code": "VIP-1",
            "course_id": 1,
            "teacher_id": 2,
            "default_room_id": 2,
            "start_date": "2026-10-01",
            "end_date": "2026-12-30",
            "max_students": 1,
        },
        headers=h,
    ).json()["id"]
    assert client.post(f"{P}/classes/{c_small}/enroll", json={"student_id": 1}, headers=h).status_code == 201
    assert client.post(f"{P}/classes/{c_small}/enroll", json={"student_id": 2}, headers=h).status_code == 400


def test_05b_roadmap_generate_http_is_idempotent_tc05(client, login):
    h = login("staff", "Staff@123")
    rs = client.post(
        f"{P}/students",
        json={"username": "student_new", "email": "snew@center.vn", "full_name": "HV Mới", "roadmap_track": "IELTS"},
        headers=h,
    )
    assert rs.status_code == 201, rs.text
    sid = rs.json()["id"]
    g1 = client.post(f"{P}/students/{sid}/roadmap/generate", headers=h)
    assert g1.status_code == 200 and g1.json()["created_steps"] == 4
    g2 = client.post(f"{P}/students/{sid}/roadmap/generate", headers=h)
    assert g2.status_code == 200 and g2.json()["created_steps"] == 0 and len(g2.json()["roadmap"]) == 4


def test_06_schedule_conflict_409_and_capacity_maintenance_400_and_crud(client, login):
    h = login("staff", "Staff@123")
    rooms = {r["room_code"]: r["id"] for r in client.get(f"{P}/rooms", headers=h).json()}
    cid = next(c["id"] for c in client.get(f"{P}/classes", headers=h).json() if c["class_code"] == "IELTS55-K08")
    # Trùng phòng + trùng giảng viên -> 409
    body = {"class_id": cid, "room_id": rooms["P101"], "day_of_week": 2, "start_time": "18:30:00", "end_time": "19:00:00"}
    r = client.post(f"{P}/schedules", json=body, headers=h)
    assert r.status_code == 409 and len(r.json()["conflicts"]) >= 2
    assert client.post(f"{P}/schedules/check-conflict", json=body, headers=h).json()["ok"] is False
    # Trùng giảng viên ở phòng khác -> 409
    body_gv = {"class_id": cid, "room_id": rooms["P201"], "day_of_week": 2, "start_time": "18:30:00", "end_time": "19:30:00"}
    assert client.post(f"{P}/schedules", json=body_gv, headers=h).status_code == 409
    # Thiếu sức chứa hoặc phòng bảo trì -> 400 (theo FR-07 & TC-06)
    body_cap = {"class_id": cid, "room_id": rooms["P102"], "day_of_week": 2, "start_time": "08:00:00", "end_time": "09:30:00"}
    assert client.post(f"{P}/schedules", json=body_cap, headers=h).status_code == 400
    body_mnt = {"class_id": cid, "room_id": rooms["P202"], "day_of_week": 2, "start_time": "08:00:00", "end_time": "09:30:00"}
    assert client.post(f"{P}/schedules", json=body_mnt, headers=h).status_code == 400
    # Xếp lịch hợp lệ -> sửa -> xóa
    ok = client.post(
        f"{P}/schedules",
        json={"class_id": cid, "room_id": rooms["P201"], "day_of_week": 8, "start_time": "08:00:00", "end_time": "10:00:00"},
        headers=h,
    )
    assert ok.status_code == 201 and ok.json()["fullcalendar_day"] == 0
    sid = ok.json()["id"]
    upd = client.put(
        f"{P}/schedules/{sid}",
        json={"class_id": cid, "room_id": rooms["P201"], "day_of_week": 8, "start_time": "08:30:00", "end_time": "10:30:00"},
        headers=h,
    )
    assert upd.status_code == 200 and upd.json()["start_time"] == "08:30"
    assert client.delete(f"{P}/schedules/{sid}", headers=h).status_code == 204


def test_07_installments_partial_to_paid_overdue_and_validation(client, login):
    h = login("staff", "Staff@123")
    ts = client.get(f"{P}/tuitions", headers=h).json()
    od = next(t for t in ts if t["is_overdue"])
    assert od["payment_status"] in ("UNPAID", "PARTIAL")
    assert client.post(f"{P}/tuitions/{od['id']}/transactions", json={"amount": od["remaining"] + 1, "method": "CASH"}, headers=h).status_code == 400
    assert client.post(f"{P}/tuitions/{od['id']}/transactions", json={"amount": 0, "method": "CASH"}, headers=h).status_code == 422
    half = round(od["remaining"] / 2)
    r1 = client.post(f"{P}/tuitions/{od['id']}/transactions", json={"amount": half, "method": "CASH"}, headers=h).json()
    assert r1["tuition"]["payment_status"] == "PARTIAL"
    r2 = client.post(f"{P}/tuitions/{od['id']}/transactions", json={"amount": r1["tuition"]["remaining"], "method": "QR"}, headers=h).json()
    assert r2["tuition"]["payment_status"] == "PAID" and not r2["tuition"]["is_overdue"]
    assert len(client.get(f"{P}/tuitions/{od['id']}/transactions", headers=h).json()) == 2


def test_08_grading_auto_total_rank_and_roadmap_unlock(client, login):
    s1 = login("student1", "Student@123")
    rm_before = client.get(f"{P}/students/me/roadmap", headers=s1).json()
    assert rm_before[1]["status"] == "IN_PROGRESS"  # Pre-IELTS chưa hoàn thành trước khi chấm cuối kỳ
    assert rm_before[2]["status"] == "PLANNED"
    staff = login("staff", "Staff@123")
    blocked = client.post(f"{P}/classes/2/enroll", json={"student_id": 1}, headers=staff)
    assert blocked.status_code == 400 and "mức trước" in blocked.json()["detail"]
    h = login("teacher1", "Teacher@123")
    gb = client.get(f"{P}/classes/1/gradebook", headers=h).json()
    eid = gb[0]["enrollment_id"]
    client.patch(f"{P}/enrollments/{eid}/attendance", json={"attended_sessions": 20}, headers=h)
    r = client.put(f"{P}/grades/{eid}", json={"quiz_score": 9, "midterm_score": 9, "final_score": 9, "teacher_comment": "Tốt"}, headers=h).json()
    assert r["total_score"] == 9.1 and r["grade_rank"] == "Xuất sắc"
    rm_after = client.get(f"{P}/students/me/roadmap", headers=s1).json()
    assert rm_after[1]["status"] == "COMPLETED"
    enrolled = client.post(f"{P}/classes/2/enroll", json={"student_id": 1}, headers=staff)
    assert enrolled.status_code == 201
    rm_enrolled = client.get(f"{P}/students/me/roadmap", headers=s1).json()
    assert rm_enrolled[2]["status"] == "IN_PROGRESS"

    s3 = login("student3", "Student@123")
    rm_s3 = client.get(f"{P}/students/me/roadmap", headers=s3).json()
    assert [step["status"] for step in rm_s3[1:3]] == ["COMPLETED", "COMPLETED"]
    backward = client.post(f"{P}/classes/1/enroll", json={"student_id": 3}, headers=staff)
    assert backward.status_code == 400 and "mức cao hơn" in backward.json()["detail"]


def test_09_teacher_only_own_class(client, login):
    assert client.get(f"{P}/classes/3/gradebook", headers=login("teacher1", "Teacher@123")).status_code == 403  # lớp GT-K05 của thầy Hùng
    assert len(client.get(f"{P}/classes", headers=login("teacher1", "Teacher@123")).json()) == 2


def test_10_email_is_202_background_and_logged(client, login, channel):
    h = login("teacher1", "Teacher@123")
    r = client.post(f"{P}/notifications/send-grades", json={"class_id": 1}, headers=h)
    assert r.status_code == 202 and r.json()["queued"] == 3
    logs = client.get(f"{P}/notifications/logs", headers=login("staff", "Staff@123")).json()
    assert len(channel.sent) == 3 and all(l["status"] == "SENT" for l in logs[:3]) and "Kết quả học tập" in channel.sent[0][1]


def test_11_failed_email_can_be_retried_and_tuition_reminder(client, login, channel):
    h = login("staff", "Staff@123")
    channel.fail_for.add("student1@center.vn")
    client.post(f"{P}/notifications/send-grades", json={"enrollment_id": 1}, headers=h)
    bad = next(l for l in client.get(f"{P}/notifications/logs", headers=h).json() if l["status"] == "FAILED")
    assert "SMTP" in bad["error"]
    channel.fail_for.clear()
    assert client.post(f"{P}/notifications/logs/{bad['id']}/retry", headers=h).status_code == 202
    assert next(l for l in client.get(f"{P}/notifications/logs", headers=h).json() if l["id"] == bad["id"])["status"] == "SENT"
    # Gửi nhắc học phí hóa đơn đang nợ
    od = next(t for t in client.get(f"{P}/tuitions", headers=h).json() if t["remaining"] > 0)
    assert client.post(f"{P}/notifications/send-tuition-reminder", json={"tuition_id": od["id"]}, headers=h).status_code == 202


def test_12_dashboard_revenue_matches_transactions(client, login):
    h = login("admin", "Admin@123")
    rev = client.get(f"{P}/reports/revenue-monthly?year=2026", headers=h).json()
    ts = client.get(f"{P}/tuitions", headers=h).json()
    assert round(sum(m["revenue"] for m in rev)) == round(sum(t["paid_amount"] for t in ts))
    d = client.get(f"{P}/reports/dashboard-summary", headers=h).json()
    assert d["total_outstanding"] > 0 and d["grade_distribution"] and d["active_students"] == 10


def test_13_validation_guards_prevent_500_on_duplicates_and_fk(client, login):
    h = login("admin", "Admin@123")
    # Trùng email user -> 400
    assert client.post(
        f"{P}/users",
        json={"username": "u_dup", "email": "admin@center.vn", "full_name": "Dup", "password": "Password@1", "role": "STAFF"},
        headers=h,
    ).status_code == 400
    # Xóa phòng đang gán default_room_id -> 400
    assert client.delete(f"{P}/rooms/1", headers=h).status_code == 400
    # PUT class kiểm tra phòng bảo trì & ngày kết thúc < ngày khai giảng -> 400
    assert client.put(
        f"{P}/classes/1",
        json={"class_code": "PRE-K12", "course_id": 2, "teacher_id": 1, "default_room_id": 4, "start_date": "2026-09-01", "end_date": "2027-02-28", "max_students": 10},
        headers=h,
    ).status_code == 400
    assert client.put(
        f"{P}/classes/1",
        json={"class_code": "PRE-K12", "course_id": 2, "teacher_id": 1, "default_room_id": 1, "start_date": "2026-09-10", "end_date": "2026-09-01", "max_students": 10},
        headers=h,
    ).status_code == 400
    # Xóa khóa học chưa tham chiếu -> 204; đang có lớp tham chiếu -> 400
    assert client.delete(f"{P}/courses/2", headers=h).status_code == 400
    c_new = client.post(
        f"{P}/courses",
        json={"course_code": "TMP-1", "name": "Temp", "category": "KIDS_ENGLISH", "roadmap_track": "Tiếng Anh thiếu nhi", "level_order": 1, "standard_tuition_fee": 1000000},
        headers=h,
    ).json()["id"]
    assert client.delete(f"{P}/courses/{c_new}", headers=h).status_code == 204


def test_14_auth_config_change_password_logout_and_rate_limit(client, login, monkeypatch):
    from app.core.config import settings

    assert client.get(f"{P}/auth/config").json()["allow_demo_login"] is True
    monkeypatch.setattr(settings, "ENV", "production")
    assert client.get(f"{P}/auth/config").json()["allow_demo_login"] is False
    monkeypatch.setattr(settings, "ENV", "development")
    h = login("student3", "Student@123")
    cp = client.post(
        f"{P}/auth/change-password",
        json={"current_password": "Student@123", "new_password": "NewPass@123"},
        headers=h,
    )
    assert cp.status_code == 200
    # Token cũ bị thu hồi ngay sau khi đổi mật khẩu
    assert client.get(f"{P}/auth/me", headers=h).status_code == 401
    new_h = {"Authorization": "Bearer " + cp.json()["access_token"]}
    assert client.get(f"{P}/auth/me", headers=new_h).status_code == 200
    # Logout thu hồi token hiện tại
    assert client.post(f"{P}/auth/logout", headers=new_h).status_code == 200
    assert client.get(f"{P}/auth/me", headers=new_h).status_code == 401
    # Rate limit đăng nhập sai 5 lần -> lần 6 trả 429
    for _ in range(5):
        assert client.post(f"{P}/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    r429 = client.post(f"{P}/auth/login", json={"username": "admin", "password": "wrong"})
    assert r429.status_code == 429 and "Retry-After" in r429.headers


def test_15_server_pagination_search_and_health(client, login):
    hp = client.get("/health")
    assert hp.status_code == 200 and hp.json()["database"] == "up"
    h = login("staff", "Staff@123")
    rs = client.get(f"{P}/students?roadmap_track=IELTS&page=1&page_size=3", headers=h)
    assert rs.status_code == 200 and len(rs.json()) == 3 and int(rs.headers["X-Total-Count"]) == 5
    rt = client.get(f"{P}/tuitions?overdue_only=true&page=1&page_size=5", headers=h)
    assert rt.status_code == 200 and len(rt.json()) >= 1 and all(x["is_overdue"] for x in rt.json())


def test_16_enrollment_drop_transfer_and_max_students_guard(client, login):
    h = login("staff", "Staff@123")
    # Không cho giảm max_students < số học viên đang học (PRE-K12 có 3 HV)
    assert (
        client.put(
            f"{P}/classes/1",
            json={"class_code": "PRE-K12", "course_id": 2, "teacher_id": 1, "default_room_id": 1, "start_date": "2026-09-01", "end_date": "2027-02-28", "max_students": 2},
            headers=h,
        ).status_code
        == 400
    )
    # Chuyển lớp student1 (enrollment 1 ở PRE-K12 đã đóng 6tr) sang GT-K05 (3.5tr)
    tr = client.post(f"{P}/enrollments/1/transfer", json={"target_class_id": 3}, headers=h)
    assert tr.status_code == 200 and tr.json()["tuition_id"]
    new_tid = tr.json()["tuition_id"]
    tuitions = {t["id"]: t for t in client.get(f"{P}/tuitions", headers=h).json()}
    assert tuitions[new_tid]["remaining"] == 0 and tuitions[new_tid]["payment_status"] == "PAID"
    # Hủy ghi danh lớp mới chuyển sang
    dr = client.post(f"{P}/enrollments/{tr.json()['enrollment_id']}/drop", headers=h)
    assert dr.status_code == 200 and dr.json()["status"] == "DROPPED"


def test_17_tuition_refund_void_and_report_sql_consistency(client, login):
    h = login("staff", "Staff@123")
    # Hóa đơn 2 (student2, 5.5tr còn nợ) -> thu 2tr -> hủy phiếu thu -> thu lại 3tr -> hoàn 1tr
    p1 = client.post(f"{P}/tuitions/2/transactions", json={"amount": 2000000, "method": "CASH"}, headers=h)
    assert p1.status_code == 201
    txs = client.get(f"{P}/tuitions/2/transactions", headers=h).json()
    tx_id = txs[0]["id"]
    v = client.post(f"{P}/tuitions/transactions/{tx_id}/void", json={"note": "Thu nhầm"}, headers=h)
    assert v.status_code == 201 and v.json()["tuition"]["paid_amount"] == 0
    assert client.post(f"{P}/tuitions/transactions/{tx_id}/void", json={}, headers=h).status_code == 400
    assert client.post(f"{P}/tuitions/2/transactions", json={"amount": 3000000, "method": "QR"}, headers=h).status_code == 201
    rf = client.post(f"{P}/tuitions/2/refund", json={"amount": 1000000, "method": "TRANSFER", "note": "Hoàn ưu đãi"}, headers=h)
    assert rf.status_code == 201 and rf.json()["tuition"]["paid_amount"] == 2000000
    # Doanh thu ròng báo cáo khớp tổng paid_amount các hóa đơn
    rev = client.get(f"{P}/reports/revenue-monthly?year=2026", headers=login("admin", "Admin@123")).json()
    ts = client.get(f"{P}/tuitions", headers=h).json()
    assert round(sum(m["revenue"] for m in rev)) == round(sum(t["paid_amount"] for t in ts))


def test_18_bulk_attendance_schedule_exceptions_and_stale_recovery(client, login):
    from datetime import datetime, timedelta
    from app.core.database import SessionLocal
    from app.domain.enums import EmailStatus, EmailType
    from app.models.entities import EmailLog

    th = login("teacher1", "Teacher@123")
    gb = client.get(f"{P}/classes/1/gradebook", headers=th).json()
    before0, before1 = gb[0]["attended"], gb[1]["attended"]
    items = [{"enrollment_id": gb[0]["enrollment_id"], "status": "PRESENT"}, {"enrollment_id": gb[1]["enrollment_id"], "status": "ABSENT"}]
    mk = client.post(f"{P}/classes/1/attendance/bulk", json={"session_date": "2026-11-26", "items": items}, headers=th)
    assert mk.status_code == 200 and mk.json()[0]["status"] == "PRESENT"
    gb_after = client.get(f"{P}/classes/1/gradebook", headers=th).json()
    assert gb_after[0]["attended"] == before0 + 1 and gb_after[1]["attended"] == before1

    sh = login("staff", "Staff@123")
    ex1 = client.post(
        f"{P}/schedules/1/exceptions",
        json={"original_date": "2026-12-24", "exception_type": "CANCELLED", "reason": "Nghỉ Giáng sinh"},
        headers=sh,
    )
    assert ex1.status_code == 201
    ex2 = client.post(
        f"{P}/schedules/1/exceptions",
        json={"original_date": "2026-12-31", "exception_type": "RESCHEDULED", "new_date": "2027-01-03", "new_start_time": "18:00:00", "new_end_time": "19:30:00"},
        headers=sh,
    )
    assert ex2.status_code == 201 and len(client.get(f"{P}/schedules/1/exceptions", headers=sh).json()) == 2
    assert client.delete(f"{P}/schedules/exceptions/{ex1.json()['id']}", headers=sh).status_code == 204

    with SessionLocal() as db:
        db.add(
            EmailLog(
                student_id=1,
                enrollment_id=1,
                recipient="stale@center.vn",
                email_type=EmailType.GRADE_REPORT,
                status=EmailStatus.PENDING,
                created_at=datetime.now() - timedelta(minutes=20),
            )
        )
        db.commit()
    rec = client.post(f"{P}/notifications/logs/recover-stale", headers=sh)
    assert rec.status_code == 200 and rec.json()["recovered"] >= 1


def test_19_ai_copilot_dip_fallback_idor_rate_limit_and_audit(client, login, monkeypatch):
    from app.core.config import settings
    from app.core.deps import get_ai_provider
    from app.domain.enums import AIStatus
    from app.main import app
    from app.services.ai import AIResponse

    sh = login("staff", "Staff@123")
    th = login("teacher1", "Teacher@123")
    s1h = login("student1", "Student@123")

    # 1. Fallback provider mặc định hoạt động không cần API key
    adv = client.post(f"{P}/ai/students/1/roadmap-advice", json={"focus_note": "Cần tăng Writing"}, headers=sh)
    assert adv.status_code == 200 and adv.json()["status"] == "FALLBACK" and "IELTS" in adv.json()["advice"]

    # 2. Student self-service chống IDOR
    assert client.get(f"{P}/ai/me/roadmap-advice", headers=s1h).status_code == 200
    assert client.post(f"{P}/ai/students/2/roadmap-advice", json={}, headers=s1h).status_code == 403

    # 3. Teacher chỉ dùng AI cho lớp mình phụ trách
    assert client.post(f"{P}/ai/grades/1/suggest-comment", json={"tone": "formal"}, headers=th).status_code == 200
    assert client.get(f"{P}/ai/classes/1/risk-summary", headers=th).status_code == 200
    assert client.get(f"{P}/ai/classes/3/risk-summary", headers=th).status_code == 403

    # 4. DIP Override + Graceful Fallback khi provider ngoài lỗi
    class FakeAI:
        def __init__(self, fail=False):
            self.fail = fail

        async def complete(self, req):
            if self.fail:
                raise RuntimeError("Upstream 503 timeout")
            return AIResponse(content="Mock LLM OK", provider="mock-llm", model="gpt-test", status=AIStatus.SUCCESS, token_usage=42, latency_ms=12)

        async def stream(self, req):
            yield "Mock"

    app.dependency_overrides[get_ai_provider] = lambda: FakeAI(fail=False)
    ok_res = client.post(f"{P}/ai/grades/1/suggest-comment", json={}, headers=th)
    assert ok_res.status_code == 200 and ok_res.json()["suggested_comment"] == "Mock LLM OK" and ok_res.json()["status"] == "SUCCESS"

    app.dependency_overrides[get_ai_provider] = lambda: FakeAI(fail=True)
    fb_res = client.post(f"{P}/ai/grades/1/suggest-comment", json={}, headers=th)
    assert fb_res.status_code == 200 and fb_res.json()["status"] == "FALLBACK"

    # Kiểm tra audit logs có bản ghi error_message khi fallback do provider lỗi
    logs = client.get(f"{P}/ai/logs?page=1&page_size=10", headers=sh)
    assert logs.status_code == 200 and int(logs.headers["X-Total-Count"]) >= 5
    assert any(x["error_message"] and "503" in x["error_message"] for x in logs.json())

    # 5. Lưu skill_scores trong bảng điểm & thông tin khóa học mở rộng
    g_upd = client.put(
        f"{P}/grades/1",
        json={"quiz_score": 8, "midterm_score": 8, "final_score": 8.5, "teacher_comment": "Khá tốt", "skill_scores": {"listening": 8.0, "writing": 7.0}},
        headers=th,
    )
    assert g_upd.status_code == 200 and g_upd.json()["skill_scores"]["writing"] == 7.0

    # 6. Quota AI Rate Limit theo user
    monkeypatch.setattr(settings, "AI_RATE_LIMIT_MAX", 2)
    assert client.post(f"{P}/ai/students/1/roadmap-advice", json={}, headers=login("admin", "Admin@123")).status_code == 200
    ah = login("admin", "Admin@123")
    assert client.post(f"{P}/ai/students/1/roadmap-advice", json={}, headers=ah).status_code == 200
    r429 = client.post(f"{P}/ai/students/1/roadmap-advice", json={}, headers=ah)
    assert r429.status_code == 429 and "Retry-After" in r429.headers


def test_20_public_register_and_initial_admin_setup_guard(client):
    from app.core.database import Base, SessionLocal, engine
    from app.models.entities import User

    # 1. Khi DB đã có dữ liệu seed -> needs_setup=False và /setup-admin bị chặn 403
    cfg = client.get(f"{P}/auth/config").json()
    assert cfg["needs_setup"] is False
    assert (
        client.post(
            f"{P}/auth/setup-admin",
            json={"username": "adm2", "email": "adm2@c.vn", "full_name": "Adm2", "password": "Password@1"},
        ).status_code
        == 403
    )

    # 2. Học viên tự đăng ký tài khoản -> luôn ép role=STUDENT và cấp JWT dùng ngay /me
    reg = client.post(
        f"{P}/auth/register",
        json={
            "username": "newstudent",
            "email": "newstudent@center.vn",
            "full_name": "Học viên Tự đăng ký",
            "password": "Password@123",
            "phone": "0909123456",
            "roadmap_track": "IELTS",
            "target_goal": "IELTS 6.5",
        },
    )
    assert reg.status_code == 201 and reg.json()["user"]["role"] == "STUDENT"
    hdr = {"Authorization": "Bearer " + reg.json()["access_token"]}
    assert client.get(f"{P}/students/me/roadmap", headers=hdr).status_code == 200
    assert client.get(f"{P}/users", headers=hdr).status_code == 403
    assert (
        client.post(
            f"{P}/auth/register",
            json={"username": "newstudent", "email": "other@c.vn", "full_name": "Dup", "password": "Password@123"},
        ).status_code
        == 400
    )

    # 3. Giả lập DB rỗng 100% -> needs_setup=True, cho tạo 1 ADMIN duy nhất rồi tự khóa 403
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        assert db.query(User).count() == 0
    assert client.get(f"{P}/auth/config").json()["needs_setup"] is True
    adm = client.post(
        f"{P}/auth/setup-admin",
        json={"username": "firstadmin", "email": "first@center.vn", "full_name": "First Admin", "password": "Password@123"},
    )
    assert adm.status_code == 201 and adm.json()["user"]["role"] == "ADMIN"
    assert client.get(f"{P}/auth/config").json()["needs_setup"] is False
    assert (
        client.post(
            f"{P}/auth/setup-admin",
            json={"username": "secadmin", "email": "sec@center.vn", "full_name": "Second", "password": "Password@123"},
        ).status_code
        == 403
    )


def test_21_reenroll_after_drop_resets_attendance_grades_and_tuition(client, login):
    from app.core.database import SessionLocal
    from app.models.entities import Attendance, Enrollment

    sh = login("staff", "Staff@123")
    th = login("teacher2", "Teacher@123")
    # Tạo lớp VIP mới (GT-1, thầy Hùng GV002) cho student6 chưa từng học lớp này
    cid = client.post(
        f"{P}/classes",
        json={
            "class_code": "GT-REENROLL",
            "course_id": 5,
            "teacher_id": 2,
            "default_room_id": 2,
            "start_date": "2026-09-01",
            "end_date": "2027-02-28",
            "max_students": 5,
        },
        headers=sh,
    ).json()["id"]
    enr = client.post(f"{P}/classes/{cid}/enroll", json={"student_id": 6, "due_date": "2026-12-30"}, headers=sh)
    assert enr.status_code == 201
    eid, tid = enr.json()["enrollment_id"], enr.json()["tuition_id"]

    # Điểm danh + chấm điểm + thu một phần học phí
    assert client.post(
        f"{P}/classes/{cid}/attendance/bulk",
        json={"session_date": "2026-10-05", "items": [{"enrollment_id": eid, "status": "PRESENT"}]},
        headers=th,
    ).status_code == 200
    assert client.put(
        f"{P}/grades/{eid}",
        json={"quiz_score": 8, "midterm_score": 8, "final_score": 9, "teacher_comment": "Cũ", "skill_scores": {"speaking": 8.0}},
        headers=th,
    ).status_code == 200
    assert client.post(f"{P}/tuitions/{tid}/transactions", json={"amount": 1000000, "method": "CASH"}, headers=sh).status_code == 201

    # Drop -> Refund sau DROP -> kiểm tra dư nợ vẫn = 0 (PAID) và không thu thêm được
    assert client.post(f"{P}/enrollments/{eid}/drop", headers=sh).status_code == 200
    rf = client.post(f"{P}/tuitions/{tid}/refund", json={"amount": 1000000, "method": "CASH"}, headers=sh)
    assert rf.status_code == 201 and rf.json()["tuition"]["paid_amount"] == 0 and rf.json()["tuition"]["remaining"] == 0
    assert rf.json()["tuition"]["payment_status"] == "PAID"
    assert client.post(f"{P}/tuitions/{tid}/transactions", json={"amount": 500000, "method": "CASH"}, headers=sh).status_code == 400

    # Ghi danh lại cùng lớp -> reset sạch attendances, attended_sessions, điểm & hóa đơn
    re_enr = client.post(f"{P}/classes/{cid}/enroll", json={"student_id": 6, "discount_amount": 500000, "due_date": "2027-01-30"}, headers=sh)
    assert re_enr.status_code == 201 and re_enr.json()["enrollment_id"] == eid
    gb = client.get(f"{P}/classes/{cid}/gradebook", headers=th).json()
    row = next(r for r in gb if r["enrollment_id"] == eid)
    assert row["attended"] == 0 and row["quiz_score"] == 0 and row["midterm_score"] == 0 and row["final_score"] == 0
    assert row["total_score"] == 0 and row["grade_rank"] is None and row["teacher_comment"] is None and row["skill_scores"] is None
    tu = next(t for t in client.get(f"{P}/tuitions", headers=sh).json() if t["id"] == tid)
    assert tu["paid_amount"] == 0 and tu["discount_amount"] == 500000 and tu["remaining"] == 3000000 and tu["payment_status"] == "UNPAID"
    with SessionLocal() as db:
        assert db.query(Attendance).filter_by(enrollment_id=eid).count() == 0
        assert db.get(Enrollment, eid).status.value == "ACTIVE"


def test_22_schedule_exception_reschedule_conflict_checks(client, login):
    sh = login("staff", "Staff@123")
    # Schedule 5 = GT-K05 (GV002, P102, Thứ 6 17:30-19:00). 2026-12-07 là Thứ Hai (dow=2), trùng PRE-K12 (P101, Cô Lan, 18:00-19:30).
    c_room = client.post(
        f"{P}/schedules/5/exceptions",
        json={
            "original_date": "2026-12-11",
            "exception_type": "RESCHEDULED",
            "new_date": "2026-12-07",
            "new_start_time": "18:30:00",
            "new_end_time": "19:30:00",
            "new_room_id": 1,
        },
        headers=sh,
    )
    assert c_room.status_code == 409 and any("Trùng phòng" in m for m in c_room.json()["conflicts"])

    # Schedule 3 = IELTS55-K08 (Cô Lan, P201). Dời sang Thứ Hai 2026-12-07 18:30-19:30 ở P201 -> trùng giảng viên với PRE-K12!
    c_gv = client.post(
        f"{P}/schedules/3/exceptions",
        json={
            "original_date": "2026-12-08",
            "exception_type": "RESCHEDULED",
            "new_date": "2026-12-07",
            "new_start_time": "18:30:00",
            "new_end_time": "19:30:00",
            "new_room_id": 3,
        },
        headers=sh,
    )
    assert c_gv.status_code == 409 and any("Giảng viên" in m for m in c_gv.json()["conflicts"])

    # Dời GT-K05 sang Chủ nhật 2026-12-06 ở P201 09:00-10:30 -> hợp lệ
    ok_sun = client.post(
        f"{P}/schedules/5/exceptions",
        json={
            "original_date": "2026-12-18",
            "exception_type": "RESCHEDULED",
            "new_date": "2026-12-06",
            "new_start_time": "09:00:00",
            "new_end_time": "10:30:00",
            "new_room_id": 3,
        },
        headers=sh,
    )
    assert ok_sun.status_code == 201

    # Dời một lịch khác sang đúng Chủ nhật 2026-12-06 P201 09:30-11:00 -> trùng lịch học bù -> 409
    c_makeup = client.post(
        f"{P}/schedules/3/exceptions",
        json={
            "original_date": "2026-12-15",
            "exception_type": "RESCHEDULED",
            "new_date": "2026-12-06",
            "new_start_time": "09:30:00",
            "new_end_time": "11:00:00",
            "new_room_id": 3,
        },
        headers=sh,
    )
    assert c_makeup.status_code == 409 and any("lịch bù" in m for m in c_makeup.json()["conflicts"])

    # Nếu PRE-K12 hủy buổi ngày 2026-12-07 thì lớp khác được phép mượn phòng P101 đúng khung giờ đó
    assert client.post(
        f"{P}/schedules/1/exceptions",
        json={"original_date": "2026-12-07", "exception_type": "CANCELLED", "reason": "Nghỉ"},
        headers=sh,
    ).status_code == 201
    ok_after_cancel = client.post(
        f"{P}/schedules/5/exceptions",
        json={
            "original_date": "2026-12-25",
            "exception_type": "RESCHEDULED",
            "new_date": "2026-12-07",
            "new_start_time": "18:00:00",
            "new_end_time": "19:30:00",
            "new_room_id": 1,
        },
        headers=sh,
    )
    assert ok_after_cancel.status_code == 201


def test_23_email_atomic_claim_and_worker_no_duplicate(client, login, tmp_path, monkeypatch):
    from datetime import datetime, timedelta
    from threading import Barrier
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.core.database import Base
    from app.domain.enums import EmailStatus, EmailType
    from app.models.entities import EmailLog
    from app.seed import seed_demo
    from app.services.notification import NotificationService
    import scripts.email_worker as email_worker

    # Dùng SQLite file riêng để test claim atomic giữa nhiều session/worker thật sự
    db_file = tmp_path / "worker.db"
    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    SessionTest = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(eng)
    with SessionTest() as db:
        seed_demo(db)
        e_log = EmailLog(
            student_id=1, enrollment_id=1, recipient="claim@center.vn",
            email_type=EmailType.GRADE_REPORT, status=EmailStatus.PENDING,
        )
        db.add(e_log)
        db.commit()
        lid = e_log.id

    sent = []

    class RecordingChannel:
        def send(self, to, subject, html):
            sent.append((to, subject))

    ch = RecordingChannel()
    barrier = Barrier(4)

    def worker_try(_):
        barrier.wait()
        with SessionTest() as db:
            return NotificationService(db, ch).claim_and_deliver(lid)[0]

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(worker_try, range(4)))

    assert outcomes.count(True) == 1 and outcomes.count(False) == 3
    assert len(sent) == 1

    # Chạy standalone email_worker.run_once() sau khi đã claim/sent -> không gửi lại và không báo failed
    monkeypatch.setattr(email_worker, "SessionLocal", SessionTest)
    monkeypatch.setattr(email_worker, "default_channel", lambda: ch)
    with SessionTest() as db:
        e_log2 = EmailLog(
            student_id=1, enrollment_id=1, recipient="batch@center.vn",
            email_type=EmailType.GRADE_REPORT, status=EmailStatus.PENDING,
        )
        e_stale = EmailLog(
            student_id=1, enrollment_id=1, recipient="proc@center.vn",
            email_type=EmailType.GRADE_REPORT, status=EmailStatus.PROCESSING,
            created_at=datetime.now() - timedelta(minutes=20),
        )
        db.add_all([e_log2, e_stale])
        db.commit()
    stats = email_worker.run_once(stale_minutes=10, batch_size=50)
    assert stats["recovered"] == 1 and stats["sent"] == 1 and stats["failed"] == 0 and len(sent) == 2

    # Retry 1 email FAILED cũ (> 20 phút) sau đó chạy recover_stale_pending -> không bị đánh dấu stale ngay lập tức
    with SessionTest() as db:
        old_fail = EmailLog(
            student_id=1, enrollment_id=1, recipient="oldfail@center.vn",
            email_type=EmailType.GRADE_REPORT, status=EmailStatus.FAILED,
            created_at=datetime.now() - timedelta(minutes=25),
        )
        db.add(old_fail)
        db.commit()
        old_id = old_fail.id
        svc = NotificationService(db, ch)
        svc.retry(old_id)
        assert svc.recover_stale_pending(older_than_minutes=10) == 0
        assert db.get(EmailLog, old_id).status == EmailStatus.PENDING


def test_24_concurrent_enroll_setup_admin_and_multiprocess_rate_limit(client, login, tmp_path, monkeypatch):
    import os
    import subprocess
    import sys
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from threading import Barrier
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    import app.core.database as db_mod
    import app.core.deps as deps_mod
    from app.core.config import settings
    from app.core.database import Base
    from app.core.security import SlidingWindowRateLimiter
    from app.main import app
    from app.models.entities import User

    # File-backed SQLite với pool mỗi thread 1 connection riêng (giống production) thay vì StaticPool đơn luồng
    race_db = tmp_path / "race.db"
    race_eng = create_engine(f"sqlite:///{race_db}", connect_args={"check_same_thread": False, "timeout": 30})
    RaceSession = sessionmaker(bind=race_eng, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(race_eng)
    monkeypatch.setattr(db_mod, "SessionLocal", RaceSession)

    def _override_db():
        s = RaceSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[deps_mod.get_db] = _override_db
    try:
        with TestClient(app) as race_client:
            # 1. Policy runtime & concurrent /auth/setup-admin
            monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTER", False)
            assert race_client.post(
                f"{P}/auth/register",
                json={"username": "u_off", "email": "u_off@c.vn", "full_name": "Off", "password": "Password@1"},
            ).status_code == 403
            monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTER", True)

            monkeypatch.setattr(settings, "ALLOW_INITIAL_ADMIN_SETUP", False)
            assert race_client.post(
                f"{P}/auth/setup-admin",
                json={"username": "adm_off", "email": "adm_off@c.vn", "full_name": "Adm", "password": "Password@1"},
            ).status_code == 403
            monkeypatch.setattr(settings, "ALLOW_INITIAL_ADMIN_SETUP", True)

            setup_barrier = Barrier(4)

            def try_setup(idx):
                setup_barrier.wait()
                return race_client.post(
                    f"{P}/auth/setup-admin",
                    json={"username": f"adm{idx}", "email": f"adm{idx}@c.vn", "full_name": f"Admin {idx}", "password": "Password@1"},
                ).status_code

            with ThreadPoolExecutor(max_workers=4) as pool:
                setup_codes = list(pool.map(try_setup, range(4)))
            assert setup_codes.count(201) == 1 and setup_codes.count(403) == 3
            with RaceSession() as db:
                assert db.query(User).count() == 1

            # 2. Concurrent enroll vào lớp max_students=1
            Base.metadata.drop_all(race_eng)
            Base.metadata.create_all(race_eng)
            from app.seed import seed_demo
            with RaceSession() as db:
                seed_demo(db)
            lr = race_client.post(f"{P}/auth/login", json={"username": "staff", "password": "Staff@123"})
            assert lr.status_code == 200
            staff_h = {"Authorization": "Bearer " + lr.json()["access_token"]}
            vip_id = race_client.post(
                f"{P}/classes",
                json={
                    "class_code": "VIP-RACE",
                    "course_id": 1,
                    "teacher_id": 2,
                    "default_room_id": 2,
                    "start_date": "2026-10-01",
                    "end_date": "2026-12-30",
                    "max_students": 1,
                },
                headers=staff_h,
            ).json()["id"]

            enroll_barrier = Barrier(4)

            def try_enroll(sid):
                enroll_barrier.wait()
                return race_client.post(f"{P}/classes/{vip_id}/enroll", json={"student_id": sid}, headers=staff_h).status_code

            with ThreadPoolExecutor(max_workers=4) as pool:
                enr_codes = list(pool.map(try_enroll, [1, 2, 3, 4]))
            assert enr_codes.count(201) == 1 and enr_codes.count(400) == 3

            # 4. Proxy IP header trust check
            monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", True)
            monkeypatch.setattr(settings, "LOGIN_RATE_LIMIT_MAX", 1)
            assert race_client.post(f"{P}/auth/login", json={"username": "admin", "password": "bad"}, headers={"X-Real-IP": "10.0.0.1"}).status_code == 401
            assert race_client.post(f"{P}/auth/login", json={"username": "admin", "password": "bad"}, headers={"X-Real-IP": "10.0.0.1"}).status_code == 429
            assert race_client.post(f"{P}/auth/login", json={"username": "admin", "password": "bad"}, headers={"X-Real-IP": "10.0.0.2"}).status_code == 401
    finally:
        app.dependency_overrides.pop(deps_mod.get_db, None)
        race_eng.dispose()

    # 3. Multi-process rate limiter dùng chung DB (2 tiến trình OS tách biệt cùng chia sẻ SQLite file)
    rl_db = tmp_path / "shared_rl.db"
    rl_url = f"sqlite:///{rl_db}"
    eng = create_engine(rl_url)
    Base.metadata.create_all(eng)
    eng.dispose()

    backend_dir = str(Path(__file__).resolve().parent.parent)
    sub_code = (
        "from app.core.security import SlidingWindowRateLimiter; "
        "lim = SlidingWindowRateLimiter(lambda: 3, lambda: 60, namespace='mp'); "
        "import sys; print(lim.consume(sys.argv[1]))"
    )
    env = os.environ.copy()
    env["DATABASE_URL"] = rl_url
    env["RATE_LIMIT_BACKEND"] = "database"
    p1 = subprocess.run([sys.executable, "-c", sub_code, "user-1"], cwd=backend_dir, env=env, capture_output=True, text=True, check=True)
    p2 = subprocess.run([sys.executable, "-c", sub_code, "user-1"], cwd=backend_dir, env=env, capture_output=True, text=True, check=True)
    p3 = subprocess.run([sys.executable, "-c", sub_code, "user-1"], cwd=backend_dir, env=env, capture_output=True, text=True, check=True)
    p4 = subprocess.run([sys.executable, "-c", sub_code, "user-1"], cwd=backend_dir, env=env, capture_output=True, text=True, check=True)
    assert [int(p1.stdout.strip()), int(p2.stdout.strip()), int(p3.stdout.strip())] == [0, 0, 0]
    assert int(p4.stdout.strip()) >= 1


def test_25_cors_and_production_config_validation(client):
    from app.core.config import Settings

    pre = client.options(
        f"{P}/auth/login",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Authorization, Content-Type"},
    )
    assert pre.status_code == 200
    assert pre.headers.get("access-control-allow-credentials") != "true"
    allowed = {m.strip().upper() for m in pre.headers.get("access-control-allow-methods", "").split(",")}
    assert {"GET", "POST", "PUT", "PATCH", "DELETE"}.issubset(allowed) and "*" not in allowed

    with pytest.raises(RuntimeError):
        Settings(ENV="production", SECRET_KEY="httt24-replace-with-random-64-char-secret-key-before-deploy!").validate_production()
    with pytest.raises(RuntimeError):
        Settings(
            ENV="production",
            SECRET_KEY="a" * 48,
            DATABASE_URL="mysql+pymysql://httt24_app:change_app_pw_please@db:3306/httt24",
        ).validate_production()


def test_26_link_existing_teacher_account(client, login):
    adm = login("admin", "Admin@123")
    stf = login("staff", "Staff@123")

    # Tạo 1 tài khoản TEACHER chưa có hồ sơ và 1 tài khoản STAFF
    orphan_u = client.post(
        f"{P}/users",
        json={"username": "orphan_gv", "email": "orphan_gv@center.vn", "full_name": "GV Chưa Hồ Sơ", "password": "Password@1", "role": "TEACHER"},
        headers=adm,
    )
    assert orphan_u.status_code == 201
    orphan_id = orphan_u.json()["id"]

    other_u = client.post(
        f"{P}/users",
        json={"username": "staff_extra", "email": "staff_extra@center.vn", "full_name": "NV Khác", "password": "Password@1", "role": "STAFF"},
        headers=adm,
    )
    assert other_u.status_code == 201
    other_id = other_u.json()["id"]

    # Non-admin bị chặn khi gọi unlinked-users / link
    assert client.get(f"{P}/teachers/unlinked-users", headers=stf).status_code == 403
    assert client.post(f"{P}/teachers/link", json={"user_id": orphan_id, "specialization": "IELTS"}, headers=stf).status_code == 403

    # Danh sách unlinked-users chỉ trả về đúng tài khoản TEACHER chưa có hồ sơ
    unlinked = client.get(f"{P}/teachers/unlinked-users", headers=adm)
    assert unlinked.status_code == 200
    assert [u["id"] for u in unlinked.json()] == [orphan_id]

    # Chặn sai role / không tồn tại / trùng mã giảng viên
    assert client.post(f"{P}/teachers/link", json={"user_id": 99999, "specialization": "IELTS"}, headers=adm).status_code == 404
    assert client.post(f"{P}/teachers/link", json={"user_id": other_id, "specialization": "IELTS"}, headers=adm).status_code == 400
    assert client.post(f"{P}/teachers/link", json={"user_id": orphan_id, "teacher_code": "GV001", "specialization": "IELTS"}, headers=adm).status_code == 400

    # Liên kết thành công (để trống teacher_code để tự sinh)
    linked = client.post(
        f"{P}/teachers/link",
        json={"user_id": orphan_id, "specialization": "Giao tiếp", "certification": "TESOL", "hourly_rate": 320000},
        headers=adm,
    )
    assert linked.status_code == 201
    body = linked.json()
    assert body["user_id"] == orphan_id and body["username"] == "orphan_gv" and body["teacher_code"].startswith("GV")

    # Sau khi liên kết: không còn trong unlinked-users và không cho liên kết lại lần 2
    assert client.get(f"{P}/teachers/unlinked-users", headers=adm).json() == []
    assert client.post(f"{P}/teachers/link", json={"user_id": orphan_id, "specialization": "IELTS"}, headers=adm).status_code == 400
