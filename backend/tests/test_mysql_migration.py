"""Kiểm tra migration Alembic + hành vi MySQL 8.0 thật (bỏ qua nếu không cấu hình HTTT24_TEST_MYSQL_URL)."""
import os
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

MYSQL_URL = os.getenv("HTTT24_TEST_MYSQL_URL")
BACKEND_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(not MYSQL_URL, reason="Set HTTT24_TEST_MYSQL_URL để chạy test migration trên MySQL 8.0 thật.")
def test_mysql_alembic_upgrade_downgrade_and_runtime():
    from app.core.config import settings
    eng = create_engine(MYSQL_URL)
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", MYSQL_URL.replace("%", "%%"))
    old_url = os.environ.get("DATABASE_URL")
    old_settings_url = settings.DATABASE_URL
    os.environ["DATABASE_URL"] = MYSQL_URL
    settings.DATABASE_URL = MYSQL_URL
    try:
        # Đảm bảo bắt đầu từ schema sạch
        with eng.begin() as conn:
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
            for t in inspect(conn).get_table_names():
                conn.execute(text(f"DROP TABLE IF EXISTS `{t}`"))
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))

        command.upgrade(cfg, "head")
        insp = inspect(eng)
        tables = set(insp.get_table_names())
        expected = {
            "users", "students", "teachers", "rooms", "courses", "learning_paths",
            "classes", "class_schedules", "schedule_exceptions", "enrollments",
            "attendances", "tuitions", "payment_transactions", "grades",
            "email_logs", "ai_interaction_logs", "rate_limit_hits", "alembic_version",
        }
        assert expected.issubset(tables)

        # Kiểm tra cột ENUM email_logs.status có PROCESSING và courses.category có KIDS_ENGLISH trên MySQL
        cols = {c["name"]: c for c in insp.get_columns("email_logs")}
        assert "PROCESSING" in getattr(cols["status"]["type"], "enums", ())
        cols_courses = {c["name"]: c for c in insp.get_columns("courses")}
        assert "KIDS_ENGLISH" in getattr(cols_courses["category"]["type"], "enums", ())
        assert "TALENT" not in getattr(cols_courses["category"]["type"], "enums", ())
        course_checks = {c["name"] for c in insp.get_check_constraints("courses")}
        enrollment_checks = {c["name"] for c in insp.get_check_constraints("enrollments")}
        assert "ck_course_duration_sessions" in course_checks
        assert "ck_enrollment_attended_sessions" in enrollment_checks

        # Test vận hành thật với Session MySQL (concurrent setup_admin, seed, concurrent enroll, email claim, rate limit)
        from concurrent.futures import ThreadPoolExecutor
        from datetime import date, timedelta
        from threading import Barrier
        from app.core.config import settings
        from app.core.security import SlidingWindowRateLimiter
        import app.core.database as db_mod
        from app.domain.enums import EmailStatus, EmailType, Role
        from app.domain.errors import DomainError, PermissionDenied
        from app.models.entities import Course, EmailLog, Room, SchoolClass, Student, Teacher, User
        from app.repositories.sql import SqlAlchemyUnitOfWork, UserRepository
        from app.services.catalog_services import UserAccountService
        from app.services.core_services import EnrollmentService
        from app.services.notification import NotificationService

        SessionMy = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
        old_sl = db_mod.SessionLocal
        db_mod.SessionLocal = SessionMy
        try:
            # 1. Concurrent setup_initial_admin trên MySQL thật (GET_LOCK)
            b_adm = Barrier(3)

            def try_mysql_adm(i):
                b_adm.wait()
                with SessionMy() as sdb:
                    svc = UserAccountService(SqlAlchemyUnitOfWork(sdb), UserRepository(sdb))
                    try:
                        svc.setup_initial_admin(f"adm{i}", f"adm{i}@center.vn", f"Admin {i}", "Password@123")
                        return "OK"
                    except (PermissionDenied, DomainError):
                        return "BLOCKED"

            with ThreadPoolExecutor(max_workers=3) as pool:
                adm_res = list(pool.map(try_mysql_adm, range(3)))
            assert adm_res.count("OK") == 1 and adm_res.count("BLOCKED") == 2

            # 2. Concurrent enroll (max_students=1) với MySQL FOR UPDATE
            with SessionMy() as sdb:
                # Tạo dữ liệu tối thiểu phục vụ enroll + email
                from app.core.security import hash_password
                ut = User(username="t_my", email="t@my.vn", password_hash=hash_password("Teacher@123"), full_name="T", role=Role.TEACHER)
                u1 = User(username="s1_my", email="s1@my.vn", password_hash=hash_password("Student@123"), full_name="S1", role=Role.STUDENT)
                u2 = User(username="s2_my", email="s2@my.vn", password_hash=hash_password("Student@123"), full_name="S2", role=Role.STUDENT)
                sdb.add_all([ut, u1, u2])
                sdb.flush()
                tr = Teacher(user_id=ut.id, teacher_code="GV900", specialization="IELTS")
                st1 = Student(user_id=u1.id, student_code="HV901", roadmap_track="IELTS")
                st2 = Student(user_id=u2.id, student_code="HV902", roadmap_track="IELTS")
                rm = Room(room_code="PMY1", capacity=10)
                cs = Course(course_code="CMY1", name="Course MY", category="ACADEMIC_ENGLISH", roadmap_track="IELTS", level_order=1, standard_tuition_fee=1000000)
                sdb.add_all([tr, st1, st2, rm, cs])
                sdb.flush()
                cl = SchoolClass(class_code="CLMY1", course_id=cs.id, teacher_id=tr.id, default_room_id=rm.id, start_date=date(2026, 9, 1), end_date=date(2026, 12, 30), max_students=1)
                sdb.add(cl)
                sdb.commit()
                cid, s1_id, s2_id = cl.id, st1.id, st2.id

            b_enr = Barrier(2)

            def try_mysql_enroll(sid):
                b_enr.wait()
                with SessionMy() as sdb:
                    try:
                        EnrollmentService(sdb).enroll(cid, sid)
                        return "OK"
                    except DomainError:
                        return "FULL"

            with ThreadPoolExecutor(max_workers=2) as pool:
                enr_res = list(pool.map(try_mysql_enroll, [s1_id, s2_id]))
            assert enr_res.count("OK") == 1 and enr_res.count("FULL") == 1

            # 3. Email claim atomic + RateLimiter trên MySQL thật
            from app.models.entities import Enrollment
            with SessionMy() as sdb:
                enr = sdb.query(Enrollment).first()
                assert enr is not None
                el = EmailLog(student_id=enr.student_id, enrollment_id=enr.id, recipient="s1@my.vn", email_type=EmailType.GRADE_REPORT, status=EmailStatus.PENDING)
                sdb.add(el)
                sdb.commit()
                eid = el.id

            class DummyCh:
                def __init__(self): self.calls = 0
                def send(self, to, subj, html): self.calls += 1

            dch = DummyCh()
            b_em = Barrier(2)

            def try_claim(_):
                b_em.wait()
                with SessionMy() as sdb:
                    return NotificationService(sdb, dch).claim_and_deliver(eid)[0]

            with ThreadPoolExecutor(max_workers=2) as pool:
                claim_res = list(pool.map(try_claim, range(2)))
            assert claim_res.count(True) == 1 and claim_res.count(False) == 1 and dch.calls == 1

            old_backend = settings.RATE_LIMIT_BACKEND
            settings.RATE_LIMIT_BACKEND = "database"
            try:
                rl = SlidingWindowRateLimiter(lambda: 2, lambda: 60, namespace="mysql_test")
                rl.reset()
                assert rl.consume("k1") == 0
                assert rl.consume("k1") == 0
                assert rl.consume("k1") >= 1
            finally:
                settings.RATE_LIMIT_BACKEND = old_backend
        finally:
            db_mod.SessionLocal = old_sl

        # Kiểm tra downgrade toàn bộ về base hoạt động sạch
        command.downgrade(cfg, "base")
        assert set(inspect(eng).get_table_names()) == {"alembic_version"}
    finally:
        settings.DATABASE_URL = old_settings_url
        if old_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_url
        eng.dispose()
