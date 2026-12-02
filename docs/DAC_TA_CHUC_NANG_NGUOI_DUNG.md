# Đặc tả Chức năng Người dùng – Hệ thống Quản lý Trung tâm Tiếng Anh (HTTT24)

**Phiên bản đối chiếu mã nguồn:** FastAPI OpenAPI **56 đường dẫn / 69 thao tác API**, CSDL **16 bảng nghiệp vụ & AI 3NF + bảng kỹ thuật `rate_limit_hits`** (`schema.sql` & Alembic `0001`–`0006`), Frontend ReactJS 18.

---

## 1. Danh sách Tác nhân (Actors)

| Tác nhân | Mã vai trò / Loại | Mô tả trách nhiệm chính |
|---|---|---|
| **Quản trị viên** | `ADMIN` (Con người) | Toàn quyền cấu hình hệ thống: quản lý tài khoản RBAC, khóa/mở khóa người dùng, đặt lại mật khẩu, quản lý danh mục khóa học, giảng viên, phòng học, học vụ, tài chính, email & AI logs. |
| **Giáo vụ / Kế toán** | `STAFF` (Con người) | Vận hành trung tâm hằng ngày: quản lý học viên, sinh lộ trình học tập, mở/cập nhật lớp, ghi danh/chuyển lớp/hủy ghi danh, xếp lịch & ngoại lệ lịch, thu/hoàn/hủy học phí, theo dõi điểm & email/AI logs, xem Dashboard. |
| **Giảng viên** | `TEACHER` (Con người) | Truy cập lớp mình phụ trách (`teacher_id`): xem lịch dạy cá nhân, điểm danh từng buổi, nhập điểm/kỹ năng/nhận xét (có AI gợi ý), gửi email bảng điểm, xem phân tích rủi ro lớp. |
| **Học viên** | `STUDENT` (Con người) | Tự phục vụ qua cổng `/students/me/*` (chống IDOR): xem TKB cá nhân, lộ trình học tập, bảng điểm, lịch sử học phí/phiếu thu và hỏi tư vấn lộ trình AI cho bản thân. |
| **SMTP Email Server** | Tác nhân ngoài | Gửi email HTML bảng điểm (`grade_report.html`) và nhắc học phí (`tuition_reminder.html`) qua `SmtpEmailChannel` (hoặc `ConsoleChannel` khi dev). |
| **AI Provider** | Tác nhân ngoài | Mô hình LLM chuẩn OpenAI Chat Completions qua `OpenAICompatibleAIProvider` (tự fallback sang `RuleBasedFallbackAIProvider` khi chưa gắn API key hoặc gặp lỗi mạng). |

---

## 2. Ma trận Phân quyền RBAC & Quy tắc Chống IDOR

- **Xác thực JWT + `token_version`:** Mỗi JWT chứa `sub` (`user.id`), `role` và `tv` (`user.token_version`). Mọi thao tác khóa tài khoản (`is_active=false`), đặt lại mật khẩu, tự đổi mật khẩu hoặc `/auth/logout` đều tăng `token_version`, làm token cũ lập tức nhận `HTTP 401`.
- **Chống vét mật khẩu, spam đăng ký & chi phí AI:** `SlidingWindowRateLimiter` dùng chung qua DB (`rate_limit_hits`, hỗ trợ proxy `X-Real-IP`/`X-Forwarded-For` khi bật `TRUST_PROXY_HEADERS`) giới hạn `LOGIN_RATE_LIMIT_MAX=5` lần sai / `300s` (`login_limiter`), `AI_RATE_LIMIT_MAX=20` lượt / `3600s` theo user (`ai_limiter`), `10` lượt / `600s` theo IP cho `/auth/register` (`register_limiter`) và `/auth/setup-admin` (`setup_limiter`), trả về `HTTP 429` kèm header `Retry-After`.
- **Chống IDOR (Insecure Direct Object Reference):**
  - `STUDENT` không truyền `student_id` qua URL mà sử dụng `current_student` suy ra trực tiếp từ `user.id` trong JWT (`/students/me/*`, `/ai/me/roadmap-advice`). Mọi truy cập vào `/students/{id}`, `/users`, `/tuitions`, `/classes` đều bị chặn `HTTP 403`.
  - `TEACHER` bị ràng buộc bởi `AcademicCatalogService.assert_can_manage_class()`: chỉ thao tác điểm danh, sổ điểm, gửi email và xem phân tích rủi ro trên lớp có `klass.teacher_id == teacher.id`.

| Nhóm chức năng | `ADMIN` | `STAFF` | `TEACHER` | `STUDENT` |
|---|---|---|---|---|
| Đăng nhập, `/auth/me`, Đổi MK, Đăng xuất | Có | Có | Có | Có |
| CRUD Tài khoản, Khóa/Reset MK (`/users`) | Có | Không | Không | Không |
| CRUD Khóa học (`/courses`) | Có (Xem/Thêm/Sửa/Xóa) | Chỉ Xem | Chỉ Xem | Không |
| Xóa Phòng học (`DELETE /rooms/{id}`) | Có | Không | Không | Không |
| Thêm/Sửa Phòng học, CRUD Giảng viên | Có | Thêm/Sửa Phòng, Xem GV | Chỉ Xem Phòng | Không |
| CRUD Học viên, Sinh lộ trình (`/students`) | Có | Có | Không | Không |
| Quản lý Lớp, Ghi danh, Hủy, Chuyển lớp | Có | Có | Chỉ Xem lớp mình dạy | Không |
| Xếp lịch, Ngoại lệ lịch (`/schedules`) | Có | Xem / Thêm / Sửa / Xóa | Chỉ Xem lịch dạy mình & ngoại lệ | Chỉ Xem `/me/timetable` |
| Thu / Hoàn / Hủy phiếu thu (`/tuitions`) | Có | Có | Không | Chỉ Xem `/me/tuitions` |
| Điểm danh buổi, Chấm điểm (`/classes/.../attendance`, `/grades/...`) | Có | Có | Có (chỉ lớp mình dạy) | Chỉ Xem `/me/grades` |
| Gửi Email bảng điểm & Quản lý Email Logs | Có | Có | Gửi bảng điểm lớp mình | Không |
| Báo cáo Dashboard & Doanh thu (`/reports`) | Có | Có | Không | Không |
| AI Tư vấn lộ trình (`/ai/students/...`, `/ai/me/roadmap-advice`) | Cho học viên | Cho học viên | Không | Cho chính mình (`/ai/me/...`) |
| AI Gợi ý nhận xét & Rủi ro lớp, AI Logs | Có | Có | Gợi ý nhận xét & rủi ro lớp mình | Không |

---

## 3. Đặc tả Chi tiết 24 Chức năng / Use Case (`UC-01` – `UC-24`)

### Nhóm 1. Xác thực & Quản trị Hệ thống

#### `UC-01`: Đăng nhập, Tự đăng ký Học viên & Khởi tạo Admin đầu tiên
- **Tác nhân:** Tất cả 4 vai trò (`ADMIN`, `STAFF`, `TEACHER`, `STUDENT`); Khách/Học viên mới (khi bật `ALLOW_PUBLIC_REGISTER`); Quản trị đầu tiên (khi DB chưa có user và bật `ALLOW_INITIAL_ADMIN_SETUP`).
- **Màn hình / API:** `LoginPage.jsx` · `GET /api/v1/auth/config`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, `POST /api/v1/auth/setup-admin`.
- **Tiền điều kiện:** Trình duyệt tải `/auth/config` để xác định `allow_demo_login`, `needs_setup`, `allow_public_register`, `allow_initial_admin_setup`.
- **Luồng chính:**
  1. Đăng nhập: nhập `username`, `password`; kiểm tra `login_limiter`, `bcrypt.checkpw`, `user.is_active`; cấp JWT chứa `(sub, role, tv=token_version)`.
  2. Tự đăng ký (`/auth/register`): kiểm tra `ALLOW_PUBLIC_REGISTER` + `register_limiter`, tạo `User` (`role=STUDENT`) + hồ sơ `Student` và trả JWT ngay.
  3. Khởi tạo Admin (`/auth/setup-admin`): kiểm tra `ALLOW_INITIAL_ADMIN_SETUP` + `setup_limiter`, khóa đồng thời bằng `GET_LOCK` (MySQL) / `BEGIN IMMEDIATE` (SQLite), chỉ cho phép tạo đúng 1 `ADMIN` khi `count_users() == 0`.
- **Ngoại lệ:** Sai thông tin (`401` + tăng bộ đếm lỗi), tài khoản bị khóa hoặc policy tắt / đã có user (`403`), vượt ngưỡng rate-limit (`429` + header `Retry-After`).

#### `UC-02`: Đổi mật khẩu cá nhân & Đăng xuất
- **Tác nhân:** Tất cả 4 vai trò.
- **Màn hình / API:** `MainLayout.jsx` (nút *Đổi MK* / *Đăng xuất*) · `POST /api/v1/auth/change-password`, `POST /api/v1/auth/logout`.
- **Luồng chính:**
  1. Đổi mật khẩu: xác thực `current_password`, cập nhật `password_hash` mới qua `user.set_password_hash()` (tự tăng `token_version` thu hồi mọi phiên cũ) và trả token mới.
  2. Đăng xuất: gọi `user.revoke_sessions()` tăng `token_version`, xóa token ở `localStorage`.

#### `UC-03`: Quản lý Tài khoản & Khóa/Mở khóa người dùng
- **Tác nhân:** `ADMIN`.
- **Màn hình / API:** `UsersPage.jsx` · `GET / POST /api/v1/users`, `PATCH /api/v1/users/{uid}`.
- **Luồng chính:** Xem danh sách phân trang (`page`, `page_size`, `q`, `role`, `X-Total-Count`); tạo tài khoản mới (kiểm trùng `username`, `email`); khóa/mở khóa mềm qua `is_active` (khóa sẽ tăng `token_version` cắt phiên ngay lập tức) hoặc đặt lại mật khẩu.

#### `UC-04`: Quản lý Hồ sơ Giảng viên
- **Tác nhân:** `ADMIN` (toàn quyền), `STAFF` (chỉ xem/lọc).
- **Màn hình / API:** `TeachersPage.jsx` · `GET / POST /api/v1/teachers`, `PUT /api/v1/teachers/{tid}`.
- **Luồng chính:** Khi `ADMIN` tạo giảng viên mới, `TeacherService` tạo đồng thời bản ghi `User (role=TEACHER)` và `Teacher` (tự sinh mã `GVxxx` nếu để trống) trong 1 giao dịch nguyên tử; kiểm trùng `username`, `email`, `teacher_code`.

#### `UC-05`: Quản lý Phòng học
- **Tác nhân:** `ADMIN`, `STAFF` (tạo/sửa); `TEACHER` (chỉ xem); `ADMIN` (xóa).
- **Màn hình / API:** `RoomsPage.jsx` · `GET / POST / PUT / DELETE /api/v1/rooms`.
- **Ràng buộc nghiệp vụ:** `capacity > 0`, trạng thái `AVAILABLE` hoặc `MAINTENANCE`. Không cho phép xóa phòng đang gán trong `class_schedules` hoặc `classes.default_room_id` (`400`).

#### `UC-06`: Quản lý Khóa học & Khung lộ trình
- **Tác nhân:** `ADMIN` (toàn quyền), `STAFF` / `TEACHER` (chỉ xem).
- **Màn hình / API:** `CoursesPage.jsx` · `GET / POST / PUT / DELETE /api/v1/courses`.
- **Luồng chính:** Cấu hình `course_code`, `category` (`ACADEMIC_ENGLISH`, `COMMUNICATION`, `KIDS_ENGLISH`), `roadmap_track`, `level_order`, `duration_sessions`, `standard_tuition_fee`, `passing_score` và thông tin ngữ cảnh AI (`target_cefr_or_band`, `description`). Chặn xóa khóa học đang có lớp hoặc lộ trình tham chiếu (`400`).

---

### Nhóm 2. Học vụ, Lộ trình & Xếp lịch

#### `UC-07`: Quản lý Hồ sơ Học viên & Xuất CSV
- **Tác nhân:** `ADMIN`, `STAFF`.
- **Màn hình / API:** `StudentsPage.jsx` · `GET / POST / PUT /api/v1/students`.
- **Luồng chính:** Tìm kiếm & lọc phân trang (`q`, `roadmap_track`, `X-Total-Count`); tạo đồng thời `User (STUDENT)` + `Student` (tự sinh mã `HV{năm}{số}`, lưu `placement_score`, `target_goal`, `roadmap_track`); xuất danh sách CSV UTF-8 BOM.

#### `UC-08`: Sinh & Theo dõi Lộ trình Học tập Idempotent
- **Tác nhân:** `ADMIN`, `STAFF`.
- **Màn hình / API:** `StudentRoadmapPage.jsx` (`RoadmapStepper.jsx`) · `POST /api/v1/students/{sid}/roadmap/generate`, `GET /api/v1/students/{sid}/roadmap`.
- **Luồng chính:** `LearningPathService.generate()` lọc các `Course` theo `student.roadmap_track` sắp xếp theo `level_order`, chỉ chèn những chặng chưa tồn tại (`UNIQUE(student_id, course_id)`). Gọi lặp lại không tạo bản ghi trùng (`created_steps = 0`).

#### `UC-09`: Quản lý Lớp học & Bảo vệ Sĩ số
- **Tác nhân:** `ADMIN`, `STAFF` (CRUD); `TEACHER` (chỉ xem lớp mình dạy).
- **Màn hình / API:** `ClassesPage.jsx`, `TeacherClassesPage.jsx` · `GET / POST / PUT /api/v1/classes`.
- **Ràng buộc nghiệp vụ:** Kiểm tra phòng mặc định không bảo trì, `max_students <= room.capacity`, `end_date >= start_date`, và khi cập nhật lớp không cho phép giảm `max_students < active_count` (số học viên đang theo học khác `DROPPED`).

#### `UC-10`: Ghi danh ACID, Hủy ghi danh (`DROPPED`) & Chuyển lớp (`transfer`)
- **Tác nhân:** `ADMIN`, `STAFF`.
- **Màn hình / API:** `ClassesPage.jsx` · `POST /classes/{cid}/enroll`, `POST /enrollments/{eid}/drop`, `POST /enrollments/{eid}/transfer`.
- **Luồng chính:**
  1. **Ghi danh & Tái kích hoạt:** `EnrollmentService.enroll()` khóa dòng lớp (`get_for_update`) và khóa hàng ghi danh hoạt động (`FOR UPDATE`), kiểm tra chưa kết thúc, chưa trùng ghi danh `ACTIVE`/`COMPLETED`, còn chỗ -> tạo mới bộ 3 (`Enrollment`, `Tuition`, `Grade`) hoặc tái kích hoạt ghi danh từng `DROPPED` (reset `attended_sessions = 0`, xóa bản ghi `attendances` cũ, reset `Grade` và reset `Tuition.paid_amount = 0`), rồi chuyển `LearningPath` sang `IN_PROGRESS`.
  2. **Hủy ghi danh (`drop`):** gọi `enrollment.mark_dropped()` đánh dấu `DROPPED`, khóa công nợ phần chưa đóng qua `tuition.forgive_remaining_balance()` và trả lộ trình `IN_PROGRESS` về `PLANNED`.
  3. **Chuyển lớp (`transfer`):** khóa lớp nguồn & lớp đích theo thứ tự ID chống deadlock, hủy ghi danh lớp cũ (`mark_dropped()`), mang toàn bộ `paid_amount` đã đóng sang thành phần đối trừ (`discount_amount`) ở hóa đơn lớp mới.

#### `UC-11`: Xếp lịch chống xung đột & Ngoại lệ nghỉ / dạy bù
- **Tác nhân:** `ADMIN`, `STAFF` (xếp lịch & ngoại lệ); `TEACHER` (xem lịch dạy & ngoại lệ).
- **Màn hình / API:** `TimetablePage.jsx` · `POST /schedules/check-conflict`, `GET /schedules/timetable`, `POST / PUT / DELETE /schedules`, `GET / POST / DELETE /schedules/{sid}/exceptions`.
- **Luồng chính:** `ScheduleConflictService` khóa dòng lớp (`get_for_update`), kiểm tra: (1) `Room.availability_issues()` & giờ hợp lệ (`HTTP 400`), (2) trùng phòng hoặc trùng giảng viên có `SchoolClass.overlaps_period()` và `ClassSchedule.overlaps_with()` (`HTTP 409` trả mảng `conflicts[]`). Khi thêm ngoại lệ `RESCHEDULED` (dạy bù), hệ thống quy đổi `new_date` sang thứ để kiểm tra cả trùng phòng, giảng viên và chính lớp đó với lịch cố định hiệu lực lẫn các lịch bù khác trong cùng ngày (`HTTP 409`).

---

### Nhóm 3. Tài chính, Điểm danh, Bảng điểm & Thông báo

#### `UC-12`: Thu học phí đa đợt, Hoàn phí (`REFUND`) & Hủy phiếu (`VOID`)
- **Tác nhân:** `ADMIN`, `STAFF`.
- **Màn hình / API:** `TuitionsPage.jsx` · `GET /tuitions`, `GET /tuitions/{tid}/transactions`, `POST /tuitions/{tid}/transactions`, `POST /tuitions/{tid}/refund`, `POST /tuitions/transactions/{tx_id}/void`.
- **Luồng chính:** `TuitionService` khóa dòng hóa đơn (`get_for_update`) trước khi gọi `tuition.apply_payment()` (chặn thu thêm nếu đã `DROPPED`; hỗ trợ nhiều đợt `UNPAID -> PARTIAL -> PAID`) hoặc `tuition.reverse_payment()` (tự duy trì `forgive_remaining_balance()` nếu ghi danh đang `DROPPED`). Giao dịch lưu dạng sổ cái bất biến (`PaymentTransaction`: `PAYMENT` mã `PT...`, `REFUND` mã `HT...`, `VOID` mã `HUY...` tham chiếu `void_of_id`). Mỗi phiếu thu gốc chỉ được hủy tối đa 1 lần.

#### `UC-13`: In phiếu giao dịch & Xuất CSV Công nợ / Doanh thu
- **Tác nhân:** `ADMIN`, `STAFF`.
- **Màn hình:** `TuitionsPage.jsx` (Drawer lịch sử phiếu thu + nút *In* `@media print` ẩn khung layout chỉ in `.print-only-sheet`), `DashboardPage.jsx` (*Xuất CSV* doanh thu).

#### `UC-14`: Điểm danh chi tiết theo từng buổi học
- **Tác nhân:** `ADMIN`, `STAFF`, `TEACHER` (lớp mình dạy).
- **Màn hình / API:** `GradesPage.jsx` (tab *Điểm danh theo buổi*) · `GET /classes/{cid}/attendance`, `POST /classes/{cid}/attendance/bulk`, `PATCH /enrollments/{eid}/attendance`.
- **Luồng chính:** Giáo viên chọn `session_date` và trạng thái (`PRESENT`, `LATE`, `EXCUSED`, `ABSENT`) cho từng học viên. `AttendanceService.mark_bulk()` lưu bảng `attendances`, đếm tổng số buổi `PRESENT`/`LATE` để cập nhật `Enrollment.attended_sessions` và gọi tự động tính lại điểm chuyên cần/tổng kết.

#### `UC-15`: Chấm điểm đa hình (Strategy + Factory) & Tự động mở khóa lộ trình
- **Tác nhân:** `ADMIN`, `STAFF`, `TEACHER` (lớp mình dạy).
- **Màn hình / API:** `GradesPage.jsx` · `GET /classes/{cid}/gradebook`, `PUT /grades/{eid}`.
- **Luồng chính:** Nhận `quiz_score`, `midterm_score`, `final_score`, `teacher_comment` và tùy chọn `skill_scores` (JSON các kỹ năng). `Grade.recalculate()` chọn chiến lược qua `GradingStrategyFactory.create(course.category)`:
  - `ACADEMIC_ENGLISH`: `10% CC + 20% Quiz + 30% GK + 40% CK`
  - `COMMUNICATION`: `20% CC + 20% Quiz + 20% GK + 40% CK`
  - `KIDS_ENGLISH`: `20% CC + 30% Quiz + 0% GK + 50% CK`
  Nếu `total_score >= course.passing_score` và `final_score > 0`, hệ thống tự chuyển `Enrollment.status = COMPLETED` và `LearningPath.status = COMPLETED`.

#### `UC-16`: Gửi Email Bảng điểm & Nhắc học phí nền (HTTP 202)
- **Tác nhân:** `ADMIN`, `STAFF`, `TEACHER` (chỉ gửi bảng điểm lớp mình dạy), `SMTP Email Server`.
- **API:** `POST /notifications/send-grades`, `POST /notifications/send-tuition-reminder`.
- **Luồng chính:** Ghi `EmailLog` trạng thái `PENDING`, đẩy tác vụ `_deliver_task` vào `BackgroundTasks` và trả ngay `HTTP 202 QueuedEmailOut` (không chặn request theo độ trễ SMTP). Khi xử lý gửi (`BackgroundTasks` hoặc `email_worker.py`), `NotificationService.claim_and_deliver()` thực hiện atomic claim `PENDING -> PROCESSING` trước khi gửi qua `INotificationChannel` để tránh gửi đúp, sau đó cập nhật `SENT` hoặc `FAILED`.

#### `UC-17`: Theo dõi Email Logs, Thu hồi `PENDING`/`PROCESSING` kẹt & Retry
- **Tác nhân:** `ADMIN`, `STAFF`.
- **Màn hình / API:** `EmailLogsPage.jsx` · `GET /notifications/logs`, `POST /notifications/logs/{lid}/retry`, `POST /notifications/logs/recover-stale`.
- **Luồng chính:** Khi server tắt đột ngột lúc đang gửi nền, startup lifespan, nút *Thu hồi PENDING kẹt* hoặc `scripts/email_worker.py` sẽ chuyển các bản ghi `PENDING`/`PROCESSING` quá 10 phút sang `FAILED` để giáo vụ bấm *Gửi lại* (`HTTP 202`, tự làm mới mốc thời gian tránh bị thu hồi nhầm).

#### `UC-18`: Dashboard Doanh thu, Phổ điểm & Công nợ quá hạn
- **Tác nhân:** `ADMIN`, `STAFF`.
- **Màn hình / API:** `DashboardPage.jsx` · `GET /reports/dashboard-summary`, `GET /reports/revenue-monthly`.
- **Luồng chính:** `ReportService` thực hiện truy vấn SQL tổng hợp trực tiếp (`SUM`, `GROUP BY`, `extract`, bù trừ `PAYMENT` và `REFUND`/`VOID`), hiển thị thực thu tháng hiện tại, tổng công nợ, danh sách hóa đơn quá hạn (kèm nút *Nhắc phí*), tỷ lệ lấp đầy lớp và biểu đồ doanh thu/phổ điểm.

---

### Nhóm 4. Cổng Tự phục vụ Học viên (Chống IDOR)

#### `UC-19`: Xem Thời khóa biểu cá nhân (`/students/me/timetable`)
- **Tác nhân:** `STUDENT`.
- **Luồng chính:** `StudentPortalService.timetable(student.id)` chỉ lấy lịch của các lớp mà học viên đang ghi danh (khác `DROPPED`).

#### `UC-20`: Xem Lộ trình Học tập cá nhân (`/students/me/roadmap`)
- **Tác nhân:** `STUDENT`.
- **Luồng chính:** `StudentPortalService.roadmap(student.id)` hiển thị tiến độ các chặng (`PLANNED`, `IN_PROGRESS`, `COMPLETED`) bằng `RoadmapStepper`.

#### `UC-21`: Xem Bảng điểm & Học phí cá nhân (`/students/me/grades`, `/students/me/tuitions`)
- **Tác nhân:** `STUDENT`.
- **Luồng chính:** Xem điểm thành phần, xếp loại, nhận xét giảng viên, tình trạng công nợ, cảnh báo quá hạn và chi tiết từng phiếu thu/hoàn/hủy của bản thân.

---

### Nhóm 5. Trợ lý AI Copilot (Sẵn sàng LLM & Audit)

#### `UC-22`: AI Tư vấn Lộ trình Học tập
- **Tác nhân:** `ADMIN` / `STAFF` (`POST /ai/students/{sid}/roadmap-advice`), `STUDENT` (`GET /ai/me/roadmap-advice`), `AI Provider`.
- **Tiền điều kiện:** Chưa vượt `ai_limiter` (`20` lượt/giờ/user).
- **Luồng chính:** `AICopilotService.suggest_roadmap()` tổng hợp `placement_score`, `target_goal`, `roadmap_track`, `current_steps` và danh mục `track_courses` (kèm `target_cefr_or_band`, `description`), gọi bất đồng bộ `IAIProvider.complete()`. Nếu `OpenAICompatibleAIProvider` lỗi/timeout hoặc chưa cấu hình `AI_API_KEY`, tự động fallback về `RuleBasedFallbackAIProvider` và lưu vết vào `ai_interaction_logs`.

#### `UC-23`: AI Gợi ý Nhận xét Bảng điểm & Phân tích Rủi ro Lớp học
- **Tác nhân:** `ADMIN`, `STAFF`, `TEACHER` (lớp mình dạy), `AI Provider`.
- **Màn hình / API:** `GradesPage.jsx` · `POST /ai/grades/{eid}/suggest-comment`, `GET /ai/classes/{cid}/risk-summary`.
- **Luồng chính:**
  - *Gợi ý nhận xét:* đọc điểm chuyên cần, Quiz, GK, CK, `skill_scores` (nếu có) -> sinh nhận xét sư phạm để giảng viên chỉnh sửa trước khi lưu.
  - *Rủi ro lớp:* tính điểm rủi ro (`HIGH` / `MEDIUM` / `LOW`) dựa trên số buổi `ABSENT`, điểm thấp hơn `passing_score` và học phí quá hạn -> AI tóm tắt danh sách học viên cần hỗ trợ.

#### `UC-24`: Theo dõi Nhật ký Gọi AI (`AI Logs`)
- **Tác nhân:** `ADMIN`, `STAFF`.
- **API:** `GET /api/v1/ai/logs` (hỗ trợ `feature`, `q`, `page`, `page_size`, `X-Total-Count`).
- **Luồng chính:** Audit toàn bộ lịch sử gọi AI: `provider`, `model`, `status` (`SUCCESS` / `FALLBACK` / `FAILED`), `latency_ms`, `token_usage` và `error_message` (nếu fallback do lỗi LLM).
