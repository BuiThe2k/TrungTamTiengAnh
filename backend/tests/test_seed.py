"""Kiểm thử an toàn cho seed danh mục (CLI/Alembic) và seed_demo (guard, trạng thái DB, atomic rollback)."""
from pathlib import Path
import os
import subprocess
import sys
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base
from app.core.security import hash_password
from app.domain.enums import Role
from app.models.entities import AIInteractionLog, User
from app.seed import _BUSINESS_MODELS, ensure_schema_at_alembic_head, seed, seed_demo
from app.services.core_services import TuitionService

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _sqlite_session_factory(db_path: Path):
    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    return eng, Session


def test_seed_demo_guard_blocks_production_and_disabled_flag(tmp_path, monkeypatch):
    eng, Session = _sqlite_session_factory(tmp_path / "guard.db")
    Base.metadata.create_all(eng)
    try:
        # 1. ENV=production luôn bị chặn, kể cả khi ALLOW_DEMO_SEED / ALLOW_DEMO_LOGIN = True
        monkeypatch.setattr(settings, "ENV", "production")
        monkeypatch.setattr(settings, "ALLOW_DEMO_SEED", True)
        monkeypatch.setattr(settings, "ALLOW_DEMO_LOGIN", True)
        with Session() as db:
            with pytest.raises(RuntimeError, match="production"):
                seed_demo(db)
            assert db.query(User).count() == 0

        # 2. ENV=development nhưng ALLOW_DEMO_SEED=False cũng bị chặn
        monkeypatch.setattr(settings, "ENV", "development")
        monkeypatch.setattr(settings, "ALLOW_DEMO_SEED", False)
        with Session() as db:
            with pytest.raises(RuntimeError, match="ALLOW_DEMO_SEED=false"):
                seed_demo(db)
            assert db.query(User).count() == 0

        # 3. ENV=development với ALLOW_DEMO_SEED=None (tách biệt ALLOW_DEMO_LOGIN=False) được phép seed
        monkeypatch.setattr(settings, "ALLOW_DEMO_SEED", None)
        monkeypatch.setattr(settings, "ALLOW_DEMO_LOGIN", False)
        with Session() as db:
            assert seed_demo(db) is True
            assert db.query(User).count() == 15
    finally:
        eng.dispose()


def test_seed_demo_distinguishes_clean_complete_and_existing_or_partial_db(tmp_path):
    # Case A: DB sạch -> seed_demo() nạp đầy đủ; gọi lại lần 2 -> False
    eng_clean, SessionClean = _sqlite_session_factory(tmp_path / "clean.db")
    Base.metadata.create_all(eng_clean)
    try:
        with SessionClean() as db:
            assert seed_demo(db) is True
            assert seed_demo(db) is False
            # Nếu dữ liệu demo bị khuyết (ví dụ thiếu ai_interaction_logs) -> báo lỗi thay vì âm thầm trả False
            db.query(AIInteractionLog).delete()
            db.commit()
            with pytest.raises(RuntimeError, match="dở dang|dữ liệu"):
                seed_demo(db)
    finally:
        eng_clean.dispose()

    # Case B: DB đã có tài khoản Admin thật (kể cả username là "admin") -> báo lỗi, không trả False âm thầm
    eng_admin, SessionAdmin = _sqlite_session_factory(tmp_path / "real_admin.db")
    Base.metadata.create_all(eng_admin)
    try:
        with SessionAdmin() as db:
            db.add(User(username="admin", email="real-admin@center.vn", password_hash=hash_password("RealPass@123"), full_name="Real Admin", role=Role.ADMIN))
            db.commit()
            with pytest.raises(RuntimeError, match="dữ liệu"):
                seed_demo(db)
    finally:
        eng_admin.dispose()

    # Case C: DB mới chỉ chạy seed() danh mục (rooms/courses) -> báo lỗi, không chèn thêm admin rồi đụng UNIQUE
    eng_cat, SessionCat = _sqlite_session_factory(tmp_path / "catalog_only.db")
    Base.metadata.create_all(eng_cat)
    try:
        with SessionCat() as db:
            assert seed(db) is True
            with pytest.raises(RuntimeError, match="dữ liệu"):
                seed_demo(db)
            assert db.query(User).count() == 0
    finally:
        eng_cat.dispose()


def test_seed_demo_atomic_rollback_on_midway_failure(tmp_path, monkeypatch):
    eng, Session = _sqlite_session_factory(tmp_path / "atomic.db")
    Base.metadata.create_all(eng)
    try:
        def boom_pay(self, *args, **kwargs):
            raise RuntimeError("simulated midway payment failure")

        monkeypatch.setattr(TuitionService, "pay", boom_pay)

        with Session() as db:
            with pytest.raises(RuntimeError, match="simulated midway payment failure"):
                seed_demo(db)

        # Kiểm tra phiên mới: mọi bảng nghiệp vụ đều 0 dòng (không sót admin/classes/students)
        with Session() as verify_db:
            for model in _BUSINESS_MODELS:
                assert verify_db.query(model).count() == 0, f"Bảng {model.__tablename__} bị sót dữ liệu sau rollback!"
    finally:
        eng.dispose()


def test_seed_cli_requires_alembic_head_and_does_not_create_tables(tmp_path, monkeypatch):
    db_file = tmp_path / "cli_alembic.db"
    db_url = f"sqlite:///{db_file}"
    eng = create_engine(db_url, connect_args={"check_same_thread": False})
    try:
        # 1. DB rỗng chưa migrate -> ensure_schema_at_alembic_head báo lỗi & không tự tạo bảng
        with pytest.raises(RuntimeError, match="alembic upgrade head"):
            ensure_schema_at_alembic_head(eng)
        assert inspect(eng).get_table_names() == []

        # Subprocess `python -m app.seed` cũng thất bại rõ ràng và giữ nguyên DB rỗng
        env = dict(os.environ, DATABASE_URL=db_url, ENV="development", SECRET_KEY="test-secret-key-at-least-32-bytes-long")
        res_unmigrated = subprocess.run(
            [sys.executable, "-m", "app.seed"],
            cwd=str(BACKEND_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        assert res_unmigrated.returncode != 0
        assert "alembic upgrade head" in (res_unmigrated.stderr + res_unmigrated.stdout)
        assert inspect(eng).get_table_names() == []

        # 2. DB chỉ mới migrate đến 0004 (chưa lên head) -> vẫn từ chối seed
        monkeypatch.setattr(settings, "DATABASE_URL", db_url)
        cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
        cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
        cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(cfg, "0004_concurrency_security")
        with pytest.raises(RuntimeError, match="chưa khớp Alembic head"):
            ensure_schema_at_alembic_head(eng)

        # 3. DB đã lên Alembic head -> cho phép `python -m app.seed` nạp đúng danh mục (0 users) và idempotent
        command.upgrade(cfg, "head")
        head_rev = ensure_schema_at_alembic_head(eng)
        assert head_rev

        res_ok = subprocess.run(
            [sys.executable, "-m", "app.seed"],
            cwd=str(BACKEND_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        assert res_ok.returncode == 0, res_ok.stderr
        assert "Đã nạp danh mục mẫu" in res_ok.stdout

        res_dup = subprocess.run(
            [sys.executable, "-m", "app.seed"],
            cwd=str(BACKEND_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        assert res_dup.returncode == 0
        assert "đã tồn tại" in res_dup.stdout

        Session = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
        with Session() as db:
            assert db.query(User).count() == 0
            assert len(inspect(eng).get_table_names()) >= 17
    finally:
        eng.dispose()
