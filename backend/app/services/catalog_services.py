"""Application Services cho Identity, Danh mục học vụ & Cổng Học viên (tách truy vấn khỏi Router)."""
from datetime import date
from threading import Lock
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import hash_password
from app.domain.enums import ClassStatus, EmailStatus, EnrollStatus, PaymentStatus, Role
from app.domain.errors import DomainError, NotFoundError, PermissionDenied
from app.models.entities import Course, Room, SchoolClass, Student, Teacher, User
from app.repositories.interfaces import (
    IClassRepository, ICourseRepository, IEmailLogRepository, IEnrollmentRepository,
    ILearningPathRepository, IPaymentTransactionRepository, IRoomRepository,
    IScheduleRepository, IStudentRepository, ITeacherRepository, ITuitionRepository,
    IUnitOfWork, IUserRepository,
)
from app.repositories.sql import SqlAlchemyUnitOfWork
from app.services.core_services import LearningPathService


_setup_admin_lock = Lock()


class UserAccountService:
    def __init__(self, uow: IUnitOfWork, users: IUserRepository):
        self.uow = uow
        self.users = users

    def count_users(self) -> int:
        return self.users.count_all()

    def list_users(self, role: Role | None = None, q: str | None = None) -> list[User]:
        return self.users.list_filtered(role=role, q=q)

    def setup_initial_admin(self, username: str, email: str, full_name: str, password: str) -> User:
        if not settings.ALLOW_INITIAL_ADMIN_SETUP:
            raise PermissionDenied("Chức năng khởi tạo quản trị ban đầu đã bị tắt theo cấu hình hệ thống.")
        db = getattr(self.uow, "db", None)
        with _setup_admin_lock:
            mysql_locked = False
            dialect = db.bind.dialect.name if db is not None and db.bind is not None else ""
            try:
                if db is not None:
                    if dialect == "mysql":
                        got = db.execute(text("SELECT GET_LOCK('httt24_setup_admin', 10)")).scalar()
                        if got != 1:
                            raise DomainError("Hệ thống đang bận khởi tạo quản trị viên, vui lòng thử lại.")
                        mysql_locked = True
                    elif dialect == "sqlite" and db.bind.pool.__class__.__name__ != "StaticPool" and not db.in_transaction():
                        db.execute(text("BEGIN IMMEDIATE"))
                if self.count_users() > 0:
                    raise PermissionDenied("Hệ thống đã có tài khoản, chức năng khởi tạo quản trị ban đầu đã khóa.")
                return self.create_user(username, email, full_name, password, Role.ADMIN)
            except Exception:
                self.uow.rollback()
                raise
            finally:
                if mysql_locked and db is not None:
                    try:
                        db.execute(text("SELECT RELEASE_LOCK('httt24_setup_admin')"))
                    except Exception:
                        pass

    def create_user(self, username: str, email: str, full_name: str, password: str, role: Role) -> User:
        if self.users.by_username(username):
            raise DomainError("Tên đăng nhập đã tồn tại.")
        if self.users.by_email(email):
            raise DomainError("Email đã được sử dụng.")
        u = self.users.create(
            User(
                username=username,
                email=email,
                full_name=full_name,
                role=role,
                password_hash=hash_password(password),
            )
        )
        self.uow.commit()
        return u

    def patch_user(self, uid: int, full_name: str | None, is_active: bool | None, new_password: str | None) -> User:
        u = self.users.get_by_id(uid)
        if not u:
            raise NotFoundError("Không tìm thấy tài khoản.")
        if full_name:
            u.full_name = full_name
        if is_active is not None:
            u.set_active(is_active)
        if new_password:
            u.set_password_hash(hash_password(new_password))
        self.uow.commit()
        return u


class TeacherService:
    def __init__(self, uow: IUnitOfWork, users: IUserRepository, teachers: ITeacherRepository):
        self.uow = uow
        self.users = users
        self.teachers = teachers

    def list_teachers(self, specialization: str | None = None, q: str | None = None) -> list[Teacher]:
        return self.teachers.list_filtered(specialization=specialization, q=q)

    def list_unlinked_teacher_users(self) -> list[User]:
        """Trả các tài khoản có role TEACHER nhưng chưa có hồ sơ Teacher liên kết."""
        linked_ids = {t.user_id for t in self.teachers.list_all()}
        return [u for u in self.users.list_filtered(role=Role.TEACHER) if u.id not in linked_ids]

    def _resolve_teacher_code(self, requested_code: str | None, user_id: int) -> str:
        code = (requested_code or "").strip()
        if code:
            if self.teachers.by_code(code):
                raise DomainError(f"Mã giảng viên {code} đã tồn tại.")
            return code
        n = user_id
        while self.teachers.by_code(f"GV{n:03d}"):
            n += 1
        return f"GV{n:03d}"

    def create_teacher(self, body) -> Teacher:
        try:
            if not (body.username and body.email and body.full_name):
                raise DomainError("Cần username, email và full_name.")
            if self.users.by_username(body.username):
                raise DomainError("Tên đăng nhập đã tồn tại.")
            if self.users.by_email(body.email):
                raise DomainError("Email đã được sử dụng.")
            if body.teacher_code and self.teachers.by_code(body.teacher_code.strip()):
                raise DomainError(f"Mã giảng viên {body.teacher_code.strip()} đã tồn tại.")
            u = self.users.create(
                User(
                    username=body.username,
                    email=body.email,
                    full_name=body.full_name,
                    role=Role.TEACHER,
                    password_hash=hash_password(body.password),
                )
            )
            code = self._resolve_teacher_code(body.teacher_code, u.id)
            t = self.teachers.create(
                Teacher(
                    user_id=u.id,
                    teacher_code=code,
                    specialization=body.specialization,
                    certification=body.certification,
                    hourly_rate=body.hourly_rate,
                )
            )
            self.uow.commit()
            return t
        except Exception:
            self.uow.rollback()
            raise

    def link_teacher(self, body) -> Teacher:
        """Liên kết hồ sơ giảng viên vào một tài khoản TEACHER đã tồn tại nhưng chưa có hồ sơ."""
        try:
            u = self.users.get_by_id(body.user_id)
            if not u:
                raise NotFoundError("Không tìm thấy tài khoản.")
            if u.role != Role.TEACHER:
                raise DomainError("Chỉ có thể liên kết tài khoản có vai trò Giảng viên (TEACHER).")
            if self.teachers.by_user(u.id):
                raise DomainError("Tài khoản này đã được liên kết với một hồ sơ giảng viên.")
            code = self._resolve_teacher_code(body.teacher_code, u.id)
            t = self.teachers.create(
                Teacher(
                    user_id=u.id,
                    teacher_code=code,
                    specialization=body.specialization,
                    certification=body.certification,
                    hourly_rate=body.hourly_rate,
                )
            )
            self.uow.commit()
            return t
        except Exception:
            self.uow.rollback()
            raise

    def update_teacher(self, tid: int, body) -> Teacher:
        t = self.teachers.get_by_id(tid)
        if not t:
            raise NotFoundError("Không tìm thấy giảng viên.")
        if body.email and body.email != t.user.email:
            if self.users.by_email(body.email):
                raise DomainError("Email đã được sử dụng.")
            t.user.email = body.email
        if body.teacher_code and body.teacher_code != t.teacher_code:
            if self.teachers.by_code(body.teacher_code):
                raise DomainError(f"Mã giảng viên {body.teacher_code} đã tồn tại.")
            t.teacher_code = body.teacher_code
        t.specialization, t.certification, t.hourly_rate = body.specialization, body.certification, body.hourly_rate
        if body.full_name:
            t.user.full_name = body.full_name
        self.uow.commit()
        return t


class AcademicCatalogService:
    """Quản lý Phòng học, Khóa học, Học viên, Lớp học & truy vấn học vụ/tài chính."""

    def __init__(
        self,
        uow: IUnitOfWork,
        users: IUserRepository,
        rooms: IRoomRepository,
        courses: ICourseRepository,
        students: IStudentRepository,
        teachers: ITeacherRepository,
        classes: IClassRepository,
        schedules: IScheduleRepository,
        enrollments: IEnrollmentRepository,
        paths: ILearningPathRepository,
        tuitions: ITuitionRepository,
        transactions: IPaymentTransactionRepository,
        email_logs: IEmailLogRepository,
    ):
        self.uow = uow
        self.users = users
        self.rooms = rooms
        self.courses = courses
        self.students = students
        self.teachers = teachers
        self.classes = classes
        self.schedules = schedules
        self.enrollments = enrollments
        self.paths = paths
        self.tuitions = tuitions
        self.transactions = transactions
        self.email_logs = email_logs

    # -- Rooms --
    def list_rooms(self) -> list[Room]:
        return self.rooms.list_all()

    def create_room(self, data: dict) -> Room:
        if self.rooms.by_code(data["room_code"]):
            raise DomainError(f"Mã phòng {data['room_code']} đã tồn tại.")
        r = self.rooms.create(Room(**data))
        self.uow.commit()
        return r

    def update_room(self, rid: int, data: dict) -> Room:
        r = self.rooms.get_by_id(rid)
        if not r:
            raise NotFoundError("Không tìm thấy phòng.")
        if data["room_code"] != r.room_code and self.rooms.by_code(data["room_code"]):
            raise DomainError(f"Mã phòng {data['room_code']} đã tồn tại.")
        for k, v in data.items():
            setattr(r, k, v)
        self.uow.commit()
        return r

    def delete_room(self, rid: int) -> None:
        r = self.rooms.get_by_id(rid)
        if not r:
            raise NotFoundError("Không tìm thấy phòng.")
        if self.schedules.exists_for_room(rid):
            raise DomainError("Phòng đang được dùng trong thời khóa biểu.")
        if self.classes.exists_for_default_room(rid):
            raise DomainError("Phòng đang được gán làm phòng mặc định của lớp học.")
        self.rooms.delete(r)
        self.uow.commit()

    # -- Courses --
    def list_courses(self) -> list[Course]:
        return self.courses.list_all()

    def create_course(self, data: dict) -> Course:
        if self.courses.by_code(data["course_code"]):
            raise DomainError(f"Mã khóa học {data['course_code']} đã tồn tại.")
        c = self.courses.create(Course(**data))
        self.uow.commit()
        return c

    def update_course(self, cid: int, data: dict) -> Course:
        c = self.courses.get_by_id(cid)
        if not c:
            raise NotFoundError("Không tìm thấy khóa học.")
        if data["course_code"] != c.course_code and self.courses.by_code(data["course_code"]):
            raise DomainError(f"Mã khóa học {data['course_code']} đã tồn tại.")
        for k, v in data.items():
            setattr(c, k, v)
        self.uow.commit()
        return c

    def delete_course(self, cid: int) -> None:
        c = self.courses.get_by_id(cid)
        if not c:
            raise NotFoundError("Không tìm thấy khóa học.")
        if self.classes.exists_for_course(cid):
            raise DomainError("Khóa học đang có lớp học tham chiếu.")
        if self.paths.exists_for_course(cid):
            raise DomainError("Khóa học đang có lộ trình học viên tham chiếu.")
        self.courses.delete(c)
        self.uow.commit()

    # -- Students --
    def list_students(self, roadmap_track: str | None = None, q: str | None = None) -> list[Student]:
        return self.students.list_filtered(roadmap_track=roadmap_track, q=q)

    def get_student(self, sid: int) -> Student:
        s = self.students.get_by_id(sid)
        if not s:
            raise NotFoundError("Không tìm thấy học viên.")
        return s

    def create_student(self, body) -> Student:
        try:
            if not (body.username and body.email and body.full_name and body.roadmap_track):
                raise DomainError("Cần username, email, full_name và roadmap_track.")
            if self.users.by_username(body.username):
                raise DomainError("Tên đăng nhập đã tồn tại.")
            if self.users.by_email(body.email):
                raise DomainError("Email đã được sử dụng.")
            if body.student_code and self.students.by_code(body.student_code):
                raise DomainError(f"Mã học viên {body.student_code} đã tồn tại.")
            u = self.users.create(
                User(
                    username=body.username,
                    email=body.email,
                    full_name=body.full_name,
                    role=Role.STUDENT,
                    password_hash=hash_password(body.password),
                )
            )
            code = body.student_code
            if not code:
                n = u.id
                while self.students.by_code(f"HV{date.today().year}{n:03d}"):
                    n += 1
                code = f"HV{date.today().year}{n:03d}"
            s = self.students.create(
                Student(
                    user_id=u.id,
                    student_code=code,
                    dob=body.dob,
                    phone=body.phone,
                    parent_phone=body.parent_phone,
                    placement_score=body.placement_score,
                    target_goal=body.target_goal,
                    roadmap_track=body.roadmap_track,
                )
            )
            self.uow.commit()
            return s
        except Exception:
            self.uow.rollback()
            raise

    def update_student(self, sid: int, body) -> Student:
        s = self.get_student(sid)
        if body.email and body.email != s.user.email:
            if self.users.by_email(body.email):
                raise DomainError("Email đã được sử dụng.")
            s.user.email = body.email
        if body.student_code and body.student_code != s.student_code:
            if self.students.by_code(body.student_code):
                raise DomainError(f"Mã học viên {body.student_code} đã tồn tại.")
            s.student_code = body.student_code
        for k in ("dob", "phone", "parent_phone", "placement_score", "target_goal", "roadmap_track", "status"):
            v = getattr(body, k)
            if v is not None:
                setattr(s, k, v)
        if body.full_name:
            s.user.full_name = body.full_name
        self.uow.commit()
        return s

    # -- Classes & Scoped Reads --
    def _validate_class_payload(self, body, existing: SchoolClass | None = None) -> None:
        if (not existing or body.class_code != existing.class_code) and self.classes.by_code(body.class_code):
            raise DomainError(f"Mã lớp {body.class_code} đã tồn tại.")
        if not self.courses.get_by_id(body.course_id):
            raise NotFoundError(f"Không tìm thấy khóa học #{body.course_id}.")
        if not self.teachers.get_by_id(body.teacher_id):
            raise NotFoundError(f"Không tìm thấy giảng viên #{body.teacher_id}.")
        room = self.rooms.get_by_id(body.default_room_id)
        if not room:
            raise NotFoundError("Không tìm thấy phòng.")
        active = self.classes.active_count(existing.id) if existing else 0
        SchoolClass.ensure_valid_schedule(body.start_date, body.end_date, body.max_students, room, active_count=active)

    def assert_can_manage_class(self, user: User, klass: SchoolClass) -> None:
        if user.role == Role.TEACHER:
            t = self.teachers.by_user(user.id)
            if not t or t.id != klass.teacher_id:
                raise PermissionDenied("Giảng viên chỉ được thao tác trên lớp mình phụ trách.")

    def list_classes(
        self, user: User, status: ClassStatus | None = None, q: str | None = None
    ) -> tuple[list[SchoolClass], dict[int, int]]:
        teacher_id = None
        if user.role == Role.TEACHER:
            t = self.teachers.by_user(user.id)
            if not t:
                return [], {}
            teacher_id = t.id
        rows = self.classes.list_scoped(teacher_id=teacher_id, status=status, q=q)
        return rows, self.classes.active_counts_map()

    def get_class(self, cid: int, user: User) -> tuple[SchoolClass, int]:
        c = self.classes.get_by_id(cid)
        if not c:
            raise NotFoundError("Không tìm thấy lớp.")
        self.assert_can_manage_class(user, c)
        return c, self.classes.active_count(c.id)

    def create_class(self, body) -> SchoolClass:
        self._validate_class_payload(body)
        c = self.classes.create(SchoolClass(**body.model_dump()))
        self.uow.commit()
        return c

    def update_class(self, cid: int, body) -> SchoolClass:
        c = self.classes.get_by_id(cid)
        if not c:
            raise NotFoundError("Không tìm thấy lớp.")
        self._validate_class_payload(body, existing=c)
        for k, v in body.model_dump().items():
            setattr(c, k, v)
        self.uow.commit()
        return c

    def list_timetable(
        self, user: User, room_id: int | None = None, teacher_id: int | None = None, class_id: int | None = None
    ):
        if user.role == Role.TEACHER:
            t = self.teachers.by_user(user.id)
            teacher_id = t.id if t else -1
        return self.schedules.timetable(room_id=room_id, teacher_id=teacher_id, class_id=class_id)

    def get_gradebook(self, cid: int, user: User):
        c = self.classes.get_by_id(cid)
        if not c:
            raise NotFoundError("Không tìm thấy lớp.")
        self.assert_can_manage_class(user, c)
        return self.enrollments.active_gradebook(cid)

    def get_enrollment_checked(self, eid: int, user: User):
        e = self.enrollments.get_by_id(eid)
        if not e:
            raise NotFoundError("Không tìm thấy ghi danh.")
        self.assert_can_manage_class(user, e.klass)
        return e

    def list_tuitions(self, payment_status: PaymentStatus | None = None, overdue_only: bool = False, q: str | None = None):
        rows = self.tuitions.list_with_relations()
        today = date.today()
        if payment_status:
            rows = [t for t in rows if t.payment_status == payment_status]
        if overdue_only:
            rows = [t for t in rows if t.enrollment.status != EnrollStatus.DROPPED and t.is_overdue(today)]
        if q:
            ql = q.strip().lower()
            rows = [
                t
                for t in rows
                if ql in t.enrollment.student.user.full_name.lower() or ql in t.enrollment.klass.class_code.lower()
            ]
        return rows

    def list_tuition_transactions(self, tid: int):
        if not self.tuitions.get_by_id(tid):
            raise NotFoundError(f"Không tìm thấy hóa đơn #{tid}.")
        return self.transactions.of_tuition(tid)

    def list_email_logs(self, status: EmailStatus | None = None, q: str | None = None):
        return self.email_logs.list_filtered(status=status, q=q, limit=1000)


class StudentPortalService:
    """Read Layer tách rời HTTP cho cổng học viên và AI Context Builder (tôn trọng chống IDOR)."""

    def __init__(
        self,
        students: IStudentRepository,
        enrollments: IEnrollmentRepository,
        schedules: IScheduleRepository,
        transactions: IPaymentTransactionRepository,
        learning_paths: ILearningPathRepository,
    ):
        self.students = students
        self.enrollments = enrollments
        self.schedules = schedules
        self.transactions = transactions
        self.learning_paths = learning_paths

    def student_by_user(self, user_id: int) -> Student | None:
        return self.students.by_user(user_id)

    def roadmap(self, student_id: int) -> list[dict]:
        rows = sorted(self.learning_paths.of_student(student_id), key=lambda p: p.course.level_order)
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

    def timetable(self, student_id: int):
        class_ids = {
            e.class_id for e in self.enrollments.of_student(student_id) if e.status != EnrollStatus.DROPPED
        }
        return self.schedules.for_classes(class_ids)

    def grades(self, student_id: int):
        return [
            e
            for e in self.enrollments.of_student_with_relations(student_id)
            if e.status != EnrollStatus.DROPPED
        ]

    def tuitions_with_transactions(self, student_id: int):
        enrollments = self.enrollments.of_student_with_relations(student_id)
        return [(e.tuition, self.transactions.of_tuition(e.tuition.id)) for e in enrollments if e.tuition]
