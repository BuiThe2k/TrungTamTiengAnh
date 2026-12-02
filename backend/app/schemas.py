from datetime import date, datetime, time
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field
from app.domain.enums import (
    AttendanceStatus, ClassStatus, CourseCategory, ExceptionType, Role, RoomStatus, StudentStatus,
)


# ---- Requests ----
class LoginIn(BaseModel):
    username: str
    password: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6)


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6)
    phone: str | None = Field(default=None, max_length=20)
    roadmap_track: str = Field(default="IELTS", min_length=1, max_length=30)
    target_goal: str | None = Field(default=None, max_length=100)


class SetupAdminIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6)
    role: Role


class UserPatch(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    is_active: bool | None = None
    new_password: str | None = Field(default=None, min_length=6)


class TeacherIn(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=50)
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    password: str = Field(default="Teacher@123", min_length=6)
    teacher_code: str | None = Field(default=None, max_length=20)
    specialization: str = Field(min_length=1, max_length=50)
    certification: str | None = Field(default=None, max_length=200)
    hourly_rate: Decimal = Field(default=Decimal(0), ge=0)


class TeacherLinkIn(BaseModel):
    user_id: int = Field(gt=0)
    teacher_code: str | None = Field(default=None, max_length=20)
    specialization: str = Field(min_length=1, max_length=50)
    certification: str | None = Field(default=None, max_length=200)
    hourly_rate: Decimal = Field(default=Decimal(0), ge=0)


class StudentIn(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=50)
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    password: str = Field(default="Student@123", min_length=6)
    student_code: str | None = Field(default=None, max_length=20)
    dob: date | None = None
    phone: str | None = Field(default=None, max_length=20)
    parent_phone: str | None = Field(default=None, max_length=20)
    placement_score: float | None = Field(default=None, ge=0, le=10)
    target_goal: str | None = Field(default=None, max_length=100)
    roadmap_track: str | None = Field(default=None, max_length=30)
    status: StudentStatus | None = None


class RoomIn(BaseModel):
    room_code: str = Field(min_length=1, max_length=20)
    capacity: int = Field(gt=0)
    status: RoomStatus = RoomStatus.AVAILABLE


class CourseIn(BaseModel):
    course_code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=120)
    category: CourseCategory
    roadmap_track: str = Field(min_length=1, max_length=30)
    level_order: int = Field(ge=1)
    duration_sessions: int = Field(default=20, gt=0)
    standard_tuition_fee: Decimal = Field(gt=0)
    passing_score: float = Field(default=5, ge=0, le=10)
    target_cefr_or_band: str | None = Field(default=None, max_length=30)
    description: str | None = None


class ClassIn(BaseModel):
    class_code: str = Field(min_length=1, max_length=30)
    course_id: int
    teacher_id: int
    default_room_id: int
    start_date: date
    end_date: date
    max_students: int = Field(gt=0)
    status: ClassStatus = ClassStatus.OPEN


class EnrollIn(BaseModel):
    student_id: int
    discount_amount: Decimal = Field(default=Decimal(0), ge=0)
    due_date: date | None = None


class TransferEnrollIn(BaseModel):
    target_class_id: int


class ScheduleIn(BaseModel):
    class_id: int
    room_id: int
    day_of_week: int = Field(ge=2, le=8)
    start_time: time
    end_time: time


class ScheduleExceptionIn(BaseModel):
    original_date: date
    exception_type: ExceptionType
    new_date: date | None = None
    new_start_time: time | None = None
    new_end_time: time | None = None
    new_room_id: int | None = None
    reason: str | None = Field(default=None, max_length=200)


class PayIn(BaseModel):
    amount: Decimal = Field(gt=0)
    method: str = Field(pattern="^(CASH|TRANSFER|QR)$")
    note: str | None = Field(default=None, max_length=200)


class RefundIn(BaseModel):
    amount: Decimal = Field(gt=0)
    method: str = Field(default="TRANSFER", pattern="^(CASH|TRANSFER|QR)$")
    note: str | None = Field(default=None, max_length=200)


class VoidTxIn(BaseModel):
    note: str | None = Field(default="Hủy phiếu thu lập nhầm", max_length=200)


class AttendanceIn(BaseModel):
    attended_sessions: int = Field(ge=0)


class AttendanceItemIn(BaseModel):
    enrollment_id: int
    status: AttendanceStatus
    note: str | None = Field(default=None, max_length=200)


class AttendanceBulkIn(BaseModel):
    session_date: date
    items: list[AttendanceItemIn]


class GradeIn(BaseModel):
    quiz_score: float = Field(ge=0, le=10)
    midterm_score: float = Field(ge=0, le=10)
    final_score: float = Field(ge=0, le=10)
    teacher_comment: str | None = None
    skill_scores: dict[str, float] | None = None


class SendGradesIn(BaseModel):
    enrollment_id: int | None = None
    class_id: int | None = None


class SendTuitionReminderIn(BaseModel):
    tuition_id: int


# ---- Responses ----
class IdOut(BaseModel):
    id: int


class AuthConfigOut(BaseModel):
    allow_demo_login: bool
    env: str
    needs_setup: bool = False
    allow_public_register: bool = True
    allow_initial_admin_setup: bool = True


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool


class TokenOut(BaseModel):
    access_token: str
    token_type: str
    user: UserOut


class TeacherOut(BaseModel):
    id: int
    user_id: int
    teacher_code: str
    username: str
    full_name: str
    email: str
    specialization: str
    certification: str | None = None
    hourly_rate: float


class StudentOut(BaseModel):
    id: int
    user_id: int
    student_code: str
    username: str
    full_name: str
    email: str
    dob: date | None = None
    phone: str | None = None
    parent_phone: str | None = None
    roadmap_track: str
    placement_score: float | None = None
    target_goal: str | None = None
    status: str


class RoomOut(BaseModel):
    id: int
    room_code: str
    capacity: int
    status: str


class CourseOut(BaseModel):
    id: int
    course_code: str
    name: str
    category: str
    roadmap_track: str
    level_order: int
    duration_sessions: int
    standard_tuition_fee: float
    passing_score: float
    target_cefr_or_band: str | None = None
    description: str | None = None


class RoadmapStepOut(BaseModel):
    course_id: int
    step: int
    course: str
    status: str
    completed_at: datetime | None = None


class RoadmapGenerateOut(BaseModel):
    created_steps: int
    roadmap: list[RoadmapStepOut]


class ClassOut(BaseModel):
    id: int
    class_code: str
    course_id: int
    course: str
    course_category: str
    teacher_id: int
    teacher: str
    default_room_id: int
    room: str
    start_date: date
    end_date: date
    enrolled: int
    max_students: int
    status: str


class EnrollOut(BaseModel):
    enrollment_id: int
    tuition_id: int


class ScheduleOut(BaseModel):
    id: int
    class_id: int
    class_code: str
    course_id: int
    course_name: str
    room_id: int
    room: str
    teacher_id: int
    teacher: str
    day_of_week: int
    fullcalendar_day: int
    start_time: str
    end_time: str
    start_date: date
    end_date: date
    course_category: str


class ScheduleExceptionOut(BaseModel):
    id: int
    schedule_id: int
    class_code: str
    original_date: date
    exception_type: str
    new_date: date | None = None
    new_start_time: str | None = None
    new_end_time: str | None = None
    new_room_id: int | None = None
    new_room: str | None = None
    reason: str | None = None


class ConflictCheckOut(BaseModel):
    ok: bool
    conflicts: list[str]


class TransactionOut(BaseModel):
    id: int | None = None
    receipt_code: str
    amount: float
    method: str
    tx_type: str = "PAYMENT"
    void_of_id: int | None = None
    note: str | None = None
    paid_at: datetime
    collected_by: int | None = None


class AttendanceOut(BaseModel):
    enrollment_id: int
    student_id: int
    student_code: str
    student: str
    session_date: date
    status: str
    note: str | None = None


class GradeOut(BaseModel):
    enrollment_id: int
    student_id: int
    student_code: str
    student: str
    class_id: int
    enrollment_status: str = "ACTIVE"
    course_category: str
    passing_score: float
    attended: int
    total_sessions: int
    attendance_score: float
    quiz_score: float
    midterm_score: float
    final_score: float
    total_score: float
    grade_rank: str | None = None
    teacher_comment: str | None = None
    skill_scores: dict[str, float] | None = None


class RoadmapAdviceIn(BaseModel):
    focus_note: str | None = Field(default=None, max_length=300)


class RoadmapAdviceOut(BaseModel):
    student_id: int
    roadmap_track: str
    advice: str
    provider: str
    model: str
    status: str
    latency_ms: int


class SuggestCommentIn(BaseModel):
    tone: str = Field(default="constructive", max_length=30)


class SuggestCommentOut(BaseModel):
    enrollment_id: int
    suggested_comment: str
    provider: str
    model: str
    status: str


class StudentRiskItemOut(BaseModel):
    enrollment_id: int
    student_code: str
    student: str
    absences: int
    total_score: float
    is_overdue: bool
    risk_level: str
    reasons: list[str]


class ClassRiskSummaryOut(BaseModel):
    class_id: int
    class_code: str
    summary: str
    students: list[StudentRiskItemOut]
    provider: str
    status: str


class AIInteractionLogOut(BaseModel):
    id: int
    user_id: int
    student_id: int | None = None
    feature: str
    provider: str
    model: str
    prompt_summary: str
    response_text: str | None = None
    status: str
    latency_ms: int
    token_usage: int | None = None
    error_message: str | None = None
    created_at: datetime


class QueuedEmailOut(BaseModel):
    queued: int
    log_ids: list[int]


class EmailLogOut(BaseModel):
    id: int
    student_id: int
    recipient: str
    type: str
    status: str
    error: str | None = None
    created_at: datetime
    sent_at: datetime | None = None


class RetryEmailOut(BaseModel):
    log_id: int
    status: str


class MonthlyRevenueOut(BaseModel):
    month: int
    revenue: float
