from fastapi import APIRouter, Depends, HTTPException, Request, Response
from app.core.config import settings
from app.core.deps import (
    get_catalog_service, get_current_user, get_teacher_service, get_uow, get_user_service, require_roles,
)
from app.core.security import (
    create_token, get_client_ip, hash_password, login_limiter, register_limiter, setup_limiter, verify_password,
)
from app.domain.enums import Role
from app.domain.errors import DomainError, PermissionDenied
from app.models.entities import Teacher, User
from app.repositories.interfaces import IUnitOfWork
from app.repositories.sql import paginate_items
from app.schemas import (
    AuthConfigOut, ChangePasswordIn, LoginIn, RegisterIn, SetupAdminIn, StudentIn,
    TeacherIn, TeacherLinkIn, TeacherOut, TokenOut, UserCreate, UserOut, UserPatch,
)
from app.services.catalog_services import AcademicCatalogService, TeacherService, UserAccountService

auth = APIRouter(prefix="/auth", tags=["Auth"])
users = APIRouter(prefix="/users", tags=["Users"], dependencies=[Depends(require_roles(Role.ADMIN))])
teachers = APIRouter(prefix="/teachers", tags=["Teachers"])


def user_out(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "email": u.email,
        "full_name": u.full_name,
        "role": u.role.value,
        "is_active": u.is_active,
    }


def teacher_out(t: Teacher) -> dict:
    return {
        "id": t.id,
        "user_id": t.user_id,
        "teacher_code": t.teacher_code,
        "username": t.user.username,
        "full_name": t.user.full_name,
        "email": t.user.email,
        "specialization": t.specialization,
        "certification": t.certification,
        "hourly_rate": float(t.hourly_rate),
    }


@auth.get("/config", response_model=AuthConfigOut)
def auth_config(svc: UserAccountService = Depends(get_user_service)):
    return {
        "allow_demo_login": settings.demo_login_enabled,
        "env": settings.ENV,
        "needs_setup": settings.ALLOW_INITIAL_ADMIN_SETUP and svc.count_users() == 0,
        "allow_public_register": settings.ALLOW_PUBLIC_REGISTER,
        "allow_initial_admin_setup": settings.ALLOW_INITIAL_ADMIN_SETUP,
    }


@auth.post("/register", status_code=201, response_model=TokenOut)
def register(
    b: RegisterIn,
    request: Request,
    catalog: AcademicCatalogService = Depends(get_catalog_service),
):
    if not settings.ALLOW_PUBLIC_REGISTER:
        raise PermissionDenied("Chức năng tự đăng ký học viên hiện đang tắt theo cấu hình hệ thống.")
    ip = get_client_ip(request)
    key = f"reg:{ip}"
    retry_after = register_limiter.consume(key)
    if retry_after > 0:
        raise HTTPException(
            429,
            f"Đăng ký quá nhanh. Vui lòng thử lại sau {retry_after} giây.",
            headers={"Retry-After": str(retry_after)},
        )
    student = catalog.create_student(
        StudentIn(
            username=b.username,
            email=b.email,
            full_name=b.full_name,
            password=b.password,
            phone=b.phone,
            roadmap_track=b.roadmap_track,
            target_goal=b.target_goal,
        )
    )
    u = student.user
    return {
        "access_token": create_token(u.id, u.role.value, u.token_version),
        "token_type": "bearer",
        "user": user_out(u),
    }


@auth.post("/setup-admin", status_code=201, response_model=TokenOut)
def setup_admin(b: SetupAdminIn, request: Request, svc: UserAccountService = Depends(get_user_service)):
    if not settings.ALLOW_INITIAL_ADMIN_SETUP:
        raise PermissionDenied("Chức năng khởi tạo quản trị ban đầu đã bị tắt theo cấu hình hệ thống.")
    ip = get_client_ip(request)
    retry_after = setup_limiter.consume(f"setup:{ip}")
    if retry_after > 0:
        raise HTTPException(
            429,
            f"Thử khởi tạo quá nhanh. Vui lòng thử lại sau {retry_after} giây.",
            headers={"Retry-After": str(retry_after)},
        )
    u = svc.setup_initial_admin(b.username, b.email, b.full_name, b.password)
    return {
        "access_token": create_token(u.id, u.role.value, u.token_version),
        "token_type": "bearer",
        "user": user_out(u),
    }


@auth.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, svc: UserAccountService = Depends(get_user_service)):
    ip = get_client_ip(request)
    key = f"{ip}:{body.username}"
    retry_after = login_limiter.check(key)
    if retry_after > 0:
        raise HTTPException(
            429,
            f"Đăng nhập sai quá nhiều lần. Vui lòng thử lại sau {retry_after} giây.",
            headers={"Retry-After": str(retry_after)},
        )
    u = svc.users.by_username(body.username)
    if not u or not verify_password(body.password, u.password_hash):
        login_limiter.record_failure(key)
        raise HTTPException(401, "Sai tên đăng nhập hoặc mật khẩu.")
    if not u.is_active:
        login_limiter.record_failure(key)
        raise HTTPException(403, "Tài khoản đã bị khóa.")
    login_limiter.reset(key)
    return {
        "access_token": create_token(u.id, u.role.value, u.token_version),
        "token_type": "bearer",
        "user": user_out(u),
    }


@auth.post("/change-password", response_model=TokenOut)
def change_password(
    b: ChangePasswordIn, u: User = Depends(get_current_user), uow: IUnitOfWork = Depends(get_uow)
):
    if not verify_password(b.current_password, u.password_hash):
        raise DomainError("Mật khẩu hiện tại không đúng.")
    u.set_password_hash(hash_password(b.new_password))
    uow.commit()
    return {
        "access_token": create_token(u.id, u.role.value, u.token_version),
        "token_type": "bearer",
        "user": user_out(u),
    }


@auth.post("/logout")
def logout(u: User = Depends(get_current_user), uow: IUnitOfWork = Depends(get_uow)):
    u.revoke_sessions()
    uow.commit()
    return {"detail": "Đã đăng xuất và thu hồi phiên."}


@auth.get("/me", response_model=UserOut)
def me(u: User = Depends(get_current_user)):
    return user_out(u)


@users.get("", response_model=list[UserOut])
def list_users(
    response: Response,
    role: Role | None = None,
    q: str | None = None,
    page: int | None = None,
    page_size: int = 20,
    svc: UserAccountService = Depends(get_user_service),
):
    rows = svc.list_users(role=role, q=q)
    paged, total = paginate_items(rows, page, page_size)
    response.headers["X-Total-Count"] = str(total)
    return [user_out(u) for u in paged]


@users.post("", status_code=201, response_model=UserOut)
def create_user(b: UserCreate, svc: UserAccountService = Depends(get_user_service)):
    return user_out(svc.create_user(b.username, b.email, b.full_name, b.password, b.role))


@users.patch("/{uid}", response_model=UserOut)
def patch_user(uid: int, b: UserPatch, svc: UserAccountService = Depends(get_user_service)):
    return user_out(svc.patch_user(uid, b.full_name, b.is_active, b.new_password))


@teachers.get("", dependencies=[Depends(require_roles(Role.ADMIN, Role.STAFF))], response_model=list[TeacherOut])
def list_teachers(
    response: Response,
    specialization: str | None = None,
    q: str | None = None,
    page: int | None = None,
    page_size: int = 20,
    svc: TeacherService = Depends(get_teacher_service),
):
    rows = svc.list_teachers(specialization=specialization, q=q)
    paged, total = paginate_items(rows, page, page_size)
    response.headers["X-Total-Count"] = str(total)
    return [teacher_out(t) for t in paged]


@teachers.get("/unlinked-users", dependencies=[Depends(require_roles(Role.ADMIN))], response_model=list[UserOut])
def list_unlinked_teacher_users(svc: TeacherService = Depends(get_teacher_service)):
    return [user_out(u) for u in svc.list_unlinked_teacher_users()]


@teachers.post("/link", status_code=201, dependencies=[Depends(require_roles(Role.ADMIN))], response_model=TeacherOut)
def link_teacher(b: TeacherLinkIn, svc: TeacherService = Depends(get_teacher_service)):
    return teacher_out(svc.link_teacher(b))


@teachers.post("", status_code=201, dependencies=[Depends(require_roles(Role.ADMIN))], response_model=TeacherOut)
def create_teacher(b: TeacherIn, svc: TeacherService = Depends(get_teacher_service)):
    return teacher_out(svc.create_teacher(b))


@teachers.put("/{tid}", dependencies=[Depends(require_roles(Role.ADMIN))], response_model=TeacherOut)
def update_teacher(tid: int, b: TeacherIn, svc: TeacherService = Depends(get_teacher_service)):
    return teacher_out(svc.update_teacher(tid, b))
