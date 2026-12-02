from datetime import date
from fastapi import APIRouter, BackgroundTasks, Depends, Response
from app.core.database import SessionLocal
from app.core.deps import (
    get_attendance_service, get_catalog_service, get_channel, get_grading_service,
    get_notification_service, get_report_service, get_tuition_service, require_roles,
)
from app.domain.enums import EmailStatus, EnrollStatus, PaymentStatus, Role
from app.domain.errors import DomainError
from app.models.entities import User
from app.repositories.sql import paginate_items
from app.routers.academic import grade_out, tuition_out
from app.schemas import (
    AttendanceBulkIn, AttendanceIn, AttendanceOut, EmailLogOut, GradeIn, GradeOut,
    MonthlyRevenueOut, PayIn, QueuedEmailOut, RefundIn, RetryEmailOut, SendGradesIn,
    SendTuitionReminderIn, TransactionOut, VoidTxIn,
)
from app.services.catalog_services import AcademicCatalogService
from app.services.core_services import AttendanceService, GradingService, TuitionService
from app.services.notification import INotificationChannel, NotificationService
from app.services.report import ReportService

STAFF = (Role.ADMIN, Role.STAFF)
tuitions = APIRouter(prefix="/tuitions", tags=["Tuitions"], dependencies=[Depends(require_roles(*STAFF))])
grades = APIRouter(tags=["Grades"])
notif = APIRouter(prefix="/notifications", tags=["Notifications"])
reports = APIRouter(prefix="/reports", tags=["Reports"], dependencies=[Depends(require_roles(*STAFF))])


@tuitions.get("")
def list_tuitions(
    response: Response,
    q: str | None = None,
    payment_status: PaymentStatus | None = None,
    overdue_only: bool = False,
    page: int | None = None,
    page_size: int = 20,
    catalog: AcademicCatalogService = Depends(get_catalog_service),
):
    rows = catalog.list_tuitions(payment_status=payment_status, overdue_only=overdue_only, q=q)
    paged, total = paginate_items(rows, page, page_size)
    response.headers["X-Total-Count"] = str(total)
    return [tuition_out(t) for t in paged]


@tuitions.get("/{tid}/transactions", response_model=list[TransactionOut])
def list_tx(tid: int, catalog: AcademicCatalogService = Depends(get_catalog_service)):
    return [
        {
            "id": p.id,
            "receipt_code": p.receipt_code,
            "amount": float(p.amount),
            "method": p.method,
            "tx_type": p.tx_type.value,
            "void_of_id": p.void_of_id,
            "note": p.note,
            "paid_at": p.paid_at,
            "collected_by": p.collected_by,
        }
        for p in catalog.list_tuition_transactions(tid)
    ]


@tuitions.post("/{tid}/transactions", status_code=201)
def pay(
    tid: int,
    b: PayIn,
    user: User = Depends(require_roles(*STAFF)),
    svc: TuitionService = Depends(get_tuition_service),
):
    tx = svc.pay(tid, b.amount, b.method, user.id, note=b.note)
    return {"receipt_code": tx.receipt_code, "tuition": tuition_out(svc.tuitions.get_by_id(tid))}


@tuitions.post("/{tid}/refund", status_code=201)
def refund(
    tid: int,
    b: RefundIn,
    user: User = Depends(require_roles(*STAFF)),
    svc: TuitionService = Depends(get_tuition_service),
):
    tx = svc.refund(tid, b.amount, b.method, user.id, note=b.note)
    return {"receipt_code": tx.receipt_code, "tuition": tuition_out(svc.tuitions.get_by_id(tid))}


@tuitions.post("/transactions/{tx_id}/void", status_code=201)
def void_tx(
    tx_id: int,
    b: VoidTxIn,
    user: User = Depends(require_roles(*STAFF)),
    svc: TuitionService = Depends(get_tuition_service),
):
    tx = svc.void_transaction(tx_id, user.id, note=b.note)
    return {"receipt_code": tx.receipt_code, "tuition": tuition_out(svc.tuitions.get_by_id(tx.tuition_id))}


@grades.patch("/enrollments/{eid}/attendance", response_model=GradeOut)
def attendance(
    eid: int,
    b: AttendanceIn,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    catalog: AcademicCatalogService = Depends(get_catalog_service),
    svc: GradingService = Depends(get_grading_service),
):
    catalog.get_enrollment_checked(eid, user)
    svc.set_attendance(eid, b.attended_sessions)
    return grade_out(svc.enr.get_by_id(eid))


@grades.get("/classes/{cid}/attendance", response_model=list[AttendanceOut])
def list_class_attendance(
    cid: int,
    session_date: date | None = None,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    catalog: AcademicCatalogService = Depends(get_catalog_service),
    att_svc: AttendanceService = Depends(get_attendance_service),
):
    cls, _ = catalog.get_class(cid, user)
    return att_svc.list_session(cls.id, session_date or date.today())


@grades.post("/classes/{cid}/attendance/bulk", response_model=list[AttendanceOut])
def mark_class_attendance(
    cid: int,
    b: AttendanceBulkIn,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    catalog: AcademicCatalogService = Depends(get_catalog_service),
    att_svc: AttendanceService = Depends(get_attendance_service),
):
    cls, _ = catalog.get_class(cid, user)
    return att_svc.mark_bulk(cls.id, b.session_date, b.items, user.id)


@grades.put("/grades/{eid}", response_model=GradeOut)
def put_grade(
    eid: int,
    b: GradeIn,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    catalog: AcademicCatalogService = Depends(get_catalog_service),
    svc: GradingService = Depends(get_grading_service),
):
    catalog.get_enrollment_checked(eid, user)
    svc.save_scores(eid, b.quiz_score, b.midterm_score, b.final_score, b.teacher_comment, skill_scores=b.skill_scores)
    return grade_out(svc.enr.get_by_id(eid))


@grades.get("/classes/{cid}/gradebook", response_model=list[GradeOut])
def gradebook(
    cid: int,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    catalog: AcademicCatalogService = Depends(get_catalog_service),
):
    return [grade_out(e) for e in catalog.get_gradebook(cid, user)]


def _deliver_task(log_id: int, channel: INotificationChannel):
    """BackgroundTask: dùng session riêng vì session của request đã đóng."""
    with SessionLocal() as db:
        NotificationService(db, channel).deliver(log_id)


@notif.post("/send-grades", status_code=202, response_model=QueuedEmailOut)
def send_grades(
    b: SendGradesIn,
    bg: BackgroundTasks,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    channel: INotificationChannel = Depends(get_channel),
    catalog: AcademicCatalogService = Depends(get_catalog_service),
    svc: NotificationService = Depends(get_notification_service),
):
    if bool(b.enrollment_id) == bool(b.class_id):
        raise DomainError("Truyền đúng một trong enrollment_id hoặc class_id.")
    if b.class_id:
        cls, _ = catalog.get_class(b.class_id, user)
        ids = [e.id for e in svc.enr.of_class(cls.id) if e.status != EnrollStatus.DROPPED]
    else:
        e = catalog.get_enrollment_checked(b.enrollment_id, user)
        ids = [e.id]
    queued = [svc.queue_grade_report(eid).id for eid in ids]
    for lid in queued:
        bg.add_task(_deliver_task, lid, channel)
    return {"queued": len(queued), "log_ids": queued}


@notif.post("/send-tuition-reminder", status_code=202, dependencies=[Depends(require_roles(*STAFF))], response_model=QueuedEmailOut)
def send_tuition_reminder(
    b: SendTuitionReminderIn,
    bg: BackgroundTasks,
    channel: INotificationChannel = Depends(get_channel),
    svc: NotificationService = Depends(get_notification_service),
):
    entry = svc.queue_tuition_reminder(b.tuition_id)
    bg.add_task(_deliver_task, entry.id, channel)
    return {"queued": 1, "log_ids": [entry.id]}


@notif.get("/logs", dependencies=[Depends(require_roles(*STAFF))], response_model=list[EmailLogOut])
def logs(
    response: Response,
    q: str | None = None,
    status: EmailStatus | None = None,
    page: int | None = None,
    page_size: int = 20,
    catalog: AcademicCatalogService = Depends(get_catalog_service),
):
    rows = catalog.list_email_logs(status=status, q=q)
    paged, total = paginate_items(rows, page, page_size)
    response.headers["X-Total-Count"] = str(total)
    return [
        {
            "id": l.id,
            "student_id": l.student_id,
            "recipient": l.recipient,
            "type": l.email_type.value,
            "status": l.status.value,
            "error": l.error_message,
            "created_at": l.created_at,
            "sent_at": l.sent_at,
        }
        for l in paged
    ]


@notif.post("/logs/recover-stale", dependencies=[Depends(require_roles(*STAFF))])
def recover_stale(older_than_minutes: int = 10, svc: NotificationService = Depends(get_notification_service)):
    return {"recovered": svc.recover_stale_pending(older_than_minutes)}


@notif.post("/logs/{lid}/retry", status_code=202, dependencies=[Depends(require_roles(*STAFF))], response_model=RetryEmailOut)
def retry(
    lid: int,
    bg: BackgroundTasks,
    channel: INotificationChannel = Depends(get_channel),
    svc: NotificationService = Depends(get_notification_service),
):
    svc.retry(lid)
    bg.add_task(_deliver_task, lid, channel)
    return {"log_id": lid, "status": "PENDING"}


@reports.get("/dashboard-summary")
def dashboard(svc: ReportService = Depends(get_report_service)):
    return svc.dashboard(date.today())


@reports.get("/revenue-monthly", response_model=list[MonthlyRevenueOut])
def revenue(year: int = date.today().year, svc: ReportService = Depends(get_report_service)):
    return svc.revenue_monthly(year)
