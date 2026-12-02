from datetime import date, time
from decimal import Decimal
from types import SimpleNamespace as NS
import pytest
from app.domain.enums import CourseCategory, EnrollStatus, PaymentStatus, Role, RoomStatus
from app.domain.errors import DomainError
from app.domain.strategies import *
from app.models.entities import ClassSchedule, Course, Enrollment, Grade, Room, Tuition, User


def g(a, q, m, f): return NS(attendance_score=a, quiz_score=q, midterm_score=m, final_score=f)


def test_academic_weights_10_20_30_40():
    assert AcademicEnglishGrading().calculate_total(g(10, 8, 6, 7)) == pytest.approx(0.1*10 + 0.2*8 + 0.3*6 + 0.4*7)

def test_communication_weights():
    assert CommunicationGrading().calculate_total(g(10, 10, 5, 5)) == pytest.approx(2 + 2 + 1 + 2)

def test_kids_english_ignores_midterm():
    assert KidsEnglishGrading().calculate_total(g(10, 10, 0, 10)) == 10
    assert KidsEnglishGrading().calculate_total(g(10, 10, 3, 10)) == KidsEnglishGrading().calculate_total(g(10, 10, 9, 10))

@pytest.mark.parametrize("cat", list(CourseCategory))
def test_lsp_every_strategy_returns_0_to_10(cat):
    s = GradingStrategyFactory.create(cat)
    for sc in [g(0, 0, 0, 0), g(10, 10, 10, 10), g(15, 15, 15, 15)]:
        assert 0.0 <= s.calculate_total(sc) <= 10.0

def test_rank_thresholds_differ_by_strategy():
    assert AcademicEnglishGrading().classify_rank(5.2, passing_score=5.5) == "Chưa đạt"
    assert AcademicEnglishGrading().classify_rank(5.2, passing_score=5.0) == "Đạt"
    assert CommunicationGrading().classify_rank(5.2, passing_score=5.0) == "Đạt"
    assert AcademicEnglishGrading().classify_rank(8.5, passing_score=5.0) == "Xuất sắc"


def test_grade_rank_uses_course_passing_score():
    course = Course(
        course_code="IE-RANK",
        name="IELTS",
        category=CourseCategory.ACADEMIC_ENGLISH,
        roadmap_track="IELTS",
        level_order=1,
        standard_tuition_fee=Decimal(4000),
        passing_score=5.0,
    )
    grade = Grade()
    grade.apply_scores(5.25, 5.25, 5.25, None)

    assert grade.recalculate(course, attended_sessions=10, total_sessions=20) is True
    assert grade.total_score == pytest.approx(5.22)
    assert grade.grade_rank == "Đạt"

    course.passing_score = 5.5
    assert grade.recalculate(course, attended_sessions=10, total_sessions=20) is False
    assert grade.grade_rank == "Chưa đạt"

def test_factory_maps_category_and_rejects_unknown():
    assert isinstance(GradingStrategyFactory.create(CourseCategory.KIDS_ENGLISH), KidsEnglishGrading)
    with pytest.raises(DomainError): GradingStrategyFactory.create("YOGA")

def mk(total=1000, disc=0, paid=0, due=date(2026, 12, 1)):
    return Tuition(total_amount=Decimal(total), discount_amount=Decimal(disc), paid_amount=Decimal(paid), due_date=due, payment_status=PaymentStatus.UNPAID)

def test_tuition_installments_become_paid():
    t = mk(1000, 200); t.apply_payment(300); assert t.payment_status == PaymentStatus.PARTIAL and t.remaining_balance == 500
    t.apply_payment(500); assert t.payment_status == PaymentStatus.PAID and t.remaining_balance == 0

@pytest.mark.parametrize("amt", [0, -5, 1001])
def test_tuition_rejects_invalid_amount(amt):
    with pytest.raises(DomainError): mk(1000).apply_payment(amt)

def test_tuition_overdue_is_dynamic():
    t = mk(1000, due=date(2026, 11, 1))
    assert t.is_overdue(date(2026, 11, 25)) and not t.is_overdue(date(2026, 10, 1))
    t.apply_payment(1000); assert not t.is_overdue(date(2026, 11, 25))

def test_schedule_overlap_and_fullcalendar_mapping():
    a = ClassSchedule(day_of_week=2, start_time=time(18), end_time=time(19, 30))
    assert a.overlaps_with(ClassSchedule(day_of_week=2, start_time=time(19), end_time=time(20)))
    assert not a.overlaps_with(ClassSchedule(day_of_week=2, start_time=time(19, 30), end_time=time(20)))
    assert not a.overlaps_with(ClassSchedule(day_of_week=3, start_time=time(18), end_time=time(19)))
    assert [ClassSchedule(day_of_week=d).fullcalendar_day for d in (2, 7, 8)] == [1, 6, 0]


def test_rich_domain_invariants_for_tuition_enrollment_grade_user_and_room():
    u = User(username="u1", email="u1@c.vn", password_hash="x", full_name="U1", role=Role.STUDENT, token_version=1)
    u.set_active(False)
    assert u.is_active is False and u.token_version == 2
    u.set_password_hash("y")
    assert u.token_version == 3

    r = Room(room_code="P9", capacity=10, status=RoomStatus.AVAILABLE)
    r.ensure_available_for(10)
    with pytest.raises(DomainError):
        r.ensure_available_for(11)

    t = mk(total=5000, paid=2000)
    e = Enrollment(student_id=1, class_id=1, attended_sessions=5, total_sessions=20, tuition=t)
    e.mark_dropped()
    assert e.status == EnrollStatus.DROPPED and t.remaining_balance == 0 and t.payment_status == PaymentStatus.PAID
    with pytest.raises(DomainError):
        e.record_attendance_count(21)

    c = Course(
        course_code="IE", name="IELTS", category=CourseCategory.ACADEMIC_ENGLISH,
        roadmap_track="IELTS", level_order=1, standard_tuition_fee=Decimal(4000), passing_score=5.0,
    )
    gr = Grade()
    gr.apply_scores(8.0, 7.0, 9.0, "Tốt", skill_scores={"listening": 8.0, "writing": 6.5})
    assert gr.recalculate(c, attended_sessions=20, total_sessions=20) is True
    assert gr.total_score == 8.3 and gr.skill_scores["writing"] == 6.5


def test_reactivate_resets_attendance_grade_and_paid_amount():
    c = Course(
        course_code="IE", name="IELTS", category=CourseCategory.ACADEMIC_ENGLISH,
        roadmap_track="IELTS", level_order=1, standard_tuition_fee=Decimal(4000), passing_score=5.0,
    )
    gr = Grade()
    gr.apply_scores(8.0, 7.0, 9.0, "Tốt", skill_scores={"listening": 8.0})
    gr.recalculate(c, attended_sessions=15, total_sessions=20)
    t = mk(total=4000, paid=1500)
    e = Enrollment(student_id=1, class_id=1, attended_sessions=15, total_sessions=20, tuition=t, grade=gr)
    e.mark_dropped()
    assert t.payment_status == PaymentStatus.PAID and t.remaining_balance == 0

    # Hoàn tiền sau DROPPED vẫn phải giữ remaining_balance == 0 (không nhảy ngược thành nợ)
    t.reverse_payment(1500)
    assert t.paid_amount == 0 and t.remaining_balance == 0 and t.payment_status == PaymentStatus.PAID

    # Không cho thu thêm học phí khi đã DROPPED
    with pytest.raises(DomainError):
        t.apply_payment(100)

    # Tái kích hoạt -> reset toàn bộ buổi học, điểm, skill_scores, paid_amount
    e.reactivate(total_sessions=24, fee=Decimal(5000), discount=Decimal(500), due_date=date(2027, 1, 15))
    assert e.status == EnrollStatus.ACTIVE and e.attended_sessions == 0 and e.total_sessions == 24
    assert gr.total_score == 0.0 and gr.attendance_score == 0.0 and gr.grade_rank is None
    assert gr.teacher_comment is None and gr.skill_scores is None
    assert t.total_amount == 5000 and t.discount_amount == 500 and t.paid_amount == 0
    assert t.remaining_balance == 4500 and t.payment_status == PaymentStatus.UNPAID
