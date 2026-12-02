"""Kiểm thử ghi log lỗi JSON ra file error.log (RotatingFileHandler) không cần bảng DB riêng."""
import json
import logging
from fastapi.testclient import TestClient

from app.core.logging import configure_logging
from app.main import app


def test_configure_logging_writes_only_errors_to_file_and_logs_500(tmp_path):
    root = logging.getLogger()
    old_handlers = root.handlers[:]
    old_level = root.level
    root.handlers.clear()
    try:
        err_file = configure_logging(log_dir=tmp_path)
        test_log = logging.getLogger("http")
        test_log.info("normal info message should stay out of error.log")

        @app.get("/__test_boom_500")
        def _boom():
            raise RuntimeError("simulated unexpected crash")

        client = TestClient(app, raise_server_exceptions=False)
        res = client.get("/__test_boom_500")
        assert res.status_code == 500
        assert res.json() == {"detail": "Lỗi hệ thống nội bộ."}

        for h in root.handlers:
            h.flush()

        lines = [json.loads(line) for line in err_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(lines) == 1
        entry = lines[0]
        assert entry["level"] == "ERROR"
        assert entry["logger"] == "http"
        assert "/__test_boom_500" in entry["msg"]
        assert "RuntimeError: simulated unexpected crash" in entry["exc"]
    finally:
        app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != "/__test_boom_500"]
        for h in root.handlers[:]:
            h.close()
        root.handlers[:] = old_handlers
        root.setLevel(old_level)
