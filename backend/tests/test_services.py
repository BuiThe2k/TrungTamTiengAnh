from datetime import time
import pytest
from app.core.database import SessionLocal
from app.domain.enums import ClassStatus, EmailStatus, ExceptionType
from app.domain.errors import ConflictError, DomainError
from app.models.entities import Course, Student, SchoolClass, EmailLog
from app.repositories.sql import *
from app.seed import seed_demo
from app.services.core_services import ScheduleConflictService, LearningPathService
from app.services.notification import NotificationService


class Rec:
    def __init__(self, fail=False): self.fail, self.calls = fail, []
    def send(self, to, subject, html):
        if self.fail: raise RuntimeError("boom")
        self.calls.append((to, html))


def svc(db): return ScheduleConflictService(ScheduleRepository(db), ClassRepository(db), RoomRepository(db))
def cid(db, code): return db.query(SchoolClass).filter_by(class_code=code).one().id
def rid(db, code): return RoomRepository(db).list_all()[["P101", "P102", "P201", "P202"].index(code)].id


def test_room_conflict_teacher_conflict_maintenance_capacity():
    with SessionLocal() as db:
        s = svc(db)
        # PRE-K12 (Cô Lan, P101) thứ 2 18:00-19:30 -> thử xếp IELTS55 (cùng Cô Lan) vào P101 cùng giờ: trùng phòng + trùng GV
        e = s.find_conflicts(cid(db, "IELTS55-K08"), 2, time(18, 30), time(19), rid(db, "P101"))
        assert any("Trùng phòng" in x for x in e) and any("Giảng viên" in x for x in e)
        # phòng bảo trì + sức chứa nhỏ
        e = s.find_conflicts(cid(db, "IELTS55-K08"), 6, time(8), time(9), rid(db, "P202"))
        assert any("bảo trì" in x for x in e) and any("Sức chứa" in x for x in e)
        # khung giờ trống, phòng hợp lệ -> sạch
        assert s.find_conflicts(cid(db, "GT-K05"), 3, time(8), time(9), rid(db, "P102")) == []
        with pytest.raises(ConflictError): s.create(db, cid(db, "IELTS55-K08"), 2, time(18), time(19), rid(db, "P101"))
        with pytest.raises(DomainError): s.create(db, cid(db, "IELTS55-K08"), 6, time(8), time(9), rid(db, "P202"))


def test_seed_is_idempotent():
    with SessionLocal() as db:
        assert seed_demo(db) is False


def test_adjacent_slots_do_not_conflict():
    with SessionLocal() as db:
        assert svc(db).find_conflicts(cid(db, "GT-K05"), 2, time(19, 30), time(21), rid(db, "P101")) == []


def test_finished_class_is_ignored_for_recurring_and_rescheduled_conflicts():
    from datetime import date

    with SessionLocal() as db:
        finished = db.query(SchoolClass).filter_by(class_code="PRE-K12").one()
        finished.status = ClassStatus.FINISHED
        db.flush()
        service = svc(db)
        p101 = rid(db, "P101")

        assert service.find_conflicts(
            cid(db, "GT-K05"), 2, time(18, 30), time(19), p101
        ) == []

        friday_schedule = next(
            schedule
            for schedule in ScheduleRepository(db).for_class(cid(db, "GT-K05"))
            if schedule.day_of_week == 6
        )
        exception = service.add_exception(
            db,
            friday_schedule.id,
            date(2026, 10, 9),
            ExceptionType.RESCHEDULED,
            new_date=date(2026, 10, 6),
            new_start=time(18, 30),
            new_end=time(19),
            new_room_id=p101,
        )
        assert exception.id is not None


def test_database_constraints_reject_invalid_course_duration_and_attendance():
    from decimal import Decimal
    from sqlalchemy.exc import IntegrityError
    from app.domain.enums import CourseCategory
    from app.models.entities import Enrollment

    with SessionLocal() as db:
        db.add(
            Course(
                course_code="BAD-DURATION",
                name="Invalid duration",
                category=CourseCategory.ACADEMIC_ENGLISH,
                roadmap_track="IELTS",
                level_order=1,
                duration_sessions=0,
                standard_tuition_fee=Decimal(1),
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        enrollment = EnrollmentRepository(db).list_all()[0]
        enrollment.attended_sessions = enrollment.total_sessions + 1
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_roadmap_generation_is_idempotent():
    with SessionLocal() as db:
        s = db.query(Student).filter_by(student_code="HV2026001").one(); p = LearningPathService(db)
        assert p.generate(s.id) == 0                       # seed đã sinh đủ 4 chặng IELTS
        assert len(p.roadmap(s.id)) == 4


def test_notification_sent_with_mock_channel():
    with SessionLocal() as db:
        ch = Rec(); n = NotificationService(db, ch); e = EnrollmentRepository(db).list_all()[0]
        log = n.queue_grade_report(e.id); assert log.status == EmailStatus.PENDING
        n.deliver(log.id); db.refresh(log)
        assert log.status == EmailStatus.SENT and len(ch.calls) == 1 and e.student.user.full_name in ch.calls[0][1]


def test_notification_failure_is_logged_and_retryable():
    with SessionLocal() as db:
        e = EnrollmentRepository(db).list_all()[0]; n = NotificationService(db, Rec(fail=True))
        log = n.queue_grade_report(e.id); n.deliver(log.id); db.refresh(log)
        assert log.status == EmailStatus.FAILED and "boom" in log.error_message
        n.retry(log.id); assert log.status == EmailStatus.PENDING


def test_true_dip_tuition_service_runs_without_sql_session():
    from datetime import date
    from decimal import Decimal
    from app.domain.enums import PaymentStatus
    from app.models.entities import Tuition
    from app.services.core_services import TuitionService

    class FakeUoW:
        def __init__(self): self.commits = self.rollbacks = 0
        def commit(self): self.commits += 1
        def rollback(self): self.rollbacks += 1
        def flush(self): pass

    class FakeTuitionRepo:
        def __init__(self, t): self.t = t
        def get_for_update(self, tid): return self.t if tid == 99 else None

    class FakeTxRepo:
        def __init__(self): self.items = []
        def create(self, obj): self.items.append(obj); return obj

    uow = FakeUoW()
    t = Tuition(enrollment_id=1, total_amount=Decimal(2000), discount_amount=Decimal(0), paid_amount=Decimal(0), due_date=date(2026, 12, 30), payment_status=PaymentStatus.UNPAID)
    t.id = 99
    tx_repo = FakeTxRepo()
    ts = TuitionService(tuitions=FakeTuitionRepo(t), tx=tx_repo, uow=uow)
    tx = ts.pay(99, 500, "CASH", user_id=1)
    assert t.payment_status == PaymentStatus.PARTIAL and len(tx_repo.items) == 1 and tx.receipt_code.startswith("PT") and uow.commits == 1


def test_smtp_email_channel_supports_ssl_465_and_starttls_587(monkeypatch):
    import smtplib
    from app.core.config import settings
    from app.services.notification import SmtpEmailChannel

    calls = []

    class FakeSmtp:
        def __init__(self, mode, host, port, timeout=15):
            calls.append(("init", mode, host, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): calls.append(("starttls",))
        def login(self, u, p): calls.append(("login", u, p))
        def sendmail(self, frm, to, msg): calls.append(("sendmail", frm, to))

    monkeypatch.setattr(smtplib, "SMTP_SSL", lambda h, p, timeout=15: FakeSmtp("SSL", h, p, timeout))
    monkeypatch.setattr(smtplib, "SMTP", lambda h, p, timeout=15: FakeSmtp("STARTTLS", h, p, timeout))
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(settings, "SMTP_USER", "sender@gmail.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "app-pw")
    monkeypatch.setattr(settings, "SMTP_FROM", "sender@gmail.com")
    monkeypatch.setattr(settings, "SMTP_PORT", 465)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", None)

    SmtpEmailChannel().send("hv@center.vn", "Subj", "<p>Hi</p>")
    assert calls[0] == ("init", "SSL", "smtp.gmail.com", 465)
    assert ("starttls",) not in calls

    calls.clear()
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", None)
    SmtpEmailChannel().send("hv@center.vn", "Subj", "<p>Hi</p>")
    assert calls[0] == ("init", "STARTTLS", "smtp.gmail.com", 587)
    assert ("starttls",) in calls
