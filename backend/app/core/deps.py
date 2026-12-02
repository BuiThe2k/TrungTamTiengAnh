from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import decode_token
from app.domain.enums import Role
from app.models.entities import Student, User
from app.repositories.interfaces import IUnitOfWork
from app.repositories.sql import (
    AIInteractionLogRepository, AttendanceRepository, ClassRepository, CourseRepository,
    EmailLogRepository, EnrollmentRepository, GradeRepository, LearningPathRepository,
    PaymentTransactionRepository, RoomRepository, ScheduleExceptionRepository, ScheduleRepository,
    SqlAlchemyUnitOfWork, StudentRepository, TeacherRepository, TuitionRepository, UserRepository,
)
from app.services.ai import AICopilotService, IAIProvider, default_ai_provider
from app.services.catalog_services import (
    AcademicCatalogService, StudentPortalService, TeacherService, UserAccountService,
)
from app.services.core_services import (
    AttendanceService, EnrollmentService, GradingService, LearningPathService,
    ScheduleConflictService, TuitionService,
)
from app.services.notification import INotificationChannel, NotificationService, default_channel
from app.services.report import ReportService

bearer = HTTPBearer(auto_error=False)


def get_uow(db: Session = Depends(get_db)) -> IUnitOfWork:
    return SqlAlchemyUnitOfWork(db)


def get_current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not cred:
        raise HTTPException(401, "Thiếu token xác thực.")
    try:
        payload = decode_token(cred.credentials)
    except Exception:
        raise HTTPException(401, "Token không hợp lệ hoặc đã hết hạn.")
    user = UserRepository(db).get_by_id(int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(401, "Tài khoản không tồn tại hoặc đã bị khóa.")
    if payload.get("tv", 1) != user.token_version:
        raise HTTPException(401, "Phiên đăng nhập đã bị thu hồi, vui lòng đăng nhập lại.")
    # Đóng transaction chỉ-đọc của auth để handler phía sau mở snapshot mới khi khóa dòng ghi (FOR UPDATE / BEGIN IMMEDIATE)
    db.commit()
    return user


def require_roles(*roles: Role):
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Bạn không có quyền thực hiện thao tác này.")
        return user
    return dep


def get_channel() -> INotificationChannel:
    return default_channel()


def get_ai_provider() -> IAIProvider:
    return default_ai_provider()


def get_user_service(db: Session = Depends(get_db)) -> UserAccountService:
    return UserAccountService(SqlAlchemyUnitOfWork(db), UserRepository(db))


def get_teacher_service(db: Session = Depends(get_db)) -> TeacherService:
    return TeacherService(SqlAlchemyUnitOfWork(db), UserRepository(db), TeacherRepository(db))


def get_catalog_service(db: Session = Depends(get_db)) -> AcademicCatalogService:
    return AcademicCatalogService(
        uow=SqlAlchemyUnitOfWork(db),
        users=UserRepository(db),
        rooms=RoomRepository(db),
        courses=CourseRepository(db),
        students=StudentRepository(db),
        teachers=TeacherRepository(db),
        classes=ClassRepository(db),
        schedules=ScheduleRepository(db),
        enrollments=EnrollmentRepository(db),
        paths=LearningPathRepository(db),
        tuitions=TuitionRepository(db),
        transactions=PaymentTransactionRepository(db),
        email_logs=EmailLogRepository(db),
    )


def get_student_portal_service(db: Session = Depends(get_db)) -> StudentPortalService:
    return StudentPortalService(
        students=StudentRepository(db),
        enrollments=EnrollmentRepository(db),
        schedules=ScheduleRepository(db),
        transactions=PaymentTransactionRepository(db),
        learning_paths=LearningPathRepository(db),
    )


def get_learning_path_service(db: Session = Depends(get_db)) -> LearningPathService:
    return LearningPathService(
        paths=LearningPathRepository(db),
        courses=CourseRepository(db),
        students=StudentRepository(db),
        uow=SqlAlchemyUnitOfWork(db),
    )


def get_enrollment_service(
    db: Session = Depends(get_db),
    paths: LearningPathService = Depends(get_learning_path_service),
) -> EnrollmentService:
    return EnrollmentService(
        classes=ClassRepository(db),
        students=StudentRepository(db),
        enrollments=EnrollmentRepository(db),
        tuitions=TuitionRepository(db),
        grades=GradeRepository(db),
        paths=paths,
        attendances=AttendanceRepository(db),
        uow=SqlAlchemyUnitOfWork(db),
    )


def get_schedule_service(db: Session = Depends(get_db)) -> ScheduleConflictService:
    return ScheduleConflictService(
        schedules=ScheduleRepository(db),
        classes=ClassRepository(db),
        rooms=RoomRepository(db),
        exceptions=ScheduleExceptionRepository(db),
        uow=SqlAlchemyUnitOfWork(db),
    )


def get_tuition_service(db: Session = Depends(get_db)) -> TuitionService:
    return TuitionService(
        tuitions=TuitionRepository(db),
        tx=PaymentTransactionRepository(db),
        uow=SqlAlchemyUnitOfWork(db),
    )


def get_grading_service(
    db: Session = Depends(get_db),
    paths: LearningPathService = Depends(get_learning_path_service),
) -> GradingService:
    return GradingService(
        enrollments=EnrollmentRepository(db),
        paths=paths,
        uow=SqlAlchemyUnitOfWork(db),
    )


def get_attendance_service(
    db: Session = Depends(get_db),
    grading: GradingService = Depends(get_grading_service),
) -> AttendanceService:
    return AttendanceService(
        enrollments=EnrollmentRepository(db),
        attendances=AttendanceRepository(db),
        grading=grading,
        uow=SqlAlchemyUnitOfWork(db),
    )


def get_notification_service(
    db: Session = Depends(get_db), channel: INotificationChannel = Depends(get_channel)
) -> NotificationService:
    return NotificationService(
        channel=channel,
        logs=EmailLogRepository(db),
        enrollments=EnrollmentRepository(db),
        tuitions=TuitionRepository(db),
        uow=SqlAlchemyUnitOfWork(db),
    )


def get_report_service(db: Session = Depends(get_db)) -> ReportService:
    return ReportService(db)


def get_ai_service(
    db: Session = Depends(get_db),
    provider: IAIProvider = Depends(get_ai_provider),
    portal: StudentPortalService = Depends(get_student_portal_service),
    catalog: AcademicCatalogService = Depends(get_catalog_service),
) -> AICopilotService:
    return AICopilotService(
        uow=SqlAlchemyUnitOfWork(db),
        provider=provider,
        ai_logs=AIInteractionLogRepository(db),
        students=StudentRepository(db),
        courses=CourseRepository(db),
        enrollments=EnrollmentRepository(db),
        attendances=AttendanceRepository(db),
        classes=ClassRepository(db),
        portal=portal,
        catalog=catalog,
    )


def current_student(
    user: User = Depends(require_roles(Role.STUDENT)),
    portal: StudentPortalService = Depends(get_student_portal_service),
) -> Student:
    """Chống IDOR: student_id lấy từ JWT chứ không từ URL."""
    s = portal.student_by_user(user.id)
    if not s:
        raise HTTPException(404, "Tài khoản chưa có hồ sơ học viên.")
    return s
