#!/usr/bin/env bash
# Sao lưu cơ sở dữ liệu MySQL 8.0 cho HTTT24 (Docker Compose hoặc máy chủ trực tiếp) + xoay vòng retention.
# Sử dụng:
#   ./scripts/backup_mysql.sh
#   BACKUP_MODE=direct MYSQL_HOST=127.0.0.1 MYSQL_USER=httt24_app MYSQL_PASSWORD=... ./scripts/backup_mysql.sh
# Khôi phục (Docker):
#   gzip -dc ./backups/httt24_YYYYMMDD_HHMMSS.sql.gz | docker compose exec -T db mysql -u root -p httt24
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

BACKUP_MODE="${BACKUP_MODE:-docker}"
SERVICE_NAME="${SERVICE_NAME:-db}"
MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
MYSQL_PORT="${MYSQL_PORT:-3306}"
MYSQL_DATABASE="${MYSQL_DATABASE:-httt24}"
MYSQL_USER="${MYSQL_USER:-httt24_app}"
DB_PASSWORD="${MYSQL_PASSWORD:-${MYSQL_ROOT_PASSWORD:-}}"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_DIR/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"

if [[ -z "$DB_PASSWORD" ]]; then
  echo "Lỗi: thiếu MYSQL_PASSWORD (hoặc MYSQL_ROOT_PASSWORD)." >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="$BACKUP_DIR/${MYSQL_DATABASE}_${TIMESTAMP}.sql.gz"
TMP_FILE="${OUT_FILE}.tmp"

cleanup() {
  rm -f "$TMP_FILE"
}
trap cleanup EXIT

DUMP_OPTS=(
  --single-transaction
  --routines
  --triggers
  --quick
  --hex-blob
  --default-character-set=utf8mb4
  "-u${MYSQL_USER}"
  "$MYSQL_DATABASE"
)

echo "Bắt đầu backup '$MYSQL_DATABASE' (mode=$BACKUP_MODE) -> $OUT_FILE"

if [[ "$BACKUP_MODE" == "docker" ]]; then
  docker compose exec -T -e "MYSQL_PWD=$DB_PASSWORD" "$SERVICE_NAME" mysqldump "${DUMP_OPTS[@]}" | gzip -9 > "$TMP_FILE"
else
  MYSQL_PWD="$DB_PASSWORD" mysqldump -h "$MYSQL_HOST" -P "$MYSQL_PORT" "${DUMP_OPTS[@]}" | gzip -9 > "$TMP_FILE"
fi

if [[ ! -s "$TMP_FILE" ]]; then
  echo "Lỗi: file backup rỗng." >&2
  exit 1
fi

mv "$TMP_FILE" "$OUT_FILE"
echo "Backup thành công: $OUT_FILE ($(du -h "$OUT_FILE" | cut -f1))"

if [[ "$RETENTION_DAYS" -gt 0 ]]; then
  find "$BACKUP_DIR" -maxdepth 1 -type f -name "${MYSQL_DATABASE}_*.sql.gz" -mtime +"$RETENTION_DAYS" -print -delete || true
fi
