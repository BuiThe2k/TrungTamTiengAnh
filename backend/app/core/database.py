from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.config import settings

_kw = {}
if settings.DATABASE_URL.startswith("sqlite"):
    _kw = {"connect_args": {"check_same_thread": False, "timeout": 30}}
    if ":memory:" in settings.DATABASE_URL or settings.DATABASE_URL.endswith("sqlite://"):
        _kw["poolclass"] = StaticPool
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, **_kw)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
