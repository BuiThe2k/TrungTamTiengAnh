from datetime import date
from fastapi import APIRouter, Depends, Response
from app.core.deps import (
    current_student, get_catalog_service, get_enrollment_service, get_learning_path_service,
    get_schedule_service, get_student_portal_service, require_roles,
)
from app.domain.enums import ClassStatus, EnrollStatus, Role
from app.models.entities import ClassSchedule, Enrollment, ScheduleException, SchoolClass, Student, Tuition, User
from app.repositories.sql import paginate_items
from app.schemas import (
    ClassIn, ClassOut, ConflictCheckOut, CourseIn, CourseOut, EnrollIn, EnrollOut, GradeOut, IdOut,
    RoadmapGenerateOut, RoadmapStepOut, RoomIn, RoomOut, ScheduleExceptionIn, ScheduleExceptionOut,
    ScheduleIn, ScheduleOut, StudentIn, StudentOut, TransferEnrollIn,
)
from app.services.catalog_services import AcademicCatalogService, StudentPortalService
from app.services.core_services import EnrollmentService, LearningPathService, ScheduleConflictService

STAFF = (Role.ADMIN, Role.STAFF)
rooms = APIRouter(prefix="/rooms", tags=["Rooms"])
courses = APIRouter(prefix="/courses", tags=["Courses"])
me = APIRouter(prefix="/students/me", tags=["Student self-service (chống IDOR)"])
students = APIRouter(prefix="/students", tags=["Students"], dependencies=[Depends(require_roles(*STAFF))])
classes = APIRouter(prefix="/classes", tags=["Classes"])
enrollments = APIRouter(prefix="/enrollments", tags=["Enrollments"])
schedules = APIRouter(prefix="/schedules", tags=["Schedules"])


def sched_out(s: ClassSchedule) -> dict:
    return {
        "id": s.id,
        "class_id": s.class_id,
        "class_code": s.klass.class_code,
        "course_id": s.klass.course_id,
        "course_name": s.klass.course.name,
        "room_id": s.room_id,
        "room": s.room.room_code,
        "teacher_id": s.klass.teacher_id,
        "teacher": s.klass.teacher.user.full_name,
        "day_of_week": s.day_of_week,
        "fullcalendar_day": s.fullcalendar_day,
        "start_time": s.start_time.strftime("%H:%M"),
        "end_time": s.end_time.strftime("%H:%M"),
        "start_date": s.klass.start_date,
        "end_date": s.klass.end_date,
        "course_category": s.klass.course.category.value,
    }


def exception_out(ex: ScheduleException) -> dict:
    return {
        "id": ex.id,
        "schedule_id": ex.schedule_id,
        "class_code": ex.schedule.klass.class_code,
        "original_date": ex.original_date,
        "exception_type": ex.exception_type.value,
        "new_date": ex.new_date,
        "new_start_time": ex.new_start_time.strftime("%H:%M") if ex.new_start_time else None,
        "new_end_time": ex.new_end_time.strftime("%H:%M") if ex.new_end_time else None,
        "new_room_id": ex.new_room_id,
        "new_room": ex.new_room.room_code if ex.new_room else None,
        "reason": ex.reason,
    }


def class_out(c: SchoolClass, n: int) -> dict:
    return {
        "id": c.id,
        "class_code": c.class_code,
        "course_id": c.course_id,
        "course": c.course.name,
        "course_category": c.course.category.value,
        "teacher_id": c.teacher_id,
        "teacher": c.teacher.user.full_name,
        "default_room_id": c.default_room_id,
        "room": c.room.room_code,
        "start_date": c.start_date,
        "end_date": c.end_date,
        "enrolled": n,
        "max_students": c.max_students,
        "status": c.status.value,
    }


def student_out(s: Student) -> dict:
    return {
        "id": s.id,
        "user_id": s.user_id,
        "student_code": s.student_code,
        "username": s.user.username,
        "full_name": s.user.full_name,
        "email": s.user.email,
        "dob": s.dob,
        "phone": s.phone,
        "parent_phone": s.parent_phone,
        "roadmap_track": s.roadmap_track,
        "placement_score": s.placement_score,
        "target_goal": s.target_goal,
        "status": s.status.value,
    }


def tuition_out(t: Tuition, today=None) -> dict:
    return {
        "id": t.id,
        "enrollment_id": t.enrollment_id,
        "enrollment_status": t.enrollment.status.value,
        "student_id": t.enrollment.student_id,
        "student": t.enrollment.student.user.full_name,
        "class": t.enrollment.klass.class_code,
        "class_code": t.enrollment.klass.class_code,
        "total_amount": float(t.total_amount),
        "discount_amount": float(t.discount_amount or 0),
        "net_amount": float(t.net_amount),
        "paid_amount": float(t.paid_amount),
        "remaining": float(t.remaining_balance),
        "due_date": t.due_date,
        "payment_status": t.payment_status.value,
        "is_overdue": t.enrollment.status != EnrollStatus.DROPPED and t.is_overdue(today or date.today()),
    }


def grade_out(e: Enrollment) -> dict:
    g = e.grade
    return {
        "enrollment_id": e.id,
        "student_id": e.student_id,
        "student_code": e.student.student_code,
        "student": e.student.user.full_name,
        "class_id": e.class_id,
        "class": e.klass.class_code,
        "enrollment_status": e.status.value,
        "course_category": e.klass.course.category.value,
        "passing_score": e.klass.course.passing_score,
        "attended": e.attended_sessions,
        "total_sessions": e.total_sessions,
        "attendance_score": g.attendance_score,
        "quiz_score": g.quiz_score,
        "midterm_score": g.midterm_score,
        "final_score": g.final_score,
        "total_score": g.total_score,
        "grade_rank": g.grade_rank,
        "teacher_comment": g.teacher_comment,
        "skill_scores": g.skill_scores,
    }


# ---- Rooms & Courses
@rooms.get("", dependencies=[Depends(require_roles(Role.ADMIN, Role.STAFF, Role.TEACHER))], response_model=list[RoomOut])
def list_rooms(svc: AcademicCatalogService = Depends(get_catalog_service)):
    return [{"id": r.id, "room_code": r.room_code, "capacity": r.capacity, "status": r.status.value} for r in svc.list_rooms()]


@rooms.post("", status_code=201, dependencies=[Depends(require_roles(*STAFF))], response_model=IdOut)
def create_room(b: RoomIn, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return {"id": svc.create_room(b.model_dump()).id}


@rooms.put("/{rid}", dependencies=[Depends(require_roles(*STAFF))], response_model=IdOut)
def update_room(rid: int, b: RoomIn, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return {"id": svc.update_room(rid, b.model_dump()).id}


@rooms.delete("/{rid}", status_code=204, dependencies=[Depends(require_roles(Role.ADMIN))])
def delete_room(rid: int, svc: AcademicCatalogService = Depends(get_catalog_service)):
    svc.delete_room(rid)


@courses.get("", dependencies=[Depends(require_roles(Role.ADMIN, Role.STAFF, Role.TEACHER))], response_model=list[CourseOut])
def list_courses(svc: AcademicCatalogService = Depends(get_catalog_service)):
    return [
        {
            **{
                k: getattr(c, k)
                for k in (
                    "id", "course_code", "name", "roadmap_track", "level_order",
                    "duration_sessions", "passing_score", "target_cefr_or_band", "description",
                )
            },
            "category": c.category.value,
            "standard_tuition_fee": float(c.standard_tuition_fee),
        }
        for c in svc.list_courses()
    ]


@courses.post("", status_code=201, dependencies=[Depends(require_roles(Role.ADMIN))], response_model=IdOut)
def create_course(b: CourseIn, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return {"id": svc.create_course(b.model_dump()).id}


@courses.put("/{cid}", dependencies=[Depends(require_roles(Role.ADMIN))], response_model=IdOut)
def update_course(cid: int, b: CourseIn, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return {"id": svc.update_course(cid, b.model_dump()).id}


@courses.delete("/{cid}", status_code=204, dependencies=[Depends(require_roles(Role.ADMIN))])
def delete_course(cid: int, svc: AcademicCatalogService = Depends(get_catalog_service)):
    svc.delete_course(cid)


# ---- Student self-service: student_id luôn lấy từ JWT qua StudentPortalService
@me.get("/roadmap", response_model=list[RoadmapStepOut])
def my_roadmap(s: Student = Depends(current_student), portal: StudentPortalService = Depends(get_student_portal_service)):
    return portal.roadmap(s.id)


@me.get("/timetable", response_model=list[ScheduleOut])
def my_timetable(s: Student = Depends(current_student), portal: StudentPortalService = Depends(get_student_portal_service)):
    return [sched_out(x) for x in portal.timetable(s.id)]


@me.get("/grades", response_model=list[GradeOut])
def my_grades(s: Student = Depends(current_student), portal: StudentPortalService = Depends(get_student_portal_service)):
    return [grade_out(e) for e in portal.grades(s.id)]


@me.get("/tuitions")
def my_tuitions(s: Student = Depends(current_student), portal: StudentPortalService = Depends(get_student_portal_service)):
    return [
        {
            **tuition_out(tuition),
            "transactions": [
                {
                    "id": p.id,
                    "receipt_code": p.receipt_code,
                    "amount": float(p.amount),
                    "method": p.method,
                    "tx_type": p.tx_type.value,
                    "void_of_id": p.void_of_id,
                    "note": p.note,
                    "paid_at": p.paid_at,
                }
                for p in txs
            ],
        }
        for tuition, txs in portal.tuitions_with_transactions(s.id)
    ]


# ---- Students & roadmap (ADMIN, STAFF)
@students.get("", response_model=list[StudentOut])
def list_students(
    response: Response,
    q: str | None = None,
    roadmap_track: str | None = None,
    page: int | None = None,
    page_size: int = 20,
    svc: AcademicCatalogService = Depends(get_catalog_service),
):
    rows = svc.list_students(roadmap_track=roadmap_track, q=q)
    paged, total = paginate_items(rows, page, page_size)
    response.headers["X-Total-Count"] = str(total)
    return [student_out(s) for s in paged]


@students.get("/{sid}", response_model=StudentOut)
def get_student(sid: int, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return student_out(svc.get_student(sid))


@students.post("", status_code=201, response_model=StudentOut)
def create_student(b: StudentIn, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return student_out(svc.create_student(b))


@students.put("/{sid}", response_model=StudentOut)
def update_student(sid: int, b: StudentIn, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return student_out(svc.update_student(sid, b))


@students.post("/{sid}/roadmap/generate", response_model=RoadmapGenerateOut)
def gen_roadmap(sid: int, svc: LearningPathService = Depends(get_learning_path_service)):
    created, roadmap = svc.generate_and_commit(sid)
    return {"created_steps": created, "roadmap": roadmap}


@students.get("/{sid}/roadmap", response_model=list[RoadmapStepOut])
def get_roadmap(sid: int, svc: LearningPathService = Depends(get_learning_path_service)):
    return svc.roadmap(sid)


# ---- Classes & Enrollments
@classes.get("", response_model=list[ClassOut])
def list_classes(
    response: Response,
    q: str | None = None,
    status: ClassStatus | None = None,
    page: int | None = None,
    page_size: int = 20,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    svc: AcademicCatalogService = Depends(get_catalog_service),
):
    rows, counts = svc.list_classes(user, status=status, q=q)
    paged, total = paginate_items(rows, page, page_size)
    response.headers["X-Total-Count"] = str(total)
    return [class_out(c, counts.get(c.id, 0)) for c in paged]


@classes.get("/{cid}", response_model=ClassOut)
def get_class(
    cid: int,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    svc: AcademicCatalogService = Depends(get_catalog_service),
):
    c, cnt = svc.get_class(cid, user)
    return class_out(c, cnt)


@classes.post("", status_code=201, dependencies=[Depends(require_roles(*STAFF))], response_model=IdOut)
def create_class(b: ClassIn, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return {"id": svc.create_class(b).id}


@classes.put("/{cid}", dependencies=[Depends(require_roles(*STAFF))], response_model=IdOut)
def update_class(cid: int, b: ClassIn, svc: AcademicCatalogService = Depends(get_catalog_service)):
    return {"id": svc.update_class(cid, b).id}


@classes.post("/{cid}/enroll", status_code=201, dependencies=[Depends(require_roles(*STAFF))], response_model=EnrollOut)
def enroll(cid: int, b: EnrollIn, svc: EnrollmentService = Depends(get_enrollment_service)):
    e = svc.enroll(cid, b.student_id, b.discount_amount, b.due_date)
    return {"enrollment_id": e.id, "tuition_id": e.tuition.id}


@enrollments.post("/{eid}/drop", dependencies=[Depends(require_roles(*STAFF))])
def drop_enrollment(eid: int, svc: EnrollmentService = Depends(get_enrollment_service)):
    e = svc.drop(eid)
    return {"enrollment_id": e.id, "status": e.status.value}


@enrollments.post("/{eid}/transfer", dependencies=[Depends(require_roles(*STAFF))], response_model=EnrollOut)
def transfer_enrollment(eid: int, b: TransferEnrollIn, svc: EnrollmentService = Depends(get_enrollment_service)):
    dest = svc.transfer(eid, b.target_class_id)
    return {"enrollment_id": dest.id, "tuition_id": dest.tuition.id}


# ---- Schedules & Exceptions
@schedules.post("/check-conflict", dependencies=[Depends(require_roles(*STAFF))], response_model=ConflictCheckOut)
def check(b: ScheduleIn, exclude_id: int | None = None, svc: ScheduleConflictService = Depends(get_schedule_service)):
    errs = svc.find_conflicts(b.class_id, b.day_of_week, b.start_time, b.end_time, b.room_id, exclude_id=exclude_id)
    return {"ok": not errs, "conflicts": errs}


@schedules.post("", status_code=201, dependencies=[Depends(require_roles(*STAFF))], response_model=ScheduleOut)
def create_schedule(b: ScheduleIn, svc: ScheduleConflictService = Depends(get_schedule_service)):
    return sched_out(svc.create(None, b.class_id, b.day_of_week, b.start_time, b.end_time, b.room_id))


@schedules.put("/{sid}", dependencies=[Depends(require_roles(*STAFF))], response_model=ScheduleOut)
def update_schedule(sid: int, b: ScheduleIn, svc: ScheduleConflictService = Depends(get_schedule_service)):
    return sched_out(svc.update(None, sid, b.class_id, b.day_of_week, b.start_time, b.end_time, b.room_id))


@schedules.delete("/{sid}", status_code=204, dependencies=[Depends(require_roles(*STAFF))])
def delete_schedule(sid: int, svc: ScheduleConflictService = Depends(get_schedule_service)):
    svc.delete_schedule(sid)


@schedules.get("/{sid}/exceptions", dependencies=[Depends(require_roles(*STAFF, Role.TEACHER))], response_model=list[ScheduleExceptionOut])
def list_schedule_exceptions(sid: int, svc: ScheduleConflictService = Depends(get_schedule_service)):
    return [exception_out(ex) for ex in svc.list_exceptions(sid)]


@schedules.post("/{sid}/exceptions", status_code=201, dependencies=[Depends(require_roles(*STAFF))], response_model=ScheduleExceptionOut)
def add_schedule_exception(sid: int, b: ScheduleExceptionIn, svc: ScheduleConflictService = Depends(get_schedule_service)):
    ex = svc.add_exception(
        None, sid, b.original_date, b.exception_type, b.new_date, b.new_start_time, b.new_end_time, b.new_room_id, b.reason
    )
    return exception_out(ex)


@schedules.delete("/exceptions/{ex_id}", status_code=204, dependencies=[Depends(require_roles(*STAFF))])
def delete_schedule_exception(ex_id: int, svc: ScheduleConflictService = Depends(get_schedule_service)):
    svc.delete_exception(ex_id)


@schedules.get("/timetable", response_model=list[ScheduleOut])
def timetable(
    room_id: int | None = None,
    teacher_id: int | None = None,
    class_id: int | None = None,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    svc: AcademicCatalogService = Depends(get_catalog_service),
):
    return [sched_out(s) for s in svc.list_timetable(user, room_id=room_id, teacher_id=teacher_id, class_id=class_id)]
