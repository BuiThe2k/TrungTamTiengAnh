"""NotificationService chỉ lo: render Jinja2 -> gọi kênh gửi -> ghi email_logs. Kênh gửi & Repo tiêm qua DIP."""
from datetime import date, datetime, timedelta
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from pathlib import Path
from typing import Protocol
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy.orm import Session
from app.core.config import settings
from app.domain.enums import CourseCategory, EmailStatus, EmailType
from app.domain.errors import DomainError, NotFoundError
from app.domain.strategies import AcademicEnglishGrading
from app.models.entities import EmailLog, Enrollment, Tuition
from app.repositories.interfaces import IEmailLogRepository, IEnrollmentRepository, ITuitionRepository, IUnitOfWork
from app.repositories.sql import EmailLogRepository, EnrollmentRepository, SqlAlchemyUnitOfWork, TuitionRepository

log = logging.getLogger("notify")
_env = Environment(loader=FileSystemLoader(Path(__file__).parent.parent / "templates"), autoescape=select_autoescape(["html"]))


class INotificationChannel(Protocol):
    def send(self, to: str, subject: str, html: str) -> None: ...


class SmtpEmailChannel:
    def send(self, to: str, subject: str, html: str) -> None:
        msg = MIMEMultipart("alternative")
        from_header = (
            formataddr((settings.SMTP_FROM_NAME, settings.SMTP_FROM))
            if settings.SMTP_FROM_NAME
            else settings.SMTP_FROM
        )
        msg["Subject"], msg["From"], msg["To"] = subject, from_header, to
        msg.attach(MIMEText(html, "html", "utf-8"))
        use_ssl = settings.SMTP_USE_SSL if settings.SMTP_USE_SSL is not None else settings.SMTP_PORT == 465
        if use_ssl:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                s.sendmail(settings.SMTP_FROM, [to], msg.as_string())
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
                s.starttls()
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                s.sendmail(settings.SMTP_FROM, [to], msg.as_string())


class ConsoleChannel:
    """Dùng khi chưa cấu hình SMTP: chỉ ghi log, không gửi thật."""
    def send(self, to: str, subject: str, html: str) -> None:
        log.info("EMAIL (console) -> %s | %s", to, subject)


def default_channel() -> INotificationChannel:
    return SmtpEmailChannel() if settings.SMTP_HOST else ConsoleChannel()


class NotificationService:
    def __init__(
        self,
        db: Session | None = None,
        channel: INotificationChannel | None = None,
        logs: IEmailLogRepository | None = None,
        enrollments: IEnrollmentRepository | None = None,
        tuitions: ITuitionRepository | None = None,
        uow: IUnitOfWork | None = None,
    ):
        self.uow = uow or SqlAlchemyUnitOfWork(db)
        self.channel = channel or default_channel()
        self.logs = logs or EmailLogRepository(db)
        self.enr = enrollments or EnrollmentRepository(db)
        self.tuitions = tuitions or TuitionRepository(db)

    def queue_grade_report(self, enrollment_id: int) -> EmailLog:
        e = self.enr.get_by_id(enrollment_id)
        if not e:
            raise NotFoundError(f"Không tìm thấy ghi danh #{enrollment_id}.")
        entry = self.logs.create(
            EmailLog(
                student_id=e.student_id,
                enrollment_id=e.id,
                recipient=e.student.user.email,
                email_type=EmailType.GRADE_REPORT,
                status=EmailStatus.PENDING,
            )
        )
        self.uow.commit()
        return entry

    def queue_tuition_reminder(self, tuition_id: int) -> EmailLog:
        t = self.tuitions.get_by_id(tuition_id)
        if not t:
            raise NotFoundError(f"Không tìm thấy hóa đơn #{tuition_id}.")
        if t.remaining_balance <= 0:
            raise DomainError("Hóa đơn đã đóng đủ học phí.")
        e = t.enrollment
        entry = self.logs.create(
            EmailLog(
                student_id=e.student_id,
                enrollment_id=e.id,
                recipient=e.student.user.email,
                email_type=EmailType.TUITION_REMINDER,
                status=EmailStatus.PENDING,
            )
        )
        self.uow.commit()
        return entry

    def render(self, e: Enrollment) -> tuple[str, str]:
        g, c = e.grade, e.klass.course
        band = AcademicEnglishGrading.to_ielts_band(g.total_score) if c.category == CourseCategory.ACADEMIC_ENGLISH else None
        html = _env.get_template("grade_report.html").render(
            student=e.student.user.full_name,
            klass=e.klass.class_code,
            course=c.name,
            grade=g,
            attended=e.attended_sessions,
            total=e.total_sessions,
            band=band,
        )
        return f"Kết quả học tập lớp {e.klass.class_code}", html

    def render_tuition_reminder(self, t: Tuition, today: date | None = None) -> tuple[str, str]:
        e = t.enrollment
        today = today or date.today()
        html = _env.get_template("tuition_reminder.html").render(
            student=e.student.user.full_name,
            klass=e.klass.class_code,
            course=e.klass.course.name,
            net_amount=float(t.net_amount),
            paid_amount=float(t.paid_amount),
            remaining=float(t.remaining_balance),
            due_date=t.due_date.isoformat(),
            is_overdue=t.is_overdue(today),
        )
        return f"Nhắc đóng học phí lớp {e.klass.class_code}", html

    def claim_and_deliver(self, log_id: int) -> tuple[bool, EmailLog | None]:
        """Chiếm quyền gửi atomic (PENDING -> PROCESSING) để không gửi đúp khi chạy nhiều worker."""
        if not self.logs.claim_for_delivery(log_id):
            return False, self.logs.get_by_id(log_id)
        entry = self.logs.get_by_id(log_id)
        if not entry:
            return False, None
        try:
            e = self.enr.get_by_id(entry.enrollment_id) if entry.enrollment_id else None
            if not e:
                raise NotFoundError("Không tìm thấy thông tin ghi danh để gửi email.")
            if entry.email_type == EmailType.TUITION_REMINDER:
                t = self.tuitions.by_enrollment(e.id)
                if not t:
                    raise NotFoundError("Không tìm thấy hóa đơn học phí.")
                subject, html = self.render_tuition_reminder(t)
            else:
                subject, html = self.render(e)
            self.channel.send(entry.recipient, subject, html)
            entry.status, entry.error_message, entry.sent_at = EmailStatus.SENT, None, datetime.now()
        except Exception as ex:
            entry.status, entry.error_message = EmailStatus.FAILED, str(ex)[:500]
        self.uow.commit()
        return True, entry

    def deliver(self, log_id: int) -> EmailLog | None:
        """Chạy nền: claim atomic rồi gửi và cập nhật SENT/FAILED. Không bao giờ ném lỗi ra ngoài."""
        _, entry = self.claim_and_deliver(log_id)
        return entry

    def recover_stale_pending(self, older_than_minutes: int = 10) -> int:
        """Chuyển các email kẹt PENDING/PROCESSING quá lâu (do restart giữa chừng) sang FAILED để retry."""
        cutoff = datetime.now() - timedelta(minutes=older_than_minutes)
        stale = self.logs.stale_pending(cutoff)
        for entry in stale:
            entry.status = EmailStatus.FAILED
            entry.error_message = "Tác vụ gửi nền bị gián đoạn trước khi hoàn tất, vui lòng gửi lại."
        if stale:
            self.uow.commit()
        return len(stale)

    def retry(self, log_id: int) -> EmailLog:
        entry = self.logs.get_by_id(log_id)
        if not entry:
            raise NotFoundError("Không tìm thấy nhật ký email.")
        stale_cutoff = datetime.now() - timedelta(minutes=10)
        if entry.status in (EmailStatus.PENDING, EmailStatus.PROCESSING) and entry.created_at <= stale_cutoff:
            entry.status = EmailStatus.PENDING
            entry.error_message = None
            entry.created_at = datetime.now()
            self.uow.commit()
            return entry
        if entry.status != EmailStatus.FAILED:
            raise DomainError("Chỉ gửi lại được email đang ở trạng thái FAILED (hoặc kẹt quá 10 phút).")
        entry.status = EmailStatus.PENDING
        entry.error_message = None
        entry.created_at = datetime.now()
        self.uow.commit()
        return entry
