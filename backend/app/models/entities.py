"""16 bảng nghiệp vụ/AI và rate_limit_hits. Rich Domain Model chuẩn OOP."""
from datetime import date, datetime, time
from decimal import Decimal
from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, Date, DateTime, Enum, Float, ForeignKey, Index, Integer, Numeric,
    String, Text, Time, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.domain.enums import (
    AIFeature, AIStatus, AttendanceStatus, ClassStatus, CourseCategory, EmailStatus, EmailType,
    EnrollStatus, ExceptionType, PathStatus, PaymentStatus, Role, RoomStatus, StudentStatus, TxType,
)
from app.domain.errors import DomainError
from app.domain.strategies import GradingStrategyFactory
from app.models.mixins import CreatedAtMixin, TimestampMixin

ZERO = Decimal("0")


class User(TimestampMixin, Base):
    __tablename__ = "users"
    username: Mapped[str] = mapped_column(String(50), unique=True)
    email: Mapped[str] = mapped_column(String(120), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    full_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[Role] = mapped_column(Enum(Role))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=1)

    def revoke_sessions(self) -> None:
        self.token_version += 1

    def set_active(self, active: bool) -> None:
        self.is_active = active
        if not active:
            self.revoke_sessions()

    def set_password_hash(self, new_hash: str) -> None:
        self.password_hash = new_hash
        self.revoke_sessions()


class Student(TimestampMixin, Base):
    __tablename__ = "students"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    student_code: Mapped[str] = mapped_column(String(20), unique=True)
    dob: Mapped[date | None] = mapped_column(Date)
    phone: Mapped[str | None] = mapped_column(String(20))
    parent_phone: Mapped[str | None] = mapped_column(String(20))
    placement_score: Mapped[float | None] = mapped_column(Float)
    target_goal: Mapped[str | None] = mapped_column(String(100))
    roadmap_track: Mapped[str] = mapped_column(String(30))
    status: Mapped[StudentStatus] = mapped_column(Enum(StudentStatus), default=StudentStatus.ACTIVE)
    user: Mapped[User] = relationship()


class Teacher(TimestampMixin, Base):
    __tablename__ = "teachers"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    teacher_code: Mapped[str] = mapped_column(String(20), unique=True)
    specialization: Mapped[str] = mapped_column(String(50))
    certification: Mapped[str | None] = mapped_column(String(200))
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=ZERO)
    user: Mapped[User] = relationship()


class Room(TimestampMixin, Base):
    __tablename__ = "rooms"
    __table_args__ = (CheckConstraint("capacity > 0", name="ck_room_capacity"),)
    room_code: Mapped[str] = mapped_column(String(20), unique=True)
    capacity: Mapped[int] = mapped_column(Integer)
    status: Mapped[RoomStatus] = mapped_column(Enum(RoomStatus), default=RoomStatus.AVAILABLE)

    def availability_issues(self, max_students: int, context: str = "lớp") -> tuple[list[str], list[str]]:
        basic: list[str] = []
        cap: list[str] = []
        if self.status == RoomStatus.MAINTENANCE:
            basic.append(f"Phòng {self.room_code} đang bảo trì.")
        if self.capacity < max_students:
            cap.append(
                f"Sức chứa phòng {self.room_code} ({self.capacity}) nhỏ hơn sĩ số tối đa của {context} ({max_students})."
            )
        return basic, cap

    def ensure_available_for(self, max_students: int, context: str = "lớp") -> None:
        basic, cap = self.availability_issues(max_students, context=context)
        if basic or cap:
            raise DomainError("; ".join(basic + cap))


class Course(TimestampMixin, Base):
    __tablename__ = "courses"
    __table_args__ = (CheckConstraint("duration_sessions > 0", name="ck_course_duration_sessions"),)
    course_code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[CourseCategory] = mapped_column(Enum(CourseCategory))
    roadmap_track: Mapped[str] = mapped_column(String(30))
    level_order: Mapped[int] = mapped_column(Integer)
    duration_sessions: Mapped[int] = mapped_column(Integer, default=20)
    standard_tuition_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    passing_score: Mapped[float] = mapped_column(Float, default=5.0)
    target_cefr_or_band: Mapped[str | None] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(Text)


class LearningPath(TimestampMixin, Base):
    __tablename__ = "learning_paths"
    __table_args__ = (UniqueConstraint("student_id", "course_id"),)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    status: Mapped[PathStatus] = mapped_column(Enum(PathStatus), default=PathStatus.PLANNED)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    course: Mapped[Course] = relationship()

    def transition(self, status: PathStatus) -> None:
        self.status = status
        self.completed_at = datetime.now() if status == PathStatus.COMPLETED else None


class SchoolClass(TimestampMixin, Base):
    __tablename__ = "classes"
    __table_args__ = (CheckConstraint("end_date >= start_date", name="ck_class_dates"),)
    class_code: Mapped[str] = mapped_column(String(30), unique=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    default_room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    max_students: Mapped[int] = mapped_column(Integer)
    status: Mapped[ClassStatus] = mapped_column(Enum(ClassStatus), default=ClassStatus.OPEN)
    course: Mapped[Course] = relationship()
    teacher: Mapped[Teacher] = relationship()
    room: Mapped[Room] = relationship()

    def overlaps_period(self, other: "SchoolClass") -> bool:
        return self.start_date <= other.end_date and other.start_date <= self.end_date

    def ensure_can_enroll(self, active_count: int, label: str = "Lớp") -> None:
        if self.status == ClassStatus.FINISHED:
            raise DomainError(f"{label} đã kết thúc.")
        if active_count >= self.max_students:
            raise DomainError(f"{label} đã đủ sĩ số tối đa.")

    @staticmethod
    def ensure_valid_schedule(start_date: date, end_date: date, max_students: int, room: Room, active_count: int = 0) -> None:
        if room.status == RoomStatus.MAINTENANCE:
            raise DomainError("Phòng mặc định đang bảo trì.")
        if max_students > room.capacity:
            raise DomainError(f"Sĩ số tối đa ({max_students}) vượt sức chứa phòng ({room.capacity}).")
        if max_students < active_count:
            raise DomainError(f"Không thể giảm sĩ số tối đa ({max_students}) xuống thấp hơn số học viên đang học ({active_count}).")
        if end_date < start_date:
            raise DomainError("Ngày kết thúc phải sau ngày khai giảng.")


class ClassSchedule(TimestampMixin, Base):
    """day_of_week: 2..8 (Thứ 2 .. Chủ nhật)."""
    __tablename__ = "class_schedules"
    __table_args__ = (
        CheckConstraint("day_of_week BETWEEN 2 AND 8", name="ck_dow"),
        CheckConstraint("end_time > start_time", name="ck_time"),
        Index("ix_sched_room_day", "room_id", "day_of_week"),
    )
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"))
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    day_of_week: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    klass: Mapped[SchoolClass] = relationship()
    room: Mapped[Room] = relationship()

    def overlaps_with(self, other: "ClassSchedule") -> bool:
        return (
            self.day_of_week == other.day_of_week
            and self.start_time < other.end_time
            and other.start_time < self.end_time
        )

    @property
    def fullcalendar_day(self) -> int:
        return self.day_of_week - 1 if self.day_of_week < 8 else 0  # FullCalendar: 0 = Chủ nhật


class ScheduleException(TimestampMixin, Base):
    """Ngoại lệ lịch cho 1 ngày cụ thể (nghỉ lễ / dạy bù)."""
    __tablename__ = "schedule_exceptions"
    __table_args__ = (UniqueConstraint("schedule_id", "original_date"),)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("class_schedules.id"))
    original_date: Mapped[date] = mapped_column(Date)
    exception_type: Mapped[ExceptionType] = mapped_column(Enum(ExceptionType))
    new_date: Mapped[date | None] = mapped_column(Date)
    new_start_time: Mapped[time | None] = mapped_column(Time)
    new_end_time: Mapped[time | None] = mapped_column(Time)
    new_room_id: Mapped[int | None] = mapped_column(ForeignKey("rooms.id"))
    reason: Mapped[str | None] = mapped_column(String(200))
    schedule: Mapped[ClassSchedule] = relationship()
    new_room: Mapped[Room | None] = relationship()


class Enrollment(TimestampMixin, Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "class_id"),
        CheckConstraint(
            "attended_sessions >= 0 AND attended_sessions <= total_sessions",
            name="ck_enrollment_attended_sessions",
        ),
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"))
    attended_sessions: Mapped[int] = mapped_column(Integer, default=0)
    total_sessions: Mapped[int] = mapped_column(Integer, default=20)
    status: Mapped[EnrollStatus] = mapped_column(Enum(EnrollStatus), default=EnrollStatus.ACTIVE)
    student: Mapped[Student] = relationship()
    klass: Mapped[SchoolClass] = relationship()
    tuition: Mapped["Tuition"] = relationship(back_populates="enrollment", uselist=False)
    grade: Mapped["Grade"] = relationship(back_populates="enrollment", uselist=False)

    def mark_dropped(self) -> None:
        if self.status == EnrollStatus.DROPPED:
            raise DomainError("Học viên đã hủy ghi danh lớp này trước đó.")
        self.status = EnrollStatus.DROPPED
        if self.tuition:
            self.tuition.forgive_remaining_balance()

    def reactivate(self, total_sessions: int, fee: Decimal, discount: Decimal, due_date: date) -> None:
        self.status = EnrollStatus.ACTIVE
        self.attended_sessions = 0
        self.total_sessions = total_sessions
        if self.grade:
            self.grade.reset()
        if self.tuition:
            self.tuition.reset_for_enrollment(fee, discount, due_date)

    def record_attendance_count(self, attended: int) -> None:
        if not 0 <= attended <= self.total_sessions:
            raise DomainError(f"Số buổi có mặt phải từ 0 đến {self.total_sessions}.")
        self.attended_sessions = attended


class Attendance(TimestampMixin, Base):
    """Điểm danh chi tiết theo từng buổi học."""
    __tablename__ = "attendances"
    __table_args__ = (UniqueConstraint("enrollment_id", "session_date"),)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"))
    session_date: Mapped[date] = mapped_column(Date)
    status: Mapped[AttendanceStatus] = mapped_column(Enum(AttendanceStatus), default=AttendanceStatus.PRESENT)
    note: Mapped[str | None] = mapped_column(String(200))
    recorded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    enrollment: Mapped[Enrollment] = relationship()


class Tuition(TimestampMixin, Base):
    __tablename__ = "tuitions"
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"), unique=True)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=ZERO)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=ZERO)
    due_date: Mapped[date] = mapped_column(Date)
    payment_status: Mapped[PaymentStatus] = mapped_column(Enum(PaymentStatus), default=PaymentStatus.UNPAID)
    enrollment: Mapped[Enrollment] = relationship(back_populates="tuition")

    @property
    def net_amount(self) -> Decimal:
        return Decimal(self.total_amount) - Decimal(self.discount_amount or 0)

    @property
    def remaining_balance(self) -> Decimal:
        return self.net_amount - Decimal(self.paid_amount or 0)

    def is_overdue(self, today: date) -> bool:
        return self.remaining_balance > 0 and self.due_date < today

    def _sync_status(self) -> None:
        if self.remaining_balance <= 0:
            self.payment_status = PaymentStatus.PAID
        elif Decimal(self.paid_amount or 0) > 0:
            self.payment_status = PaymentStatus.PARTIAL
        else:
            self.payment_status = PaymentStatus.UNPAID

    def forgive_remaining_balance(self) -> None:
        """Khóa công nợ phần chưa đóng khi hủy ghi danh/chuyển lớp để không tính nợ quá hạn."""
        if self.remaining_balance > 0:
            self.discount_amount = Decimal(self.total_amount) - Decimal(self.paid_amount or 0)
            self._sync_status()

    def reset_for_enrollment(self, total_amount: Decimal, discount_amount: Decimal, due_date: date) -> None:
        self.total_amount = total_amount
        self.discount_amount = discount_amount
        self.paid_amount = ZERO
        self.due_date = due_date
        self._sync_status()

    def apply_payment(self, amount) -> None:
        if self.enrollment and self.enrollment.status == EnrollStatus.DROPPED:
            raise DomainError("Không thể thu học phí cho ghi danh đã hủy.")
        amount = Decimal(str(amount))
        if amount <= 0:
            raise DomainError("Số tiền thu phải lớn hơn 0.")
        if amount > self.remaining_balance:
            raise DomainError(f"Số tiền vượt công nợ còn lại ({self.remaining_balance}).")
        self.paid_amount = Decimal(self.paid_amount or 0) + amount
        self._sync_status()

    def reverse_payment(self, amount) -> None:
        amount = Decimal(str(amount))
        if amount <= 0:
            raise DomainError("Số tiền hoàn/hủy phải lớn hơn 0.")
        if amount > Decimal(self.paid_amount or 0):
            raise DomainError("Số tiền hoàn/hủy vượt quá số tiền đã thu.")
        self.paid_amount = Decimal(self.paid_amount or 0) - amount
        self._sync_status()
        if self.enrollment and self.enrollment.status == EnrollStatus.DROPPED:
            self.forgive_remaining_balance()


class PaymentTransaction(CreatedAtMixin, Base):
    __tablename__ = "payment_transactions"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_amount"), Index("ix_pay_paid_at", "paid_at"))
    tuition_id: Mapped[int] = mapped_column(ForeignKey("tuitions.id"))
    collected_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    receipt_code: Mapped[str] = mapped_column(String(30), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    method: Mapped[str] = mapped_column(String(20))
    tx_type: Mapped[TxType] = mapped_column(Enum(TxType), default=TxType.PAYMENT)
    void_of_id: Mapped[int | None] = mapped_column(ForeignKey("payment_transactions.id"))
    note: Mapped[str | None] = mapped_column(String(200))
    paid_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def ensure_voidable(self) -> None:
        if self.tx_type != TxType.PAYMENT:
            raise DomainError("Chỉ hủy được phiếu thu gốc (PAYMENT).")


class Grade(TimestampMixin, Base):
    __tablename__ = "grades"
    __table_args__ = (CheckConstraint("total_score BETWEEN 0 AND 10", name="ck_total"),)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"), unique=True)
    attendance_score: Mapped[float] = mapped_column(Float, default=0.0)
    quiz_score: Mapped[float] = mapped_column(Float, default=0.0)
    midterm_score: Mapped[float] = mapped_column(Float, default=0.0)
    final_score: Mapped[float] = mapped_column(Float, default=0.0)
    total_score: Mapped[float] = mapped_column(Float, default=0.0)
    grade_rank: Mapped[str | None] = mapped_column(String(20))
    teacher_comment: Mapped[str | None] = mapped_column(Text)
    skill_scores: Mapped[dict | None] = mapped_column(JSON)
    enrollment: Mapped[Enrollment] = relationship(back_populates="grade")

    def reset(self) -> None:
        self.attendance_score = 0.0
        self.quiz_score = 0.0
        self.midterm_score = 0.0
        self.final_score = 0.0
        self.total_score = 0.0
        self.grade_rank = None
        self.teacher_comment = None
        self.skill_scores = None

    def apply_scores(
        self, quiz: float, midterm: float, final: float, comment: str | None, skill_scores: dict | None = None
    ) -> None:
        self.quiz_score = quiz
        self.midterm_score = midterm
        self.final_score = final
        self.teacher_comment = comment
        if skill_scores is not None:
            self.skill_scores = skill_scores

    def recalculate(self, course: Course, attended_sessions: int, total_sessions: int) -> bool:
        self.attendance_score = round(min(10.0, attended_sessions / max(total_sessions, 1) * 10), 2)
        strategy = GradingStrategyFactory.create(course.category)
        self.total_score = strategy.calculate_total(self)
        self.grade_rank = strategy.classify_rank(self.total_score, course.passing_score)
        return self.total_score >= course.passing_score and self.final_score > 0


class EmailLog(CreatedAtMixin, Base):
    __tablename__ = "email_logs"
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    enrollment_id: Mapped[int | None] = mapped_column(ForeignKey("enrollments.id"))
    recipient: Mapped[str] = mapped_column(String(120))
    email_type: Mapped[EmailType] = mapped_column(Enum(EmailType))
    status: Mapped[EmailStatus] = mapped_column(Enum(EmailStatus), default=EmailStatus.PENDING)
    error_message: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)


class AIInteractionLog(CreatedAtMixin, Base):
    """Nhật ký bất biến cho các lời gọi AI (kiểm soát chi phí, audit & fallback)."""
    __tablename__ = "ai_interaction_logs"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"))
    feature: Mapped[AIFeature] = mapped_column(Enum(AIFeature))
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(60))
    prompt_summary: Mapped[str] = mapped_column(Text)
    response_text: Mapped[str | None] = mapped_column(Text)
    status: Mapped[AIStatus] = mapped_column(Enum(AIStatus), default=AIStatus.SUCCESS)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    token_usage: Mapped[int | None] = mapped_column(Integer)
    error_message: Mapped[str | None] = mapped_column(Text)


class RateLimitHit(Base):
    """Sự kiện giới hạn tần suất dùng chung giữa các process/worker/container."""
    __tablename__ = "rate_limit_hits"
    __table_args__ = (Index("ix_rl_bucket_time", "bucket_key", "hit_at_ms"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bucket_key: Mapped[str] = mapped_column(String(180))
    hit_at_ms: Mapped[int] = mapped_column(BigInteger)
