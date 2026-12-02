from pydantic import field_validator
from pydantic_settings import BaseSettings

_DEV_DEFAULT_SECRET = "httt24-dev-secret-key-change-in-production-32b"
_UNSAFE_SECRETS = {
    _DEV_DEFAULT_SECRET,
    "httt24-replace-with-random-64-char-secret-key-before-deploy!",
    "replace-with-64-char-random-secret-key-openssl-rand-hex-32",
}
_UNSAFE_DB_SNIPPETS = (
    "change_root_pw_please",
    "change_app_pw_please",
    "replace-with-strong-root-password",
    "replace-with-strong-app-password",
)


class Settings(BaseSettings):
    ENV: str = "development"  # development | production
    DATABASE_URL: str = "mysql+pymysql://root:password@localhost:3306/httt24?charset=utf8mb4"
    SECRET_KEY: str = _DEV_DEFAULT_SECRET
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USE_SSL: bool | None = None
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "no-reply@center.vn"
    SMTP_FROM_NAME: str = "Trung tâm Anh ngữ T&H"
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    ALLOW_DEMO_LOGIN: bool | None = None
    ALLOW_DEMO_SEED: bool | None = None
    EXPOSE_DOCS: bool | None = None
    ALLOW_PUBLIC_REGISTER: bool = True
    ALLOW_INITIAL_ADMIN_SETUP: bool = True
    TRUST_PROXY_HEADERS: bool = False
    RATE_LIMIT_BACKEND: str = "database"  # database | memory
    LOGIN_RATE_LIMIT_MAX: int = 5
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300
    AI_PROVIDER: str = "fallback"  # fallback | openai
    AI_BASE_URL: str = "https://api.openai.com/v1"
    AI_API_KEY: str = ""
    AI_MODEL: str = "gpt-4o-mini"
    AI_TIMEOUT_SECONDS: float = 25.0
    AI_RATE_LIMIT_MAX: int = 20
    AI_RATE_LIMIT_WINDOW_SECONDS: int = 3600
    model_config = {"env_file": ".env", "extra": "ignore"}

    @field_validator("ALLOW_DEMO_LOGIN", "ALLOW_DEMO_SEED", "EXPOSE_DOCS", "SMTP_USE_SSL", mode="before")
    @classmethod
    def _empty_str_to_none(cls, v):
        return None if v == "" else v

    @property
    def is_production(self) -> bool:
        return self.ENV.lower() == "production"

    @property
    def demo_login_enabled(self) -> bool:
        if self.ALLOW_DEMO_LOGIN is not None:
            return self.ALLOW_DEMO_LOGIN
        return not self.is_production

    @property
    def demo_seed_enabled(self) -> bool:
        if self.is_production:
            return False
        if self.ALLOW_DEMO_SEED is not None:
            return self.ALLOW_DEMO_SEED
        return True

    @property
    def docs_enabled(self) -> bool:
        if self.EXPOSE_DOCS is not None:
            return self.EXPOSE_DOCS
        return not self.is_production

    def validate_production(self) -> None:
        if not self.is_production:
            return
        if self.SECRET_KEY in _UNSAFE_SECRETS or len(self.SECRET_KEY.encode()) < 32:
            raise RuntimeError("ENV=production yêu cầu đặt SECRET_KEY ngẫu nhiên dài ít nhất 32 byte trong .env.")
        if any(bad in self.DATABASE_URL for bad in _UNSAFE_DB_SNIPPETS):
            raise RuntimeError("ENV=production không được dùng mật khẩu DATABASE_URL mặc định/ví dụ.")


settings = Settings()
