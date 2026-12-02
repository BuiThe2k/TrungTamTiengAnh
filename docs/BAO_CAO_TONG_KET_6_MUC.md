# BÁO CÁO TỔNG KẾT ĐỒ ÁN HTTT24
## Hệ thống Quản lý Trung tâm Tiếng Anh (Tích hợp AI Copilot) – Master Plan v2.0 + Gia cố vận hành thực tế

> Lưu ý hoàn thiện (`WBS-7.1`): Chèn ảnh chụp thực tế sau khi chạy với MySQL 8.0 và Gmail SMTP thật vào các vị trí `[Chèn ảnh ...]`.

---

## 1. Mô tả mục tiêu của đề tài
- **Hiện trạng & 5 điểm nghẽn:** Quản lý lịch dạy thủ công dễ trùng phòng/giảng viên; theo dõi thu học phí nhiều đợt rời rạc dễ sót công nợ quá hạn; tổng hợp điểm theo nhiều loại khóa học không đồng nhất; gửi bảng điểm thủ công mất thời gian và không lưu vết; thiếu thống kê doanh thu/phổ điểm tức thời.
- **Mục tiêu:** Xây dựng Web Full-Stack với Frontend ReactJS 18 (FullCalendar thời khóa biểu, Ant Design Steps lộ trình học tập, Recharts thống kê, in phiếu thu, xuất CSV và trợ lý AI), Backend Python FastAPI chuẩn 3-Tier & OOP/SOLID và CSDL MySQL 8.0 (**16 bảng nghiệp vụ & AI chuẩn 3NF + 1 bảng kỹ thuật `rate_limit_hits`**).
- **Phạm vi triển khai:** Ngoài 13 bảng lõi theo Master Plan v2.0, hệ thống đã mở rộng thêm **điểm danh theo từng buổi học (`attendances`)**, **ngoại lệ đổi/hủy lịch theo ngày có kiểm tra xung đột (`schedule_exceptions`)**, **bảo lưu/hủy/tái kích hoạt sạch/chuyển lớp ghi danh**, **bút toán hoàn tiền/hủy giao dịch học phí bất biến (`REFUND`/`VOID`)**, **nền tảng AI Copilot (`ai_interaction_logs`, `IAIProvider` bất đồng bộ kèm Fallback)** và **rate limiter dùng chung DB (`rate_limit_hits`)**. Thanh toán cổng VNPay/MoMo nằm ở hướng mở rộng tiếp theo.

## 2. Yêu cầu đặc tả người dùng
- **6 tác nhân & 24 Use Cases (`UC-01`–`UC-24`):** Chi tiết phân quyền RBAC, chống IDOR và luồng nghiệp vụ xem tại [DAC_TA_CHUC_NANG_NGUOI_DUNG.md](DAC_TA_CHUC_NANG_NGUOI_DUNG.md).
- **Sơ đồ Use Case & Tài liệu UML tổng hợp:** Xem [TAI_LIEU_THIET_KE_UML.md](TAI_LIEU_THIET_KE_UML.md) và [01_use_case.puml](diagrams/01_use_case.puml). `[Chèn ảnh PNG/SVG xuất từ 01_use_case.puml]`

## 3. Thiết kế layout, kiến trúc & phân tích đề tài
- **Kiến trúc 3 tầng & OOP/SOLID:**
  - *Rich Domain Model:* `Tuition.apply_payment()`, `reverse_payment()`, `forgive_remaining_balance()`, `Enrollment.mark_dropped()`, `Grade.recalculate()`, `SchoolClass.overlaps_period()`, `ClassSchedule.overlaps_with()`, `User.set_active()`, `Room.availability_issues()`.
  - *Mixin Split & Composition:* `CreatedAtMixin` (`payment_transactions`, `email_logs`, `ai_interaction_logs`), `TimestampMixin` (13 bảng còn lại), `User <-> Student / Teacher` quan hệ 1-1.
  - *Strategy + Factory (OCP/LSP):* `IGradingStrategy` với `AcademicEnglishGrading` (`10/20/30/40`), `CommunicationGrading` (`20/20/20/40`), `KidsEnglishGrading` (`20/30/0/50`) qua `GradingStrategyFactory`.
  - *ISP Repository & Unit of Work:* `IUnitOfWork` (`SqlAlchemyUnitOfWork`) + `IReadRepository` -> `IAppendOnlyRepository` -> `ICrudRepository`; Router tách hoàn toàn khỏi SQL qua `AcademicCatalogService`, `StudentPortalService`, `UserAccountService`, `TeacherService`.
  - *DIP Providers:* `INotificationChannel` (`SmtpEmailChannel` / `ConsoleChannel`) và `IAIProvider` (`OpenAICompatibleAIProvider` / `RuleBasedFallbackAIProvider`) tiêm qua `Depends()`; khóa hàng `SELECT ... FOR UPDATE` trên các luồng tranh chấp (thu phí, ghi danh, xếp lịch).
- **CSDL MySQL 8.0 (16 bảng nghiệp vụ/AI 3NF + bảng kỹ thuật `rate_limit_hits`):** [schema.sql](../database/schema.sql), [seed_data.sql](../database/seed_data.sql), Alembic [0001](../backend/alembic/versions/0001_initial_13_tables.py), [0002](../backend/alembic/versions/0002_production_and_operations.py), [0003](../backend/alembic/versions/0003_oop_ai_foundation.py), [0004](../backend/alembic/versions/0004_concurrency_and_security.py), [0005](../backend/alembic/versions/0005_rename_talent_to_kids_english.py) & [0006](../backend/alembic/versions/0006_domain_integrity_checks.py) (CHECK thời lượng khóa học và số buổi điểm danh).
- **Bộ 10 sơ đồ PlantUML & Tài liệu UML Mermaid:** [TAI_LIEU_THIET_KE_UML.md](TAI_LIEU_THIET_KE_UML.md) và [docs/diagrams/](diagrams/) (Use Case, Class OOP/SOLID, ERD 16 bảng, 4 Sequence Diagrams, Communication/Interaction Diagram và 2 Activity Diagrams).
- **Layout 10+ màn hình & Wireframe:** [WIREFRAMES.md](WIREFRAMES.md) + mã nguồn ReactJS [frontend/src/](../frontend/src/).

## 4. Mô tả các chức năng thực hiện
- **11 cụm chức năng lõi (`FR-01`–`FR-11`) & Gia cố thực tế:**
  - Auth JWT (`token_version` hỗ trợ `/auth/logout` & `/auth/change-password`), khởi tạo Admin đầu tiên có khóa đồng thời `GET_LOCK` (`/auth/setup-admin`), tự đăng ký học viên theo policy (`/auth/register`), rate-limit dùng chung DB (`rate_limit_hits`), cấu hình động `/auth/config` ẩn demo trên production, chống IDOR (`/students/me/*`).
  - CRUD Tài khoản (`/users`), Giảng viên (`/teachers`), Học viên & Lộ trình Idempotent (`/students`, `/roadmap/generate`), Phòng/Khóa/Lớp học (`/rooms`, `/courses`, `/classes`) kèm phân trang server-side (`page`, `page_size`, `q`, `X-Total-Count`).
  - Ghi danh ACID (hủy/bảo lưu `/enrollments/{id}/drop`, tái kích hoạt reset sạch điểm/buổi/công nợ, chuyển lớp `/enrollments/{id}/transfer`, chặn giảm `max_students` dưới sĩ số hiện tại).
  - Xếp lịch chống xung đột (`400` cho bảo trì/thiếu chỗ, `409` cho trùng phòng/GV) + ngoại lệ nghỉ/đổi buổi kiểm tra trùng lịch ngày bù (`/schedules/{sid}/exceptions`).
  - Thu học phí đa đợt & quá hạn động + bút toán `REFUND`/`VOID` bất biến (giữ miễn trừ phần còn lại khi hoàn/hủy sau `DROPPED`) + in phiếu thu (`@media print`).
  - Điểm danh từng buổi (`/attendances/bulk` tự đồng bộ `attended_sessions`), bảng điểm đa hình tự mở khóa lộ trình, xuất CSV UTF-8 BOM.
  - Gửi email nền `202` với atomic claim `PENDING -> PROCESSING` chống gửi đúp + thu hồi email kẹt `PENDING`/`PROCESSING` + script worker độc lập (`scripts/email_worker.py`).
  - Dashboard tổng hợp doanh thu/phổ điểm thuần SQL aggregate (`SUM`, `GROUP BY`).

## 5. Sản phẩm đầu ra và hướng triển khai
- **Cấu trúc bàn giao:** `frontend/`, `backend/`, `database/`, `scripts/`, `docs/`, [README.md](../README.md), [docker-compose.yml](../docker-compose.yml), [.env.docker.example](../.env.docker.example).
- **Triển khai Local, Docker & Backup:** Xem [README.md](../README.md); kịch bản sao lưu MySQL tự động tại `scripts/backup_mysql.ps1` và `scripts/backup_mysql.sh`.
- **Hướng mở rộng tiếp theo:** Tích hợp cổng thanh toán VNPay/MoMo Webhook, quét QR điểm danh tại lớp, mở rộng `INotificationChannel` cho Zalo OA / SMS.

## 6. Kết quả đạt được
- **Kiểm thử tự động Backend:** lần chạy hiện tại trong backend container đạt **58 passed, 1 skipped**; test migration/runtime MySQL yêu cầu `HTTT24_TEST_MYSQL_URL` và bị skip nếu không cấu hình biến này. Database MySQL Docker đang ở Alembic `0006_domain_integrity_checks (head)`; hai CHECK mới đã được xác nhận trong schema đang chạy.
- **Đóng gói Frontend & API:** `vite build` chia chunk theo route + vendor (`manualChunks` gồm `antd-icons` riêng) không lỗi; OpenAPI đạt **56 đường dẫn / 69 thao tác API**.
- **Minh chứng thực tế:** Đã dựng và kiểm chứng Docker Compose (`db` MySQL 8.0 healthy, `backend` healthy, `frontend` Nginx); còn bước chụp ảnh giao diện với dữ liệu và gửi thử Gmail SMTP ra hộp thư thật:
  - `[Chèn ảnh kết quả chạy schema.sql / alembic trên MySQL 8.0 & docker compose up]`
  - `[Chèn ảnh giao diện 4 cổng người dùng: Dashboard, FullCalendar, Roadmap Stepper, Cổng HV]`
  - `[Chèn ảnh Email HTML thật nhận được trong hộp thư Gmail]`
