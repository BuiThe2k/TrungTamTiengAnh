"""Seed danh mục và dữ liệu demo.

Chạy `python -m app.seed` để chỉ nạp danh mục (yêu cầu đã chạy `alembic upgrade head`), không tạo tài khoản.
Chạy `seed_demo(db)` hoặc bộ test để nạp dữ liệu demo có tài khoản mẫu ở môi trường non-production.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal
from sqlalchemy import func, inspect, select
from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.domain.enums import (
    AIFeature, AIStatus, AttendanceStatus, ClassStatus, CourseCategory, EmailStatus, EmailType,
    ExceptionType, PathStatus, Role, RoomStatus,
)
from app.models.entities import (
    AIInteractionLog, Attendance, ClassSchedule, Course, EmailLog, Enrollment, Grade,
    LearningPath, PaymentTransaction, Room, ScheduleException, SchoolClass, Student, Teacher,
    Tuition, User,
)
from app.repositories.sql import (
    ClassRepository, RoomRepository, ScheduleExceptionRepository, ScheduleRepository,
)
from app.services.core_services import (
    EnrollmentService, GradingService, LearningPathService, ScheduleConflictService, TuitionService,
)

_DEFAULT_ROOMS = (
    ("P101", 20, RoomStatus.AVAILABLE),
    ("P102", 15, RoomStatus.AVAILABLE),
    ("P201", 30, RoomStatus.AVAILABLE),
    ("P202", 10, RoomStatus.MAINTENANCE),
)

_DEFAULT_COURSES = (
    ("IE-FND", "Tiếng Anh nền tảng", CourseCategory.ACADEMIC_ENGLISH, "IELTS", 1, 4000000, 5, "A2 / 3.5-4.0", "Củng cố ngữ pháp, phát âm và từ vựng học thuật cơ bản."),
    ("IE-PRE", "Pre-IELTS 4.0-5.0", CourseCategory.ACADEMIC_ENGLISH, "IELTS", 2, 6000000, 5, "B1 / 4.0-5.0", "Làm quen cấu trúc 4 kỹ năng IELTS và chiến lược làm bài."),
    ("IE-INT", "IELTS Intensive 5.5-6.5", CourseCategory.ACADEMIC_ENGLISH, "IELTS", 3, 9000000, 5.5, "B2 / 5.5-6.5", "Luyện đề chuyên sâu Listening, Reading, Writing và Speaking."),
    ("IE-MST", "IELTS Master 7.0+", CourseCategory.ACADEMIC_ENGLISH, "IELTS", 4, 12000000, 6, "C1 / 7.0+", "Tối ưu lập luận Writing Task 2, Speaking Part 3 band 7.0+."),
    ("GT-1", "Giao tiếp phản xạ", CourseCategory.COMMUNICATION, "Giao tiếp", 1, 3500000, 5, "B1 Giao tiếp", "Thực hành phản xạ hội thoại, phát âm tự nhiên theo tình huống."),
    ("KIDS-1", "Tiếng Anh thiếu nhi (Starters)", CourseCategory.KIDS_ENGLISH, "Tiếng Anh thiếu nhi", 1, 3000000, 5, "Pre-A1 Starters", "Phát triển từ vựng, phát âm chuẩn và phản xạ tiếng Anh tự nhiên cho trẻ em."),
)

_DEMO_USERNAMES = (
    "admin", "staff", "teacher1", "teacher2", "teacher3", *(f"student{i}" for i in range(1, 11)),
)
_DEMO_CLASS_SPECS = (
    ("PRE-K12", 1, 0, 0, 15),
    ("IELTS55-K08", 2, 0, 2, 25),
    ("GT-K05", 4, 1, 1, 12),
    ("KIDS-K03", 5, 2, 1, 10),
)
# (student_idx, class_idx, discount, due_date, has_final)
_DEMO_ENROLLMENT_PLAN = (
    (0, 0, 0, date(2026, 12, 20), False),      # student1 in PRE-K12 -> chưa thi cuối kỳ (IN_PROGRESS)
    (1, 0, 500000, date(2026, 11, 10), False), # student2 in PRE-K12 -> quá hạn đóng phí
    (2, 0, 0, date(2026, 12, 20), True),       # student3 in PRE-K12 -> đã có điểm cuối kỳ
    (3, 2, 0, date(2026, 12, 20), True),       # student4 in GT-K05
    (2, 1, 0, date(2026, 12, 20), True),       # student3 hoàn thành PRE-K12 trước IELTS55-K08
    (4, 2, 0, date(2026, 12, 20), False),      # student5 in GT-K05
    (5, 3, 0, date(2026, 12, 20), True),       # student6 in KIDS-K03
    (6, 1, 0, date(2026, 12, 20), False),      # student7 in IELTS55-K08
    (8, 1, 500000, date(2026, 12, 20), False), # student9 in IELTS55-K08 -> đang học, chưa hoàn thành
    (9, 3, 0, date(2026, 12, 20), False),      # student10 in KIDS-K03
)
# Các mức đã hoàn thành trước khi vào lớp đang được seed (lịch sử demo).
_DEMO_COMPLETED_HISTORY = (
    (0, 0), (1, 0), (2, 0), (6, 0), (6, 1), (8, 0), (8, 1),
)
_BUSINESS_MODELS = (
    User, Teacher, Student, Room, Course, LearningPath, SchoolClass, ClassSchedule,
    ScheduleException, Enrollment, Attendance, Tuition, PaymentTransaction, Grade, EmailLog,
    AIInteractionLog,
)
_DEMO_MIN_COUNTS = (
    (Teacher, 3),
    (Student, 10),
    (LearningPath, 25),
    (ClassSchedule, 6),
    (ScheduleException, 2),
    (Enrollment, len(_DEMO_ENROLLMENT_PLAN)),
    (Attendance, sum(min(20, 12 + i % 8) for i in range(len(_DEMO_ENROLLMENT_PLAN)))),
    (Tuition, len(_DEMO_ENROLLMENT_PLAN)),
    (PaymentTransaction, 4),
    (Grade, len(_DEMO_ENROLLMENT_PLAN)),
    (EmailLog, 1),
    (AIInteractionLog, 2),
)


class _SeedFlushUnitOfWork:
    """UnitOfWork dùng nội bộ trong seed_demo: đổi commit() thành flush() để gom toàn bộ vào 1 transaction."""

    def __init__(self, db):
        self.db = db

    def commit(self) -> None:
        self.db.flush()

    def rollback(self) -> None:
        # Không rollback cục bộ giữa chừng; khối try/except ngoài cùng của seed_demo() sẽ rollback toàn phần.
        pass

    def flush(self) -> None:
        self.db.flush()


def _make_room(code: str, capacity: int, status: RoomStatus) -> Room:
    return Room(room_code=code, capacity=capacity, status=status)


def _make_course(spec: tuple) -> Course:
    code, name, category, track, level, fee, passing, target, description = spec
    return Course(
        course_code=code,
        name=name,
        category=category,
        roadmap_track=track,
        level_order=level,
        standard_tuition_fee=Decimal(fee),
        passing_score=passing,
        target_cefr_or_band=target,
        description=description,
    )


def _ensure_demo_seed_allowed() -> None:
    if settings.is_production:
        raise RuntimeError("Không được phép gọi seed_demo() trong môi trường production.")
    if not settings.demo_seed_enabled:
        raise RuntimeError("Không được phép gọi seed_demo() khi ALLOW_DEMO_SEED=false.")


def _classify_demo_db_state(db) -> Literal["clean", "complete"]:
    """Phân biệt DB sạch, bộ demo đầy đủ, hoặc DB đã có dữ liệu thật / dữ liệu dở dang."""
    counts = {m: (db.scalar(select(func.count()).select_from(m)) or 0) for m in _BUSINESS_MODELS}
    if all(v == 0 for v in counts.values()):
        return "clean"

    has_all_markers = (
        set(db.scalars(select(User.username).where(User.username.in_(_DEMO_USERNAMES)))) == set(_DEMO_USERNAMES)
        and set(db.scalars(select(Room.room_code).where(Room.room_code.in_([r[0] for r in _DEFAULT_ROOMS]))))
        == {r[0] for r in _DEFAULT_ROOMS}
        and set(db.scalars(select(Course.course_code).where(Course.course_code.in_([c[0] for c in _DEFAULT_COURSES]))))
        == {c[0] for c in _DEFAULT_COURSES}
        and set(db.scalars(select(SchoolClass.class_code).where(SchoolClass.class_code.in_([k[0] for k in _DEMO_CLASS_SPECS]))))
        == {k[0] for k in _DEMO_CLASS_SPECS}
        and all(counts[model] >= min_cnt for model, min_cnt in _DEMO_MIN_COUNTS)
    )
    if has_all_markers:
        return "complete"

    non_empty = {m.__tablename__: cnt for m, cnt in counts.items() if cnt > 0}
    raise RuntimeError(
        "CSDL đã có dữ liệu người dùng/nghiệp vụ hoặc dữ liệu demo dở dang "
        f"({non_empty}), không thể chạy seed_demo() đè lên. "
        "Chỉ chạy seed_demo() trên DB trống hoàn toàn (hoặc DB đã chứa đủ bộ dữ liệu demo)."
    )


def ensure_schema_at_alembic_head(target_engine=engine) -> str:
    """Xác minh DB đã được migrate đúng Alembic head trước khi chạy seed CLI."""
    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory

    backend_root = Path(__file__).resolve().parent.parent
    alembic_ini = backend_root / "alembic.ini"
    alembic_dir = backend_root / "alembic"
    if not alembic_ini.exists() or not alembic_dir.is_dir():
        raise RuntimeError(f"Không tìm thấy cấu hình Alembic tại {alembic_dir}.")

    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(alembic_dir))
    expected_heads = set(ScriptDirectory.from_config(cfg).get_heads())

    with target_engine.connect() as conn:
        insp = inspect(conn)
        if not insp.has_table("alembic_version"):
            raise RuntimeError(
                "CSDL chưa có bảng alembic_version (chưa chạy Alembic migration). "
                "Hãy chạy `alembic upgrade head` (hoặc dùng `database/seed_data.sql` nếu dựng từ `schema.sql`) trước khi seed."
            )
        current_heads = set(MigrationContext.configure(conn).get_current_heads())
        if current_heads != expected_heads:
            raise RuntimeError(
                f"Schema CSDL đang ở revision {sorted(current_heads) or ['<empty>']}, "
                f"chưa khớp Alembic head {sorted(expected_heads)}. Hãy chạy `alembic upgrade head` trước khi seed."
            )
        missing_tables = [t for t in ("rooms", "courses") if not insp.has_table(t)]
        if missing_tables:
            raise RuntimeError(
                f"Thiếu bảng danh mục {missing_tables} dù có alembic_version. Hãy kiểm tra lại bằng `alembic upgrade head`."
            )
    return next(iter(expected_heads))


def seed(db) -> bool:
    """Nạp dữ liệu danh mục an toàn; không tạo hoặc thay đổi tài khoản."""
    existing_rooms = set(db.scalars(select(Room.room_code)))
    existing_courses = set(db.scalars(select(Course.course_code)))

    rooms = [_make_room(*spec) for spec in _DEFAULT_ROOMS if spec[0] not in existing_rooms]
    courses = [_make_course(spec) for spec in _DEFAULT_COURSES if spec[0] not in existing_courses]

    if not rooms and not courses:
        return False
    db.add_all(rooms + courses)
    db.commit()
    return True


def seed_demo(db) -> bool:
    """Nạp toàn bộ dữ liệu demo trong 1 transaction. Chỉ dùng cho test hoặc môi trường non-production."""
    _ensure_demo_seed_allowed()
    if _classify_demo_db_state(db) == "complete":
        return False

    uow = _SeedFlushUnitOfWork(db)

    def add_user(un: str, name: str, role: Role, pw: str, email: str | None = None) -> User:
        u = User(
            username=un,
            email=email or f"{un}@center.vn",
            full_name=name,
            role=role,
            password_hash=hash_password(pw),
        )
        db.add(u)
        db.flush()
        return u

    try:
        add_user("admin", "Quản trị viên", Role.ADMIN, "Admin@123")
        staff = add_user("staff", "Giáo vụ Thảo", Role.STAFF, "Staff@123")
        T = []
        for i, (un, n, sp, cert, rate) in enumerate(
            [
                ("teacher1", "Cô Lan", "IELTS", "IELTS 8.5, CELTA", 350000),
                ("teacher2", "Thầy Hùng", "Giao tiếp", "TESOL International", 300000),
                ("teacher3", "Cô Mai", "Tiếng Anh thiếu nhi", "CELTA Young Learners, TESOL Kids", 320000),
            ],
            1,
        ):
            u = add_user(un, n, Role.TEACHER, "Teacher@123")
            t = Teacher(
                user_id=u.id,
                teacher_code=f"GV{i:03d}",
                specialization=sp,
                certification=cert,
                hourly_rate=Decimal(rate),
            )
            db.add(t)
            T.append(t)

        R = [_make_room(*spec) for spec in _DEFAULT_ROOMS]
        C = [_make_course(spec) for spec in _DEFAULT_COURSES]
        db.add_all(R + C)
        db.flush()

        d0, d1 = date(2026, 9, 1), date(2027, 2, 28)
        K = [
            SchoolClass(
                class_code=cc,
                course_id=C[ci].id,
                teacher_id=T[ti].id,
                default_room_id=R[ri].id,
                start_date=d0,
                end_date=d1,
                max_students=m,
                status=ClassStatus.RUNNING,
            )
            for cc, ci, ti, ri, m in _DEMO_CLASS_SPECS
        ]
        db.add_all(K)
        db.flush()

        cfl = ScheduleConflictService(
            ScheduleRepository(db),
            ClassRepository(db),
            RoomRepository(db),
            exceptions=ScheduleExceptionRepository(db),
            uow=uow,
        )
        schedules_created = [
            cfl.create(db, K[ki].id, day, time.fromisoformat(s), time.fromisoformat(e), R[ri].id)
            for ki, day, s, e, ri in [
                (0, 2, "18:00", "19:30", 0),
                (0, 4, "18:00", "19:30", 0),
                (1, 3, "18:30", "20:30", 2),
                (1, 5, "18:30", "20:30", 2),
                (2, 6, "17:30", "19:00", 1),
                (3, 7, "09:00", "10:30", 1),
            ]
        ]

        # 2 ngoại lệ lịch mẫu (đặt trên lịch 3 và 5 để không ảnh hưởng lịch 1 dùng trong test)
        cfl.add_exception(
            db, schedules_created[2].id, date(2026, 11, 10), ExceptionType.CANCELLED,
            reason="Nghỉ bảo trì hệ thống âm thanh",
        )
        cfl.add_exception(
            db, schedules_created[4].id, date(2026, 11, 13), ExceptionType.RESCHEDULED,
            new_date=date(2026, 11, 15), new_start=time(14, 0), new_end=time(15, 30),
            new_room_id=R[1].id, reason="Dời lịch học bù cuối tuần",
        )

        # 10 học viên theo WBS-2.2
        student_specs = [
            ("Nguyễn Minh Anh", "IELTS", "IELTS 6.5"),
            ("Trần Quốc Bảo", "IELTS", "IELTS 6.0"),
            ("Lê Thu Cúc", "IELTS", "IELTS 7.0"),
            ("Phạm Đức Dũng", "Giao tiếp", "Giao tiếp công sở"),
            ("Võ Hải Yến", "Giao tiếp", "Phản xạ tự nhiên"),
            ("Đặng Gia Hân", "Tiếng Anh thiếu nhi", "Cambridge Starters"),
            ("Bùi Tuấn Kiệt", "IELTS", "IELTS 6.5"),
            ("Hoàng Mỹ Linh", "Giao tiếp", "Giao tiếp du lịch"),
            ("Ngô Quang Minh", "IELTS", "IELTS 7.5"),
            ("Phan Thảo Nhi", "Tiếng Anh thiếu nhi", "Cambridge Movers"),
        ]
        S = []
        lp = LearningPathService(db, uow=uow)
        for i, (n, tr, goal) in enumerate(student_specs, 1):
            u = add_user(f"student{i}", n, Role.STUDENT, "Student@123")
            s = Student(
                user_id=u.id,
                student_code=f"HV2026{i:03d}",
                phone=f"0901000{i:03d}",
                roadmap_track=tr,
                placement_score=5 + i % 4 * 0.5,
                target_goal=goal,
            )
            db.add(s)
            db.flush()
            lp.generate(s.id)
            S.append(s)
        db.flush()

        for student_idx, course_idx in _DEMO_COMPLETED_HISTORY:
            lp.set_status(S[student_idx].id, C[course_idx].id, PathStatus.COMPLETED)

        es = EnrollmentService(db, uow=uow)
        gs = GradingService(db, uow=uow)
        ts = TuitionService(db, uow=uow)
        enrolled = []
        for i, (si, ki, disc, due, has_final) in enumerate(_DEMO_ENROLLMENT_PLAN):
            e = es.enroll(K[ki].id, S[si].id, Decimal(disc), due)
            enrolled.append(e)
            attended = min(20, 12 + i % 8)
            recorder_id = K[ki].teacher.user_id
            db.add_all([
                Attendance(
                    enrollment_id=e.id,
                    session_date=date(2026, 9, 1) + timedelta(days=3 * k),
                    status=AttendanceStatus.LATE if k == attended - 1 else AttendanceStatus.PRESENT,
                    recorded_by=recorder_id,
                )
                for k in range(attended)
            ])
            db.flush()
            gs.set_attendance(e.id, attended)
            cat = K[ki].course.category
            if cat == CourseCategory.ACADEMIC_ENGLISH:
                skills = {"listening": round(6.0 + (i % 3) * 0.5, 1), "reading": round(6.5 + (i % 2) * 0.5, 1), "writing": round(5.5 + (i % 3) * 0.5, 1), "speaking": round(6.0 + (i % 3) * 0.5, 1)}
            elif cat == CourseCategory.COMMUNICATION:
                skills = {"listening": round(6.5 + (i % 3) * 0.5, 1), "speaking": round(7.0 + (i % 2) * 0.5, 1), "fluency": round(6.5 + (i % 2) * 0.5, 1)}
            else:
                skills = {"phonics": round(6.5 + (i % 3) * 0.5, 1), "vocabulary": round(7.0 + (i % 2) * 0.5, 1), "speaking": round(7.0 + (i % 2) * 0.5, 1)}
            gs.save_scores(
                e.id,
                6 + i % 3,
                5.5 + i % 4,
                6 + i % 4 if has_final else 0,
                "Chăm chỉ, cần luyện thêm kỹ năng viết." if has_final else "Đang theo dõi tiến độ giữa khóa.",
                skill_scores=skills,
            )
            if i in (0, 3, 8):
                t = e.tuition
                ts.pay(t.id, t.net_amount, "TRANSFER", staff.id, datetime(2026, 11, 3, 10, 0))
            elif i == 4:
                ts.pay(e.tuition.id, 2000000, "CASH", staff.id, datetime(2026, 10, 15, 14, 30))

        # 1 email log mẫu thất bại để giao diện Nhật ký Email có dữ liệu minh họa
        db.add(
            EmailLog(
                student_id=S[6].id,
                enrollment_id=enrolled[7].id,
                recipient="hv.loi@invalid",
                email_type=EmailType.GRADE_REPORT,
                status=EmailStatus.FAILED,
                error_message="SMTP 550: địa chỉ email không tồn tại",
            )
        )
        # 2 bản ghi mẫu ai_interaction_logs phục vụ màn hình Audit AI
        db.add_all([
            AIInteractionLog(
                user_id=staff.id,
                student_id=S[0].id,
                feature=AIFeature.ROADMAP_ADVICE,
                provider="rule-fallback",
                model="httt24-domain-heuristics-v1",
                prompt_summary="Tư vấn lộ trình cho HV2026001 (IELTS, mục tiêu IELTS 6.5)",
                response_text="Học viên đang học Pre-IELTS, nên hoàn tất kỳ thi cuối khóa trước khi chuyển sang giai đoạn IELTS Master.",
                status=AIStatus.FALLBACK,
                latency_ms=4,
            ),
            AIInteractionLog(
                user_id=T[0].user_id,
                student_id=S[2].id,
                feature=AIFeature.GRADE_COMMENT,
                provider="rule-fallback",
                model="httt24-domain-heuristics-v1",
                prompt_summary="Gợi ý nhận xét bảng điểm lớp PRE-K12 cho HV2026003 (total=7.75, Giỏi)",
                response_text="Kết quả tốt (7.75/10), học viên nắm vững kiến thức trọng tâm và nên tăng luyện viết học thuật.",
                status=AIStatus.FALLBACK,
                latency_ms=3,
            ),
        ])
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


def main() -> None:
    ensure_schema_at_alembic_head(engine)
    with SessionLocal() as db:
        inserted = seed(db)
    print(
        "Đã nạp danh mục mẫu (không tạo tài khoản)."
        if inserted
        else "Dữ liệu danh mục đã tồn tại, bỏ qua để tránh trùng lặp."
    )


if __name__ == "__main__":
    main()
