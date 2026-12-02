from datetime import date, datetime
from typing import Generic, TypeVar
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, joinedload
from app.domain.enums import AttendanceStatus, ClassStatus, EmailStatus, EnrollStatus, ExceptionType, Role
from app.models.entities import (
    AIInteractionLog, Attendance, ClassSchedule, Course, EmailLog, Enrollment, Grade,
    LearningPath, PaymentTransaction, Room, ScheduleException, SchoolClass, Student,
    Teacher, Tuition, User,
)

T = TypeVar("T")


def paginate_items(items: list, page: int | None, page_size: int) -> tuple[list, int]:
    total = len(items)
    if page is None:
        return items, total
    p = max(1, page)
    ps = max(1, min(page_size, 200))
    start = (p - 1) * ps
    return items[start : start + ps], total


class SqlAlchemyUnitOfWork:
    def __init__(self, db: Session):
        self.db = db

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()

    def flush(self) -> None:
        self.db.flush()


class ReadRepository(Generic[T]):
    model: type
    def __init__(self, db: Session): self.db = db
    def get_by_id(self, id: int): return self.db.get(self.model, id)
    def list_all(self): return list(self.db.scalars(select(self.model).order_by(self.model.id)))


class AppendOnlyRepository(ReadRepository[T]):
    def create(self, obj): self.db.add(obj); self.db.flush(); return obj


class CrudRepository(AppendOnlyRepository[T]):
    def update(self, obj): self.db.flush(); return obj
    def delete(self, obj): self.db.delete(obj); self.db.flush()


class UserRepository(CrudRepository[User]):
    model = User
    def by_username(self, u: str): return self.db.scalar(select(User).where(User.username == u))
    def by_email(self, e: str): return self.db.scalar(select(User).where(User.email == e))
    def count_all(self) -> int: return self.db.scalar(select(func.count(User.id))) or 0

    def list_filtered(self, role: Role | None = None, q: str | None = None) -> list[User]:
        stmt = select(User).order_by(User.id)
        if role:
            stmt = stmt.where(User.role == role)
        rows = list(self.db.scalars(stmt))
        if q:
            ql = q.strip().lower()
            rows = [u for u in rows if ql in u.username.lower() or ql in u.full_name.lower() or ql in u.email.lower()]
        return rows


class StudentRepository(CrudRepository[Student]):
    model = Student
    def by_user(self, uid: int): return self.db.scalar(select(Student).where(Student.user_id == uid))
    def by_code(self, code: str): return self.db.scalar(select(Student).where(Student.student_code == code))

    def list_filtered(self, roadmap_track: str | None = None, q: str | None = None) -> list[Student]:
        stmt = select(Student).options(joinedload(Student.user)).order_by(Student.id)
        if roadmap_track:
            stmt = stmt.where(Student.roadmap_track == roadmap_track)
        rows = list(self.db.scalars(stmt))
        if q:
            ql = q.strip().lower()
            rows = [
                s
                for s in rows
                if ql in s.student_code.lower() or ql in s.user.full_name.lower() or ql in s.user.email.lower()
            ]
        return rows


class TeacherRepository(CrudRepository[Teacher]):
    model = Teacher
    def by_user(self, uid: int): return self.db.scalar(select(Teacher).where(Teacher.user_id == uid))
    def by_code(self, code: str): return self.db.scalar(select(Teacher).where(Teacher.teacher_code == code))

    def list_filtered(self, specialization: str | None = None, q: str | None = None) -> list[Teacher]:
        stmt = select(Teacher).options(joinedload(Teacher.user)).order_by(Teacher.id)
        if specialization:
            stmt = stmt.where(Teacher.specialization == specialization)
        rows = list(self.db.scalars(stmt))
        if q:
            ql = q.strip().lower()
            rows = [
                t
                for t in rows
                if ql in t.teacher_code.lower() or ql in t.user.full_name.lower() or ql in t.specialization.lower()
            ]
        return rows


class RoomRepository(CrudRepository[Room]):
    model = Room
    def by_code(self, code: str): return self.db.scalar(select(Room).where(Room.room_code == code))


class CourseRepository(CrudRepository[Course]):
    model = Course
    def by_code(self, code: str): return self.db.scalar(select(Course).where(Course.course_code == code))
    def by_track(self, track: str):
        return list(self.db.scalars(select(Course).where(Course.roadmap_track == track).order_by(Course.level_order)))


class ClassRepository(CrudRepository[SchoolClass]):
    model = SchoolClass
    def by_code(self, code: str): return self.db.scalar(select(SchoolClass).where(SchoolClass.class_code == code))
    def get_for_update(self, cid: int):
        return self.db.scalar(select(SchoolClass).where(SchoolClass.id == cid).with_for_update())

    def active_count(self, cid: int) -> int:
        # Khóa hàng ghi danh đang hoạt động (trên MySQL FOR UPDATE đọc dữ liệu committed mới nhất, tránh stale REPEATABLE READ snapshot)
        rows = list(
            self.db.scalars(
                select(Enrollment.id)
                .where(Enrollment.class_id == cid, Enrollment.status != EnrollStatus.DROPPED)
                .with_for_update()
            )
        )
        return len(rows)

    def active_counts_map(self) -> dict[int, int]:
        rows = self.db.execute(
            select(Enrollment.class_id, func.count(Enrollment.id))
            .where(Enrollment.status != EnrollStatus.DROPPED)
            .group_by(Enrollment.class_id)
        ).all()
        return {cid: int(cnt) for cid, cnt in rows}

    def list_scoped(
        self,
        teacher_id: int | None = None,
        status: ClassStatus | None = None,
        q: str | None = None,
    ) -> list[SchoolClass]:
        stmt = (
            select(SchoolClass)
            .options(
                joinedload(SchoolClass.course),
                joinedload(SchoolClass.teacher).joinedload(Teacher.user),
                joinedload(SchoolClass.room),
            )
            .order_by(SchoolClass.id)
        )
        if teacher_id is not None:
            stmt = stmt.where(SchoolClass.teacher_id == teacher_id)
        if status:
            stmt = stmt.where(SchoolClass.status == status)
        rows = list(self.db.scalars(stmt))
        if q:
            ql = q.strip().lower()
            rows = [
                c
                for c in rows
                if ql in c.class_code.lower() or ql in c.course.name.lower() or ql in c.teacher.user.full_name.lower()
            ]
        return rows

    def exists_for_course(self, course_id: int) -> bool:
        return self.db.scalar(select(SchoolClass.id).where(SchoolClass.course_id == course_id).limit(1)) is not None

    def exists_for_default_room(self, room_id: int) -> bool:
        return self.db.scalar(select(SchoolClass.id).where(SchoolClass.default_room_id == room_id).limit(1)) is not None


class ScheduleRepository(CrudRepository[ClassSchedule]):
    model = ClassSchedule
    def same_day(self, dow: int): return list(self.db.scalars(select(ClassSchedule).where(ClassSchedule.day_of_week == dow)))
    def for_class(self, cid: int): return list(self.db.scalars(select(ClassSchedule).where(ClassSchedule.class_id == cid)))

    def for_classes(self, class_ids: set[int]) -> list[ClassSchedule]:
        if not class_ids:
            return []
        return list(
            self.db.scalars(
                select(ClassSchedule)
                .where(ClassSchedule.class_id.in_(class_ids))
                .options(
                    joinedload(ClassSchedule.room),
                    joinedload(ClassSchedule.klass).joinedload(SchoolClass.course),
                    joinedload(ClassSchedule.klass).joinedload(SchoolClass.teacher).joinedload(Teacher.user),
                )
                .order_by(ClassSchedule.day_of_week, ClassSchedule.start_time)
            )
        )

    def timetable(
        self, room_id: int | None = None, teacher_id: int | None = None, class_id: int | None = None
    ) -> list[ClassSchedule]:
        stmt = (
            select(ClassSchedule)
            .options(
                joinedload(ClassSchedule.room),
                joinedload(ClassSchedule.klass).joinedload(SchoolClass.course),
                joinedload(ClassSchedule.klass).joinedload(SchoolClass.teacher).joinedload(Teacher.user),
            )
            .order_by(ClassSchedule.day_of_week, ClassSchedule.start_time)
        )
        if room_id:
            stmt = stmt.where(ClassSchedule.room_id == room_id)
        if class_id:
            stmt = stmt.where(ClassSchedule.class_id == class_id)
        rows = list(self.db.scalars(stmt))
        if teacher_id is not None:
            rows = [s for s in rows if s.klass.teacher_id == teacher_id]
        return rows

    def exists_for_room(self, room_id: int) -> bool:
        return self.db.scalar(select(ClassSchedule.id).where(ClassSchedule.room_id == room_id).limit(1)) is not None


class ScheduleExceptionRepository(CrudRepository[ScheduleException]):
    model = ScheduleException
    def for_schedule(self, sid: int):
        return list(
            self.db.scalars(
                select(ScheduleException).where(ScheduleException.schedule_id == sid).order_by(ScheduleException.original_date)
            )
        )

    def find_by_schedule_and_date(self, sid: int, original_date: date) -> ScheduleException | None:
        return self.db.scalar(
            select(ScheduleException).where(
                ScheduleException.schedule_id == sid,
                ScheduleException.original_date == original_date,
            )
        )

    def for_original_date(self, original_date: date) -> list[ScheduleException]:
        return list(
            self.db.scalars(
                select(ScheduleException).where(ScheduleException.original_date == original_date)
            )
        )

    def for_new_date(self, new_date: date) -> list[ScheduleException]:
        return list(
            self.db.scalars(
                select(ScheduleException)
                .where(
                    ScheduleException.exception_type == ExceptionType.RESCHEDULED,
                    ScheduleException.new_date == new_date,
                )
                .options(joinedload(ScheduleException.schedule).joinedload(ClassSchedule.klass))
            )
        )


class EnrollmentRepository(AppendOnlyRepository[Enrollment]):
    model = Enrollment
    def of_student(self, sid: int): return list(self.db.scalars(select(Enrollment).where(Enrollment.student_id == sid)))

    def of_student_with_relations(self, sid: int) -> list[Enrollment]:
        return list(
            self.db.scalars(
                select(Enrollment)
                .where(Enrollment.student_id == sid)
                .options(
                    joinedload(Enrollment.student).joinedload(Student.user),
                    joinedload(Enrollment.klass).joinedload(SchoolClass.course),
                    joinedload(Enrollment.grade),
                    joinedload(Enrollment.tuition),
                )
                .order_by(Enrollment.id)
            )
        )

    def of_class(self, cid: int): return list(self.db.scalars(select(Enrollment).where(Enrollment.class_id == cid)))

    def active_gradebook(self, cid: int) -> list[Enrollment]:
        return list(
            self.db.scalars(
                select(Enrollment)
                .where(Enrollment.class_id == cid, Enrollment.status != EnrollStatus.DROPPED)
                .options(
                    joinedload(Enrollment.student).joinedload(Student.user),
                    joinedload(Enrollment.klass).joinedload(SchoolClass.course),
                    joinedload(Enrollment.grade),
                    joinedload(Enrollment.tuition),
                )
                .order_by(Enrollment.id)
            )
        )

    def find(self, sid: int, cid: int):
        return self.db.scalar(select(Enrollment).where(Enrollment.student_id == sid, Enrollment.class_id == cid))


class AttendanceRepository(CrudRepository[Attendance]):
    model = Attendance

    def for_enrollments_on_date(self, eids: list[int], session_date: date) -> list[Attendance]:
        if not eids:
            return []
        return list(
            self.db.scalars(
                select(Attendance).where(Attendance.enrollment_id.in_(eids), Attendance.session_date == session_date)
            )
        )

    def find(self, enrollment_id: int, session_date: date) -> Attendance | None:
        return self.db.scalar(
            select(Attendance).where(Attendance.enrollment_id == enrollment_id, Attendance.session_date == session_date)
        )

    def count_attended(self, enrollment_id: int) -> int:
        return self.db.scalar(
            select(func.count(Attendance.id)).where(
                Attendance.enrollment_id == enrollment_id,
                Attendance.status.in_([AttendanceStatus.PRESENT, AttendanceStatus.LATE]),
            )
        ) or 0

    def stats_by_enrollments(self, eids: list[int]) -> dict[int, dict[str, int]]:
        if not eids:
            return {}
        rows = self.db.execute(
            select(Attendance.enrollment_id, Attendance.status, func.count(Attendance.id))
            .where(Attendance.enrollment_id.in_(eids))
            .group_by(Attendance.enrollment_id, Attendance.status)
        ).all()
        out: dict[int, dict[str, int]] = {}
        for eid, st, cnt in rows:
            bucket = out.setdefault(eid, {"PRESENT": 0, "LATE": 0, "ABSENT": 0, "EXCUSED": 0})
            bucket[st.value] = int(cnt)
        return out

    def delete_for_enrollment(self, enrollment_id: int) -> int:
        res = self.db.execute(delete(Attendance).where(Attendance.enrollment_id == enrollment_id))
        self.db.flush()
        return int(res.rowcount or 0)


class TuitionRepository(AppendOnlyRepository[Tuition]):
    model = Tuition
    def get_for_update(self, tid: int):
        return self.db.scalar(select(Tuition).where(Tuition.id == tid).with_for_update())

    def by_enrollment(self, enrollment_id: int) -> Tuition | None:
        return self.db.scalar(select(Tuition).where(Tuition.enrollment_id == enrollment_id))

    def list_with_relations(self) -> list[Tuition]:
        return list(
            self.db.scalars(
                select(Tuition)
                .options(
                    joinedload(Tuition.enrollment).joinedload(Enrollment.student).joinedload(Student.user),
                    joinedload(Tuition.enrollment).joinedload(Enrollment.klass),
                )
                .order_by(Tuition.id)
            )
        )


class GradeRepository(AppendOnlyRepository[Grade]):
    model = Grade


class LearningPathRepository(AppendOnlyRepository[LearningPath]):
    model = LearningPath
    def of_student(self, sid: int): return list(self.db.scalars(select(LearningPath).where(LearningPath.student_id == sid)))
    def find(self, sid: int, cid: int):
        return self.db.scalar(select(LearningPath).where(LearningPath.student_id == sid, LearningPath.course_id == cid))

    def exists_for_course(self, course_id: int) -> bool:
        return self.db.scalar(select(LearningPath.id).where(LearningPath.course_id == course_id).limit(1)) is not None


class PaymentTransactionRepository(AppendOnlyRepository[PaymentTransaction]):
    model = PaymentTransaction
    def of_tuition(self, tid: int):
        return list(self.db.scalars(select(PaymentTransaction).where(PaymentTransaction.tuition_id == tid).order_by(PaymentTransaction.paid_at)))

    def get_for_update(self, tx_id: int) -> PaymentTransaction | None:
        return self.db.scalar(select(PaymentTransaction).where(PaymentTransaction.id == tx_id).with_for_update())

    def find_void_of(self, orig_id: int) -> PaymentTransaction | None:
        return self.db.scalar(select(PaymentTransaction).where(PaymentTransaction.void_of_id == orig_id))

    def count(self) -> int: return self.db.scalar(select(func.count(PaymentTransaction.id))) or 0


class EmailLogRepository(AppendOnlyRepository[EmailLog]):
    model = EmailLog
    def latest(self, limit: int = 200):
        return list(self.db.scalars(select(EmailLog).order_by(EmailLog.id.desc()).limit(limit)))

    def list_filtered(
        self, status: EmailStatus | None = None, q: str | None = None, limit: int = 1000
    ) -> list[EmailLog]:
        stmt = select(EmailLog).order_by(EmailLog.id.desc()).limit(limit)
        if status:
            stmt = stmt.where(EmailLog.status == status)
        rows = list(self.db.scalars(stmt))
        if q:
            ql = q.strip().lower()
            rows = [l for l in rows if ql in l.recipient.lower() or (l.error_message and ql in l.error_message.lower())]
        return rows

    def stale_pending(self, cutoff: datetime) -> list[EmailLog]:
        return list(
            self.db.scalars(
                select(EmailLog).where(
                    EmailLog.status.in_([EmailStatus.PENDING, EmailStatus.PROCESSING]),
                    EmailLog.created_at <= cutoff,
                )
            )
        )

    def claim_for_delivery(self, log_id: int) -> bool:
        res = self.db.execute(
            update(EmailLog)
            .where(EmailLog.id == log_id, EmailLog.status == EmailStatus.PENDING)
            .values(status=EmailStatus.PROCESSING)
        )
        self.db.commit()
        self.db.expire_all()
        return int(res.rowcount or 0) == 1


class AIInteractionLogRepository(AppendOnlyRepository[AIInteractionLog]):
    model = AIInteractionLog

    def latest(self, limit: int = 200) -> list[AIInteractionLog]:
        return list(self.db.scalars(select(AIInteractionLog).order_by(AIInteractionLog.id.desc()).limit(limit)))

    def list_filtered(self, feature: str | None = None, q: str | None = None, limit: int = 500) -> list[AIInteractionLog]:
        rows = self.latest(limit=limit)
        if feature:
            rows = [r for r in rows if r.feature.value == feature]
        if q:
            ql = q.strip().lower()
            rows = [
                r
                for r in rows
                if ql in r.prompt_summary.lower()
                or (r.response_text and ql in r.response_text.lower())
                or ql in r.model.lower()
            ]
        return rows
