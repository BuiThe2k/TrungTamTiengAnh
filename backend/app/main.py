from contextlib import asynccontextmanager
import logging
import time
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.logging import configure_logging
from app.domain.errors import ConflictError, DomainError, NotFoundError, PermissionDenied, RateLimitError
from app.routers import academic, ai, auth_admin, finance_grades
from app.services.notification import NotificationService, default_channel

log = logging.getLogger("http")


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    settings.validate_production()
    try:
        with SessionLocal() as db:
            recovered = NotificationService(db, default_channel()).recover_stale_pending(older_than_minutes=10)
            if recovered:
                log.warning("Recovered %d stale PENDING email logs on startup.", recovered)
    except Exception:
        pass  # Database may not be migrated yet during initial setup/tests
    yield


app = FastAPI(
    title="HTTT24 – Quản lý trung tâm tiếng Anh",
    version="1.1",
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Total-Count"],
)


@app.middleware("http")
async def request_logger(request: Request, call_next):
    t0 = time.perf_counter()
    try:
        resp = await call_next(request)
    except Exception:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        log.exception("Unhandled error on %s %s (%.1fms)", request.method, request.url.path, ms)
        return JSONResponse({"detail": "Lỗi hệ thống nội bộ."}, status_code=500)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    if resp.status_code >= 500:
        log.error("%s %s -> %s (%.1fms)", request.method, request.url.path, resp.status_code, ms)
    else:
        log.info("%s %s -> %s (%.1fms)", request.method, request.url.path, resp.status_code, ms)
    return resp


def _h(code):
    async def handler(_: Request, exc: DomainError):
        body = {"detail": str(exc)}
        headers = None
        if isinstance(exc, ConflictError):
            body["conflicts"] = exc.messages
        elif isinstance(exc, RateLimitError):
            headers = {"Retry-After": str(exc.retry_after)}
        return JSONResponse(body, status_code=code, headers=headers)
    return handler


app.add_exception_handler(DomainError, _h(400))
app.add_exception_handler(NotFoundError, _h(404))
app.add_exception_handler(PermissionDenied, _h(403))
app.add_exception_handler(ConflictError, _h(409))
app.add_exception_handler(RateLimitError, _h(429))

P = "/api/v1"
app.include_router(auth_admin.auth, prefix=P)
app.include_router(auth_admin.users, prefix=P)
app.include_router(auth_admin.teachers, prefix=P)
app.include_router(academic.rooms, prefix=P)
app.include_router(academic.courses, prefix=P)
app.include_router(academic.me, prefix=P)          # đặt trước /students/{id} để "me" không bị bắt làm id
app.include_router(academic.students, prefix=P)
app.include_router(academic.classes, prefix=P)
app.include_router(academic.enrollments, prefix=P)
app.include_router(academic.schedules, prefix=P)
app.include_router(finance_grades.tuitions, prefix=P)
app.include_router(finance_grades.grades, prefix=P)
app.include_router(finance_grades.notif, prefix=P)
app.include_router(finance_grades.reports, prefix=P)
app.include_router(ai.ai_router, prefix=P)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "up"}
    except Exception:
        return JSONResponse({"status": "degraded", "database": "down"}, status_code=503)
