# HTTT24 – Hệ thống Quản lý Trung tâm Tiếng Anh (Tích hợp AI Copilot)

Ứng dụng Web Full-Stack chuẩn **Master Plan v2.0 (SSOT)** đã gia cố bảo mật & vận hành thực tế:
- **Frontend:** ReactJS 18 + Vite (lazy routes + vendor `manualChunks` tách `antd-icons`) + Ant Design 5 + FullCalendar 6 + Recharts + In phiếu thu (`@media print`) + Xuất CSV UTF-8 BOM
- **Backend:** Python FastAPI (**56 đường dẫn / 69 thao tác API**, kiến trúc 3 tầng Router – Service – Repository, Rich Domain + `IUnitOfWork`, Strategy + Factory, `IAIProvider` bất đồng bộ kèm Fallback, JWT `token_version` + Bcrypt, rate limit dùng chung DB, khóa đồng thời `GET_LOCK`/`FOR UPDATE`, atomic email claim `PROCESSING`, logging JSON, RBAC & chống IDOR)
- **Cơ sở dữ liệu:** MySQL 8.0 (**16 bảng nghiệp vụ & AI chuẩn 3NF + 1 bảng kỹ thuật `rate_limit_hits`** + Alembic `0001_initial` -> `0002_production_ops` -> `0003_oop_ai_foundation` -> `0004_concurrency_security` -> `0005_kids_english_category` -> `0006_domain_integrity_checks`)

## Cấu trúc thư mục

```
httt24-english-center/
├── database/
│   ├── schema.sql          # 16 bảng nghiệp vụ/AI 3NF + rate_limit_hits, FK, UNIQUE, CHECK, INDEX
│   └── seed_data.sql       # Chỉ seed danh mục phòng học và khóa học, không tạo tài khoản
├── backend/
│   ├── alembic/            # Migration phiên bản CSDL (0001 -> 0006)
│   ├── app/                # FastAPI (core, domain, models, repositories, services, routers, templates)
│   ├── scripts/
│   │   └── email_worker.py # Worker gửi email hàng chờ atomic claim & thu hồi PENDING/PROCESSING kẹt
│   ├── tests/              # Bộ kiểm thử pytest (56 tests gồm seed safety, MySQL migration & concurrency)
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/                # ReactJS 18 (4 cổng người dùng, lazy routes, in phiếu, CSV & AI helpers)
│   ├── Dockerfile
│   ├── nginx.conf          # Reverse proxy /api, gzip, security headers, cache assets
│   └── vite.config.js      # Manual chunks (react/antd/fullcalendar/recharts)
├── scripts/
│   ├── backup_mysql.ps1    # Backup MySQL hàng ngày + xóa bản cũ (Windows PowerShell)
│   └── backup_mysql.sh     # Backup MySQL hàng ngày + xóa bản cũ (Linux/Bash)
├── docs/
│   ├── diagrams/           # 10 sơ đồ PlantUML (.puml): Use Case, Class, ERD, Sequence, Communication, Activity
│   ├── DAC_TA_CHUC_NANG_NGUOI_DUNG.md  # Đặc tả 6 tác nhân, RBAC/IDOR & 24 Use Cases
│   ├── TAI_LIEU_THIET_KE_UML.md        # Bộ sơ đồ UML Mermaid + liên kết .puml
│   ├── WIREFRAMES.md       # Đặc tả wireframe 4 màn hình trọng tâm
│   └── BAO_CAO_TONG_KET_6_MUC.md
├── .env.docker.example     # Biến môi trường mẫu cho triển khai Docker Production
└── docker-compose.yml
```

## Tài khoản mẫu (chỉ dành cho test/demo)

`python -m app.seed` không tạo tài khoản. Sau khi setup Admin đầu tiên, tài khoản mới được tạo qua giao diện hoặc API.
Tài khoản mẫu chỉ được seed trong môi trường test bằng `seed_demo(db)`, không chạy tự động khi triển khai Docker.

| Vai trò | Tên đăng nhập | Mật khẩu |
|---|---|---|
| Quản trị viên (ADMIN) | `admin` | `Admin@123` |
| Giáo vụ / Kế toán (STAFF) | `staff` | `Staff@123` |
| Giảng viên (TEACHER) | `teacher1` | `Teacher@123` |
| Học viên (STUDENT) | `student1` | `Student@123` |

> **Cảnh báo Production:** Khi `ENV=production`, hệ thống bắt buộc `SECRET_KEY` đủ mạnh (>= 32 ký tự, không trùng khóa/mật khẩu mẫu), mặc định tắt `ALLOW_DEMO_LOGIN=false`, `ALLOW_DEMO_SEED=false`, `EXPOSE_DOCS=false`, `RUN_SEED=false`, `ALLOW_PUBLIC_REGISTER=false`, `ALLOW_INITIAL_ADMIN_SETUP=false` (chỉ bật tạm trong `.env` nếu khởi tạo Admin qua UI trên DB trống), đồng thời cổng MySQL/Backend nên giữ ở `127.0.0.1` phía sau Reverse Proxy HTTPS. `python -m app.seed` yêu cầu DB đã `alembic upgrade head` và không tạo tài khoản mẫu.

## Cách chạy Local (Windows PowerShell)

### 1. Khởi tạo CSDL MySQL 8.0
Tạo database `httt24` rỗng trên MySQL 8.0 (MySQL Workbench / TablePlus / CLI) rồi chạy `alembic upgrade head` (khuyến nghị), hoặc chạy [database/schema.sql](database/schema.sql).

### 2. Backend FastAPI
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # Cấu hình ENV, DATABASE_URL, SECRET_KEY (>=32 ký tự), SMTP_*
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```
- Swagger UI (khi `ENV=development` hoặc `EXPOSE_DOCS=true`): `http://localhost:8000/docs`
- Kiểm tra health DB: `http://localhost:8000/health`
- Worker gửi email độc lập (tùy chọn khi tách tiến trình): `.\.venv\Scripts\python.exe .\scripts\email_worker.py --once` (hoặc bỏ `--once` để polling mỗi 30s)
- Chạy kiểm thử tự động offline (55 pass, skip test MySQL): `.\.venv\Scripts\python.exe -m pytest -v`
- Chạy đầy đủ cả test migration/concurrency trên MySQL 8.0 thật (56 pass): đặt biến môi trường `HTTT24_TEST_MYSQL_URL=mysql+pymysql://...` rồi chạy `pytest -v`

### 3. Frontend ReactJS
```powershell
cd frontend
npm install
npm run dev
```
- Truy cập giao diện dev tại `http://localhost:5173` (build production: `npm run build`).

## Cách chạy bằng Docker Compose (Production-hardened)
```powershell
copy .env.docker.example .env
# Sửa SECRET_KEY (>= 64 ký tự hex), MYSQL_ROOT_PASSWORD, MYSQL_PASSWORD, CORS_ORIGINS, SMTP_*
docker compose --env-file .env up -d --build
```
- Nạp danh mục phòng học và khóa học lần đầu nếu cần: `docker compose exec backend python -m app.seed`
- Sao lưu MySQL định kỳ: `.\scripts\backup_mysql.ps1` (Windows) hoặc `./scripts/backup_mysql.sh` (Linux).
- Giao diện Web (Nginx): `http://localhost:5173` (proxy `/api` -> `backend:8000`).
