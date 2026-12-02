"""Các Service nghiệp vụ lõi: tuân thủ SRP, Rich Domain Model, IUnitOfWork & Repository DIP."""
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from threading import Lock
import uuid
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.domain.enums import (
    AttendanceStatus, ClassStatus, EnrollStatus, ExceptionType, PathStatus, PaymentStatus, TxType,
)
from app.domain.errors import ConflictError, DomainError, NotFoundError
from app.models.entities import (
    Attendance, ClassSchedule, Course, Enrollment, Grade, LearningPath, PaymentTransaction, ScheduleException, Tuition,
)
from app.repositories.interfaces import (
    IAttendanceRepository, IClassRepository, ICourseRepository, IEnrollmentRepository,
    IGradeRepository, ILearningPathRepository, IPaymentTransactionRepository, IRoomRepository,
    IScheduleExceptionRepository, IScheduleRepository, IStudentRepository, ITuitionRepository,
    IUnitOfWork,
)
from app.repositories.sql import (
    AttendanceRepository, ClassRepository, CourseRepository, EnrollmentRepository,
    GradeRepository, LearningPathRepository, PaymentTransactionRepository, RoomRepository,
    ScheduleExceptionRepository, ScheduleRepository, SqlAlchemyUnitOfWork, StudentRepository,
    TuitionRepository,
)


_enroll_tx_lock = Lock()
_schedule_tx_lock = Lock()


@contextmanager
def _serialized_write_tx(uow: IUnitOfWork | None, proc_lock: Lock):
    """Khóa ghi tuần tự; mở BEGIN IMMEDIATE trên SQLite nếu chưa ở trong transaction (vd: caller ngoài seed)."""
    db = getattr(uow, "db", None) if uow is not None else None
    with proc_lock:
        if db is not None and db.bind is not None and not db.in_transaction():
            if db.bind.dialect.name == "sqlite" and db.bind.pool.__class__.__name__ != "StaticPool":
                db.execute(text("BEGIN IMMEDIATE"))
        yield


def _get(repo, id: int, what: str):
    obj = repo.get_by_id(id)
    if not obj:
        raise NotFoundError(f"Không tìm thấy {what} #{id}.")
    return obj


def _receipt_code(prefix: str, paid_at: datetime) -> str:
    return f"{prefix}{paid_at:%y%m%d%H%M%S}{uuid.uuid4().hex[:6].upper()}"


class LearningPathService:
    def __init__(
        self,
        db: Session | None = None,
        paths: ILearningPathRepository | None = None,
        courses: ICourseRepository | None = None,
        students: IStudentRepository | None = None,
        uow: IUnitOfWork | None = None,
    ):
        self.uow = uow or (SqlAlchemyUnitOfWork(db) if db is not None else None)
        self.paths = paths or LearningPathRepository(db)
        self.courses = courses or CourseRepository(db)
        self.students = students or StudentRepository(db)

    def generate(self, student_id: int) -> int:
        """Idempotent: gọi lần 2 không nhân đôi dữ liệu."""
        s = _get(self.students, student_id, "học viên")
        created = 0
        for c in self.courses.by_track(s.roadmap_track):
            if not self.paths.find(s.id, c.id):
                self.paths.create(LearningPath(student_id=s.id, course_id=c.id))
                created += 1
        return created

    def generate_and_commit(self, student_id: int) -> tuple[int, list[dict]]:
        n = self.generate(student_id)
        if self.uow:
            self.uow.commit()
        return n, self.roadmap(student_id)

    def set_status(self, student_id: int, course_id: int, status: PathStatus):
        p = self.paths.find(student_id, course_id) or self.paths.create(
            LearningPath(student_id=student_id, course_id=course_id)
        )
        p.transition(status)
        return p

    def ensure_sequence(self, student_id: int, course: Course) -> None:
        student = _get(self.students, student_id, "học viên")
        if student.roadmap_track != course.roadmap_track:
            return

        self.generate(student_id)
        paths = {path.course_id: path for path in self.paths.of_student(student_id)}
        courses = self.courses.by_track(student.roadmap_track)

        higher_completed = [
            item
            for item in courses
            if item.level_order > course.level_order
            and paths.get(item.id)
            and paths[item.id].status == PathStatus.COMPLETED
        ]
        if higher_completed:
            raise DomainError(
                f"Không thể ghi danh mức {course.level_order}: học viên đã hoàn thành mức cao hơn."
            )

        incomplete_prerequisites = [
            item
            for item in courses
            if item.level_order < course.level_order
            and (
                item.id not in paths
                or paths[item.id].status != PathStatus.COMPLETED
            )
        ]
        if incomplete_prerequisites:
            levels = ", ".join(str(item.level_order) for item in incomplete_prerequisites)
            raise DomainError(
                f"Không thể ghi danh mức {course.level_order}: cần hoàn thành mức trước ({levels})."
            )

    def roadmap(self, student_id: int) -> list[dict]:
        _get(self.students, student_id, "học viên")
        rows = sorted(self.paths.of_student(student_id), key=lambda p: p.course.level_order)
        return [
            {
                "course_id": p.course_id,
                "step": p.course.level_order,
                "course": p.course.name,
                "status": p.status.value,
                "completed_at": p.completed_at,
            }
            for p in rows
        ]


class EnrollmentService:
    def __init__(
        self,
        db: Session | None = None,
        classes: IClassRepository | None = None,
        students: IStudentRepository | None = None,
        enrollments: IEnrollmentRepository | None = None,
        tuitions: ITuitionRepository | None = None,
        grades: IGradeRepository | None = None,
        paths: LearningPathService | None = None,
        attendances: IAttendanceRepository | None = None,
        uow: IUnitOfWork | None = None,
    ):
        self.uow = uow or SqlAlchemyUnitOfWork(db)
        self.classes = classes or ClassRepository(db)
        self.students = students or StudentRepository(db)
        self.enr = enrollments or EnrollmentRepository(db)
        self.tuitions = tuitions or TuitionRepository(db)
        self.grades = grades or GradeRepository(db)
        self.paths = paths or LearningPathService(db, uow=self.uow)
        self.att = attendances or (AttendanceRepository(db) if db is not None else None)

    def _lock_class(self, class_id: int):
        cls = self.classes.get_for_update(class_id)
        if not cls:
            raise NotFoundError(f"Không tìm thấy lớp #{class_id}.")
        return cls

    def _create_or_reactivate_enrollment(
        self, student_id: int, cls, fee: Decimal, discount: Decimal, due_date: date
    ) -> Enrollment:
        existing = self.enr.find(student_id, cls.id)
        if existing and existing.status != EnrollStatus.DROPPED:
            raise DomainError("Học viên đã ghi danh lớp này.")
        if existing and existing.status == EnrollStatus.DROPPED:
            if self.att:
                self.att.delete_for_enrollment(existing.id)
            existing.reactivate(cls.course.duration_sessions, fee, discount, due_date)
            return existing
        e = self.enr.create(
            Enrollment(student_id=student_id, class_id=cls.id, total_sessions=cls.course.duration_sessions)
        )
        self.tuitions.create(
            Tuition(
                enrollment_id=e.id,
                total_amount=fee,
                discount_amount=discount,
                paid_amount=Decimal(0),
                due_date=due_date,
                payment_status=PaymentStatus.PAID if discount >= fee else PaymentStatus.UNPAID,
            )
        )
        self.grades.create(Grade(enrollment_id=e.id))
        return e

    def enroll(self, class_id: int, student_id: int, discount: Decimal = Decimal(0), due_date: date | None = None):
        """ACID + row lock: ghi danh + hóa đơn + bảng điểm + lộ trình IN_PROGRESS trong 1 transaction."""
        with _serialized_write_tx(self.uow, _enroll_tx_lock):
            try:
                cls = self._lock_class(class_id)
                st = _get(self.students, student_id, "học viên")
                cls.ensure_can_enroll(self.classes.active_count(class_id), "Lớp")
                self.paths.ensure_sequence(st.id, cls.course)
                fee = Decimal(cls.course.standard_tuition_fee)
                if discount < 0 or discount > fee:
                    raise DomainError("Mức ưu đãi không hợp lệ.")
                e = self._create_or_reactivate_enrollment(st.id, cls, fee, discount, due_date or date.today())
                self.paths.set_status(st.id, cls.course_id, PathStatus.IN_PROGRESS)
                self.uow.commit()
                return e
            except Exception:
                self.uow.rollback()
                raise

    def drop(self, enrollment_id: int) -> Enrollment:
        try:
            e = _get(self.enr, enrollment_id, "ghi danh")
            e.mark_dropped()
            lp = self.paths.paths.find(e.student_id, e.klass.course_id)
            if lp and lp.status == PathStatus.IN_PROGRESS:
                lp.transition(PathStatus.PLANNED)
            self.uow.commit()
            return e
        except Exception:
            self.uow.rollback()
            raise

    def transfer(self, enrollment_id: int, target_class_id: int) -> Enrollment:
        """Chuyển lớp ACID: hủy ghi danh cũ, ghi danh lớp mới và chuyển phần học phí đã đóng thành đối trừ."""
        with _serialized_write_tx(self.uow, _enroll_tx_lock):
            try:
                src = _get(self.enr, enrollment_id, "ghi danh")
                if src.status == EnrollStatus.DROPPED:
                    raise DomainError("Không thể chuyển lớp cho ghi danh đã hủy.")
                if src.class_id == target_class_id:
                    raise DomainError("Lớp đích phải khác lớp hiện tại.")
                for cid in sorted({src.class_id, target_class_id}):
                    self._lock_class(cid)
                target_cls = _get(self.classes, target_class_id, "lớp")
                target_cls.ensure_can_enroll(self.classes.active_count(target_class_id), "Lớp đích")
                self.paths.ensure_sequence(src.student_id, target_cls.course)

                paid_credit = Decimal(src.tuition.paid_amount or 0) if src.tuition else Decimal(0)
                due = src.tuition.due_date if src.tuition else date.today()
                src.mark_dropped()
                source_path = self.paths.paths.find(src.student_id, src.klass.course_id)
                if source_path and source_path.status == PathStatus.IN_PROGRESS:
                    source_path.transition(PathStatus.PLANNED)

                target_fee = Decimal(target_cls.course.standard_tuition_fee)
                applied_credit = min(target_fee, paid_credit)
                dest = self._create_or_reactivate_enrollment(src.student_id, target_cls, target_fee, applied_credit, due)
                self.paths.set_status(src.student_id, target_cls.course_id, PathStatus.IN_PROGRESS)
                self.uow.commit()
                return dest
            except Exception:
                self.uow.rollback()
                raise


class ScheduleConflictService:
    """3 ràng buộc cứng: (1) phòng khả dụng & đủ sức chứa (400), (2) trùng phòng (409), (3) trùng giảng viên (409)."""

    def __init__(
        self,
        schedules: IScheduleRepository,
        classes: IClassRepository,
        rooms: IRoomRepository,
        exceptions: IScheduleExceptionRepository | None = None,
        uow: IUnitOfWork | None = None,
    ):
        self.schedules = schedules
        self.classes = classes
        self.rooms = rooms
        self.exceptions = exceptions
        self.uow = uow

    def _uow(self, db: Session | None) -> IUnitOfWork:
        if self.uow is not None:
            return self.uow
        if db is None:
            raise RuntimeError("Thiếu IUnitOfWork hoặc db Session.")
        return SqlAlchemyUnitOfWork(db)

    def _ex_repo(self, db: Session | None) -> IScheduleExceptionRepository:
        if self.exceptions is not None:
            return self.exceptions
        if db is None:
            raise RuntimeError("Thiếu IScheduleExceptionRepository hoặc db Session.")
        return ScheduleExceptionRepository(db)

    @staticmethod
    def _append_slot_conflicts(
        conflict_errs: list[str],
        cls,
        room,
        room_id: int,
        other_cls,
        other_room_id: int,
        start_t,
        end_t,
        scope: str = "",
    ) -> None:
        span = f"{scope}({start_t:%H:%M}-{end_t:%H:%M})"
        if other_cls.id == cls.id:
            conflict_errs.append(f"Lớp {cls.class_code} đã có lịch học trùng giờ {span}.")
            return
        if other_room_id == room_id:
            conflict_errs.append(f"Trùng phòng {room.room_code} với lớp {other_cls.class_code} {span}.")
        if other_cls.teacher_id == cls.teacher_id:
            conflict_errs.append(f"Giảng viên bị trùng lịch với lớp {other_cls.class_code} {span}.")

    @staticmethod
    def _raise_validation(basic_errs: list[str], cap_errs: list[str], conf_errs: list[str]) -> None:
        if basic_errs:
            raise DomainError("; ".join(basic_errs + cap_errs))
        if conf_errs:
            raise ConflictError(conf_errs + cap_errs)
        if cap_errs:
            raise DomainError("; ".join(cap_errs))

    def _inspect(
        self, class_id: int, day: int, start, end, room_id: int, exclude_id: int | None = None
    ) -> tuple[list[str], list[str], list[str]]:
        cls, room = _get(self.classes, class_id, "lớp"), _get(self.rooms, room_id, "phòng")
        basic_errs: list[str] = []
        cap_errs: list[str] = []
        conflict_errs: list[str] = []
        if end <= start:
            basic_errs.append("Giờ kết thúc phải sau giờ bắt đầu.")
        if not 2 <= day <= 8:
            basic_errs.append("Thứ phải nằm trong khoảng 2..8.")
        r_basic, r_cap = room.availability_issues(cls.max_students)
        basic_errs.extend(r_basic)
        cap_errs.extend(r_cap)
        probe = ClassSchedule(class_id=class_id, room_id=room_id, day_of_week=day, start_time=start, end_time=end)
        for s in self.schedules.same_day(day):
            if s.id == exclude_id or not probe.overlaps_with(s):
                continue
            o = s.klass
            if o.status == ClassStatus.FINISHED or not cls.overlaps_period(o):
                continue
            self._append_slot_conflicts(conflict_errs, cls, room, room_id, o, s.room_id, s.start_time, s.end_time)
        return list(dict.fromkeys(basic_errs)), list(dict.fromkeys(cap_errs)), list(dict.fromkeys(conflict_errs))

    def find_conflicts(self, class_id, day, start, end, room_id, exclude_id=None) -> list[str]:
        basic_errs, cap_errs, conf_errs = self._inspect(class_id, day, start, end, room_id, exclude_id)
        return basic_errs + cap_errs + conf_errs

    def _validate_or_raise(self, class_id, day, start, end, room_id, exclude_id=None):
        self._raise_validation(*self._inspect(class_id, day, start, end, room_id, exclude_id))

    def create(self, db: Session | None, class_id, day, start, end, room_id):
        uow = self._uow(db)
        with _serialized_write_tx(uow, _schedule_tx_lock):
            try:
                self.classes.get_for_update(class_id)
                self._validate_or_raise(class_id, day, start, end, room_id)
                s = self.schedules.create(ClassSchedule(class_id=class_id, room_id=room_id, day_of_week=day, start_time=start, end_time=end))
                uow.commit()
                return s
            except Exception:
                uow.rollback()
                raise

    def update(self, db: Session | None, schedule_id: int, class_id: int, day: int, start, end, room_id: int):
        uow = self._uow(db)
        with _serialized_write_tx(uow, _schedule_tx_lock):
            try:
                s = _get(self.schedules, schedule_id, "lịch học")
                self.classes.get_for_update(class_id)
                self._validate_or_raise(class_id, day, start, end, room_id, exclude_id=schedule_id)
                s.class_id, s.room_id, s.day_of_week, s.start_time, s.end_time = class_id, room_id, day, start, end
                self.schedules.update(s)
                uow.commit()
                return s
            except Exception:
                uow.rollback()
                raise

    def delete_schedule(self, schedule_id: int) -> None:
        s = _get(self.schedules, schedule_id, "lịch học")
        ex_repo = self._ex_repo(None)
        for ex in ex_repo.for_schedule(schedule_id):
            ex_repo.delete(ex)
        self.schedules.delete(s)
        self._uow(None).commit()

    def list_exceptions(self, schedule_id: int) -> list[ScheduleException]:
        _get(self.schedules, schedule_id, "lịch học")
        return self._ex_repo(None).for_schedule(schedule_id)

    def _inspect_rescheduled_date(
        self, ex_repo: IScheduleExceptionRepository, sched: ClassSchedule, original_date: date,
        new_date: date, new_start, new_end, room_id: int,
    ) -> tuple[list[str], list[str], list[str]]:
        cls = sched.klass
        room = _get(self.rooms, room_id, "phòng")
        basic_errs, cap_errs = room.availability_issues(cls.max_students)
        conflict_errs: list[str] = []
        if new_end <= new_start:
            basic_errs.append("Giờ kết thúc mới phải sau giờ bắt đầu.")

        target_dow = new_date.isoweekday() + 1
        moved_on_target = {ex.schedule_id for ex in ex_repo.for_original_date(new_date)}
        probe = ClassSchedule(class_id=cls.id, room_id=room_id, day_of_week=target_dow, start_time=new_start, end_time=new_end)
        date_tag = f"ngày {new_date.isoformat()} "
        for s in self.schedules.same_day(target_dow):
            o = s.klass
            if o.status == ClassStatus.FINISHED or not (o.start_date <= new_date <= o.end_date):
                continue
            if s.id in moved_on_target or (original_date == new_date and s.id == sched.id):
                continue
            if probe.overlaps_with(s):
                self._append_slot_conflicts(
                    conflict_errs, cls, room, room_id, o, s.room_id, s.start_time, s.end_time, scope=date_tag
                )

        for other_ex in ex_repo.for_new_date(new_date):
            if not (other_ex.new_start_time and other_ex.new_end_time):
                continue
            if not (new_start < other_ex.new_end_time and other_ex.new_start_time < new_end):
                continue
            other_sched = other_ex.schedule
            other_room_id = other_ex.new_room_id or other_sched.room_id
            self._append_slot_conflicts(
                conflict_errs, cls, room, room_id, other_sched.klass, other_room_id,
                other_ex.new_start_time, other_ex.new_end_time, scope=f"lịch bù {date_tag}",
            )
        return list(dict.fromkeys(basic_errs)), list(dict.fromkeys(cap_errs)), list(dict.fromkeys(conflict_errs))

    def add_exception(
        self,
        db: Session | None,
        schedule_id: int,
        original_date: date,
        exception_type: ExceptionType,
        new_date: date | None = None,
        new_start=None,
        new_end=None,
        new_room_id: int | None = None,
        reason: str | None = None,
    ) -> ScheduleException:
        uow = self._uow(db)
        ex_repo = self._ex_repo(db)
        with _serialized_write_tx(uow, _schedule_tx_lock):
            try:
                sched = _get(self.schedules, schedule_id, "lịch học")
                self.classes.get_for_update(sched.class_id)
                if ex_repo.find_by_schedule_and_date(schedule_id, original_date):
                    raise DomainError(f"Đã có ngoại lệ cho ngày {original_date.isoformat()}.")
                if exception_type == ExceptionType.RESCHEDULED:
                    if not (new_date and new_start and new_end):
                        raise DomainError("Dời lịch bù cần ngày mới, giờ bắt đầu và giờ kết thúc.")
                    rid = new_room_id or sched.room_id
                    basic_errs, cap_errs, conf_errs = self._inspect_rescheduled_date(
                        ex_repo, sched, original_date, new_date, new_start, new_end, rid
                    )
                    self._raise_validation(basic_errs, cap_errs, conf_errs)
                    new_room_id = rid
                ex = ex_repo.create(
                    ScheduleException(
                        schedule_id=schedule_id,
                        original_date=original_date,
                        exception_type=exception_type,
                        new_date=new_date,
                        new_start_time=new_start,
                        new_end_time=new_end,
                        new_room_id=new_room_id,
                        reason=reason,
                    )
                )
                uow.commit()
                return ex
            except Exception:
                uow.rollback()
                raise

    def delete_exception(self, ex_id: int) -> None:
        ex_repo = self._ex_repo(None)
        ex = _get(ex_repo, ex_id, "ngoại lệ lịch học")
        ex_repo.delete(ex)
        self._uow(None).commit()


class TuitionService:
    def __init__(
        self,
        db: Session | None = None,
        tuitions: ITuitionRepository | None = None,
        tx: IPaymentTransactionRepository | None = None,
        uow: IUnitOfWork | None = None,
    ):
        self.uow = uow or SqlAlchemyUnitOfWork(db)
        self.tuitions = tuitions or TuitionRepository(db)
        self.tx = tx or PaymentTransactionRepository(db)

    def _lock_tuition(self, tuition_id: int) -> Tuition:
        t = self.tuitions.get_for_update(tuition_id)
        if not t:
            raise NotFoundError(f"Không tìm thấy hóa đơn #{tuition_id}.")
        return t

    def pay(self, tuition_id: int, amount, method: str, user_id: int, now: datetime | None = None, note: str | None = None):
        """ACID + row lock: chèn phiếu thu bất biến + cập nhật công nợ; lỗi thì rollback cả hai."""
        try:
            t = self._lock_tuition(tuition_id)
            t.apply_payment(amount)
            paid_at = now or datetime.now()
            tx = self.tx.create(
                PaymentTransaction(
                    tuition_id=t.id,
                    collected_by=user_id,
                    amount=Decimal(str(amount)),
                    method=method,
                    tx_type=TxType.PAYMENT,
                    note=note,
                    receipt_code=_receipt_code("PT", paid_at),
                    paid_at=paid_at,
                )
            )
            self.uow.commit()
            return tx
        except Exception:
            self.uow.rollback()
            raise

    def refund(self, tuition_id: int, amount, method: str, user_id: int, note: str | None = None):
        """Hoàn học phí (sổ cái bất biến): chèn bút toán REFUND dương và trừ paid_amount."""
        try:
            t = self._lock_tuition(tuition_id)
            t.reverse_payment(amount)
            paid_at = datetime.now()
            tx = self.tx.create(
                PaymentTransaction(
                    tuition_id=t.id,
                    collected_by=user_id,
                    amount=Decimal(str(amount)),
                    method=method,
                    tx_type=TxType.REFUND,
                    note=note or "Hoàn học phí",
                    receipt_code=_receipt_code("HT", paid_at),
                    paid_at=paid_at,
                )
            )
            self.uow.commit()
            return tx
        except Exception:
            self.uow.rollback()
            raise

    def void_transaction(self, tx_id: int, user_id: int, note: str | None = None):
        """Hủy phiếu thu lập nhầm mà không xóa cứng sổ cái."""
        try:
            orig = self.tx.get_for_update(tx_id)
            if not orig:
                raise NotFoundError(f"Không tìm thấy phiếu thu #{tx_id}.")
            orig.ensure_voidable()
            if self.tx.find_void_of(orig.id):
                raise DomainError(f"Phiếu thu {orig.receipt_code} đã được hủy trước đó.")
            t = self._lock_tuition(orig.tuition_id)
            t.reverse_payment(orig.amount)
            paid_at = datetime.now()
            void_tx = self.tx.create(
                PaymentTransaction(
                    tuition_id=t.id,
                    collected_by=user_id,
                    amount=Decimal(orig.amount),
                    method=orig.method,
                    tx_type=TxType.VOID,
                    void_of_id=orig.id,
                    note=note or f"Hủy phiếu {orig.receipt_code}",
                    receipt_code=_receipt_code("HUY", paid_at),
                    paid_at=paid_at,
                )
            )
            self.uow.commit()
            return void_tx
        except Exception:
            self.uow.rollback()
            raise


class GradingService:
    def __init__(
        self,
        db: Session | None = None,
        enrollments: IEnrollmentRepository | None = None,
        paths: LearningPathService | None = None,
        uow: IUnitOfWork | None = None,
    ):
        self.uow = uow or SqlAlchemyUnitOfWork(db)
        self.enr = enrollments or EnrollmentRepository(db)
        self.paths = paths or LearningPathService(db, uow=self.uow)

    def recalculate_enrollment(self, e: Enrollment) -> Grade:
        g = e.grade
        passed = g.recalculate(e.klass.course, e.attended_sessions, e.total_sessions)
        if passed:
            self.paths.set_status(e.student_id, e.klass.course.id, PathStatus.COMPLETED)
            e.status = EnrollStatus.COMPLETED
        elif e.status == EnrollStatus.COMPLETED:
            self.paths.set_status(e.student_id, e.klass.course.id, PathStatus.IN_PROGRESS)
            e.status = EnrollStatus.ACTIVE
        return g

    def set_attendance(self, enrollment_id: int, attended: int):
        e = _get(self.enr, enrollment_id, "ghi danh")
        e.record_attendance_count(attended)
        g = self.recalculate_enrollment(e)
        self.uow.commit()
        return g

    def save_scores(
        self,
        enrollment_id: int,
        quiz: float,
        midterm: float,
        final: float,
        comment: str | None,
        skill_scores: dict | None = None,
    ):
        e = _get(self.enr, enrollment_id, "ghi danh")
        e.grade.apply_scores(quiz, midterm, final, comment, skill_scores=skill_scores)
        g = self.recalculate_enrollment(e)
        self.uow.commit()
        return g


class AttendanceService:
    """Điểm danh chi tiết theo ngày học và tự đồng bộ attended_sessions."""

    def __init__(
        self,
        db: Session | None = None,
        enrollments: IEnrollmentRepository | None = None,
        attendances: IAttendanceRepository | None = None,
        grading: GradingService | None = None,
        uow: IUnitOfWork | None = None,
    ):
        self.uow = uow or SqlAlchemyUnitOfWork(db)
        self.enr = enrollments or EnrollmentRepository(db)
        self.att = attendances or AttendanceRepository(db)
        self.grading = grading or GradingService(db, enrollments=self.enr, uow=self.uow)

    def list_session(self, class_id: int, session_date: date) -> list[dict]:
        enrollments = [e for e in self.enr.of_class(class_id) if e.status != EnrollStatus.DROPPED]
        eids = [e.id for e in enrollments]
        by_eid = {a.enrollment_id: a for a in self.att.for_enrollments_on_date(eids, session_date)}
        return [
            {
                "enrollment_id": e.id,
                "student_id": e.student_id,
                "student_code": e.student.student_code,
                "student": e.student.user.full_name,
                "session_date": session_date,
                "status": by_eid[e.id].status.value if e.id in by_eid else AttendanceStatus.PRESENT.value,
                "note": by_eid[e.id].note if e.id in by_eid else None,
            }
            for e in enrollments
        ]

    def mark_bulk(self, class_id: int, session_date: date, items: list, recorded_by: int) -> list[dict]:
        try:
            for item in items:
                e = _get(self.enr, item.enrollment_id, "ghi danh")
                if e.class_id != class_id or e.status == EnrollStatus.DROPPED:
                    raise DomainError(f"Ghi danh #{item.enrollment_id} không thuộc lớp đang hoạt động.")
                rec = self.att.find(e.id, session_date)
                if rec:
                    rec.status, rec.note, rec.recorded_by = item.status, item.note, recorded_by
                    self.att.update(rec)
                else:
                    self.att.create(
                        Attendance(
                            enrollment_id=e.id,
                            session_date=session_date,
                            status=item.status,
                            note=item.note,
                            recorded_by=recorded_by,
                        )
                    )
                present_count = self.att.count_attended(e.id)
                e.attended_sessions = min(e.total_sessions, int(present_count))
                self.grading.recalculate_enrollment(e)
            self.uow.commit()
            return self.list_session(class_id, session_date)
        except Exception:
            self.uow.rollback()
            raise
