from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hashlib
from threading import Lock
import time
import bcrypt
import jwt
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from app.core.config import settings


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    return bcrypt.checkpw(p.encode(), h.encode())


def create_token(user_id: int, role: str, token_version: int = 1) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": str(user_id), "role": role, "tv": token_version, "exp": exp},
        settings.SECRET_KEY,
        algorithm="HS256",
    )


def decode_token(t: str) -> dict:
    return jwt.decode(t, settings.SECRET_KEY, algorithms=["HS256"])


def get_client_ip(request) -> str:
    """Lấy IP client thực tế (chỉ tin cậy header proxy khi bật TRUST_PROXY_HEADERS)."""
    if settings.TRUST_PROXY_HEADERS:
        xri = request.headers.get("x-real-ip")
        if xri and xri.strip():
            return xri.strip()[:64]
        xff = request.headers.get("x-forwarded-for")
        if xff:
            first = xff.split(",")[0].strip()
            if first:
                return first[:64]
    return request.client.host if request.client else "unknown"


class SlidingWindowRateLimiter:
    """Sliding-window rate limiter dùng DB chung (multi-worker/container), fallback RAM khi DB chưa sẵn sàng."""

    def __init__(self, max_hits_fn, window_seconds_fn, namespace: str = "rl"):
        self._hits: dict[str, deque[int]] = defaultdict(deque)
        self._lock = Lock()
        self._max_hits_fn = max_hits_fn
        self._window_seconds_fn = window_seconds_fn
        self._ns = namespace

    def _bucket(self, key: str) -> str:
        raw = f"{self._ns}:{key}"
        if len(raw) <= 180:
            return raw
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
        return f"{self._ns}:h:{digest}"[:180]

    def _use_db(self) -> bool:
        return settings.RATE_LIMIT_BACKEND.lower() == "database"

    def _prune_mem(self, key: str, now_ms: int, window_ms: int) -> deque[int]:
        q = self._hits[key]
        cutoff = now_ms - window_ms
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def _mem_check(self, key: str, now_ms: int, max_hits: int, window_ms: int) -> int:
        q = self._prune_mem(key, now_ms, window_ms)
        if len(q) >= max_hits:
            return max(1, (window_ms - (now_ms - q[0]) + 999) // 1000)
        return 0

    def _acquire_cross_process_lock(self, db, bucket: str) -> str | None:
        dialect = db.bind.dialect.name if db.bind is not None else ""
        if dialect == "mysql":
            lock_name = f"httt24_rl_{hashlib.sha1(bucket.encode()).hexdigest()[:16]}"
            db.execute(text("SELECT GET_LOCK(:name, 5)"), {"name": lock_name})
            return lock_name
        if dialect == "sqlite" and db.bind.pool.__class__.__name__ != "StaticPool":
            db.execute(text("BEGIN IMMEDIATE"))
        return None

    def _release_cross_process_lock(self, db, lock_name: str | None) -> None:
        if lock_name:
            try:
                db.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": lock_name})
            except SQLAlchemyError:
                pass

    def _db_check_or_consume(self, key: str, record: bool) -> int:
        from app.core.database import SessionLocal
        from app.models.entities import RateLimitHit

        max_hits = self._max_hits_fn()
        window_ms = max(1, self._window_seconds_fn()) * 1000
        now_ms = int(time.time() * 1000)
        cutoff_ms = now_ms - window_ms
        bucket = self._bucket(key)

        with self._lock:
            try:
                with SessionLocal() as db:
                    lock_name = self._acquire_cross_process_lock(db, bucket) if record else None
                    try:
                        db.execute(
                            delete(RateLimitHit).where(
                                RateLimitHit.bucket_key == bucket,
                                RateLimitHit.hit_at_ms < cutoff_ms,
                            )
                        )
                        cnt, oldest = db.execute(
                            select(func.count(RateLimitHit.id), func.min(RateLimitHit.hit_at_ms)).where(
                                RateLimitHit.bucket_key == bucket,
                                RateLimitHit.hit_at_ms >= cutoff_ms,
                            )
                        ).one()
                        if int(cnt or 0) >= max_hits and oldest is not None:
                            db.commit()
                            return max(1, (window_ms - (now_ms - int(oldest)) + 999) // 1000)
                        if record:
                            db.add(RateLimitHit(bucket_key=bucket, hit_at_ms=now_ms))
                        db.commit()
                        return 0
                    finally:
                        self._release_cross_process_lock(db, lock_name)
            except SQLAlchemyError:
                retry = self._mem_check(key, now_ms, max_hits, window_ms)
                if retry == 0 and record:
                    self._hits[key].append(now_ms)
                return retry

    def check(self, key: str) -> int:
        if self._use_db():
            return self._db_check_or_consume(key, record=False)
        now_ms = int(time.time() * 1000)
        max_hits = self._max_hits_fn()
        window_ms = max(1, self._window_seconds_fn()) * 1000
        with self._lock:
            return self._mem_check(key, now_ms, max_hits, window_ms)

    def record_hit(self, key: str) -> None:
        now_ms = int(time.time() * 1000)
        window_ms = max(1, self._window_seconds_fn()) * 1000
        if self._use_db():
            from app.core.database import SessionLocal
            from app.models.entities import RateLimitHit

            bucket = self._bucket(key)
            cutoff_ms = now_ms - window_ms
            with self._lock:
                try:
                    with SessionLocal() as db:
                        db.execute(
                            delete(RateLimitHit).where(
                                RateLimitHit.bucket_key == bucket,
                                RateLimitHit.hit_at_ms < cutoff_ms,
                            )
                        )
                        db.add(RateLimitHit(bucket_key=bucket, hit_at_ms=now_ms))
                        db.commit()
                    return
                except SQLAlchemyError:
                    pass
        with self._lock:
            q = self._prune_mem(key, now_ms, window_ms)
            q.append(now_ms)

    def consume(self, key: str) -> int:
        """Kiểm tra và ghi nhận lượt gọi trong 1 thao tác atomic."""
        if self._use_db():
            return self._db_check_or_consume(key, record=True)
        now_ms = int(time.time() * 1000)
        max_hits = self._max_hits_fn()
        window_ms = max(1, self._window_seconds_fn()) * 1000
        with self._lock:
            retry = self._mem_check(key, now_ms, max_hits, window_ms)
            if retry == 0:
                self._hits[key].append(now_ms)
            return retry

    def record_failure(self, key: str) -> None:
        self.record_hit(key)

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)
            if self._use_db():
                try:
                    from app.core.database import SessionLocal
                    from app.models.entities import RateLimitHit

                    with SessionLocal() as db:
                        if key is None:
                            db.execute(delete(RateLimitHit).where(RateLimitHit.bucket_key.like(f"{self._ns}:%")))
                        else:
                            db.execute(delete(RateLimitHit).where(RateLimitHit.bucket_key == self._bucket(key)))
                        db.commit()
                except SQLAlchemyError:
                    pass


login_limiter = SlidingWindowRateLimiter(
    lambda: settings.LOGIN_RATE_LIMIT_MAX,
    lambda: settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
    namespace="login",
)
ai_limiter = SlidingWindowRateLimiter(
    lambda: settings.AI_RATE_LIMIT_MAX,
    lambda: settings.AI_RATE_LIMIT_WINDOW_SECONDS,
    namespace="ai",
)
register_limiter = SlidingWindowRateLimiter(lambda: 10, lambda: 600, namespace="reg")
setup_limiter = SlidingWindowRateLimiter(lambda: 10, lambda: 600, namespace="setup")
