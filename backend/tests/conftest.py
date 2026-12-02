import os
os.environ["DATABASE_URL"] = "sqlite://"   # phải đặt trước khi import app
import bcrypt
import pytest
from fastapi.testclient import TestClient
from app.core.database import Base, SessionLocal, engine
from app.core.deps import get_ai_provider, get_channel
from app.core.security import ai_limiter, login_limiter, register_limiter, setup_limiter
from app.main import app
from app.seed import seed_demo

_orig_gensalt = bcrypt.gensalt


class MockChannel:
    """Kênh gửi giả: không cần SMTP thật (DIP)."""
    def __init__(self): self.sent, self.fail_for = [], set()
    def send(self, to, subject, html):
        if to in self.fail_for: raise RuntimeError("SMTP 550 mailbox unavailable")
        self.sent.append((to, subject, html))


@pytest.fixture(autouse=True)
def fast_bcrypt_in_tests(monkeypatch):
    """Dùng cost=4 trong test để chạy nhanh mà vẫn dùng đúng Bcrypt thật."""
    monkeypatch.setattr(bcrypt, "gensalt", lambda rounds=12: _orig_gensalt(rounds=4))


@pytest.fixture(autouse=True)
def isolated_test_settings(monkeypatch):
    """Cô lập cấu hình runtime mặc định để pytest không phụ thuộc ENV/ALLOW_DEMO_LOGIN của container."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "ENV", "development")
    monkeypatch.setattr(settings, "ALLOW_DEMO_LOGIN", None)
    monkeypatch.setattr(settings, "ALLOW_DEMO_SEED", None)
    monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTER", True)
    monkeypatch.setattr(settings, "ALLOW_INITIAL_ADMIN_SETUP", True)
    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", False)
    monkeypatch.setattr(settings, "RATE_LIMIT_BACKEND", "database")


@pytest.fixture(autouse=True)
def fresh_db(isolated_test_settings):
    login_limiter.reset()
    ai_limiter.reset()
    register_limiter.reset()
    setup_limiter.reset()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_demo(db)
    yield


@pytest.fixture
def channel():
    ch = MockChannel()
    app.dependency_overrides[get_channel] = lambda: ch
    yield ch
    app.dependency_overrides.clear()


@pytest.fixture
def client(channel):
    return TestClient(app)


@pytest.fixture
def login(client):
    def _(u, p):
        r = client.post("/api/v1/auth/login", json={"username": u, "password": p})
        assert r.status_code == 200, r.text
        return {"Authorization": "Bearer " + r.json()["access_token"]}
    return _
