"""Standalone email notification worker cho HTTT24.

Chạy một lượt (cron/Task Scheduler):
    python scripts/email_worker.py --once

Chạy daemon polling liên tục (mặc định mỗi 30 giây):
    python scripts/email_worker.py --interval 30
"""
from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging import configure_logging
from app.domain.enums import EmailStatus
from app.models.entities import EmailLog
from app.services.notification import NotificationService, default_channel

log = logging.getLogger("httt24.email_worker")
_running = True


def _handle_stop(signum, _frame):
    global _running
    log.info("Nhận tín hiệu dừng worker (%s), sẽ thoát sau lượt hiện tại.", signum)
    _running = False


def run_once(stale_minutes: int = 10, batch_size: int = 50) -> dict[str, int]:
    """Khôi phục email kẹt PENDING quá hạn và gửi hàng chờ PENDING hiện tại."""
    stats = {"recovered": 0, "processed": 0, "skipped": 0, "sent": 0, "failed": 0}
    channel = default_channel()

    with SessionLocal() as db:
        svc = NotificationService(db, channel)
        stats["recovered"] = svc.recover_stale_pending(older_than_minutes=stale_minutes)

        pending_ids = list(
            db.scalars(
                select(EmailLog.id)
                .where(EmailLog.status == EmailStatus.PENDING)
                .order_by(EmailLog.created_at.asc(), EmailLog.id.asc())
                .limit(batch_size)
            )
        )
        for log_id in pending_ids:
            claimed, entry = svc.claim_and_deliver(log_id)
            if not claimed:
                stats["skipped"] += 1
                continue
            stats["processed"] += 1
            if entry and entry.status == EmailStatus.SENT:
                stats["sent"] += 1
            else:
                stats["failed"] += 1

    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="HTTT24 Standalone Email Worker")
    parser.add_argument("--once", action="store_true", help="Chạy đúng 1 lượt rồi thoát")
    parser.add_argument("--interval", type=int, default=30, help="Số giây nghỉ giữa mỗi lượt polling")
    parser.add_argument("--stale-minutes", type=int, default=10, help="Số phút coi PENDING bị treo")
    parser.add_argument("--batch-size", type=int, default=50, help="Số email tối đa xử lý mỗi lượt")
    args = parser.parse_args()

    configure_logging()
    settings.validate_production()

    signal.signal(signal.SIGINT, _handle_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_stop)

    log.info(
        "Email worker khởi động (env=%s, channel=%s, once=%s)",
        settings.ENV,
        type(default_channel()).__name__,
        args.once,
    )

    while _running:
        try:
            stats = run_once(stale_minutes=args.stale_minutes, batch_size=args.batch_size)
            if any(stats.values()):
                log.info("Email worker batch: %s", stats)
        except Exception:
            log.exception("Lỗi trong lượt xử lý email worker")
            if args.once:
                return 1

        if args.once:
            break

        for _ in range(max(1, args.interval)):
            if not _running:
                break
            time.sleep(1)

    log.info("Email worker đã dừng an toàn.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
