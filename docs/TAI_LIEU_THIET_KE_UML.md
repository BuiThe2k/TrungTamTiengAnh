# Tài liệu Thiết kế Hệ thống UML – HTTT24

Tài liệu tổng hợp đầy đủ **6 thành phần phân tích & thiết kế hệ thống** bám sát mã nguồn thực tế (`56` đường dẫn / `69` thao tác API, CSDL `16` bảng nghiệp vụ & AI 3NF + bảng kỹ thuật `rate_limit_hits`, Backend FastAPI OOP/SOLID + AI Copilot DIP, Frontend ReactJS 18). Các sơ đồ được cung cấp song song ở định dạng **Mermaid** (xem trực tiếp trong IDE/GitHub) và **PlantUML** (`.puml` trong `docs/diagrams/`).

---

## 1. Đặc tả Chức năng Người dùng

Chi tiết đầy đủ về 6 tác nhân (`ADMIN`, `STAFF`, `TEACHER`, `STUDENT`, `SMTP Email Server`, `AI Provider`), ma trận phân quyền RBAC, cơ chế chống IDOR và đặc tả từng Use Case (`UC-01` đến `UC-24`) được tách riêng tại:

- [DAC_TA_CHUC_NANG_NGUOI_DUNG.md](DAC_TA_CHUC_NANG_NGUOI_DUNG.md)

---

## 2. Biểu đồ Use Case

- Mã nguồn PlantUML: [01_use_case.puml](diagrams/01_use_case.puml)

```mermaid
flowchart LR
  Admin(["ADMIN - Quản trị viên"])
  Staff(["STAFF - Giáo vụ / Kế toán"])
  Teacher(["TEACHER - Giảng viên"])
  Student(["STUDENT - Học viên"])
  Smtp(["SMTP Email Server"])
  AIExt(["AI Provider - OpenAI / Fallback"])

  subgraph SYS["Hệ thống Quản lý Trung tâm Tiếng Anh (HTTT24)"]
    direction TB
    UC01(["UC-01: Đăng nhập & JWT + Rate limit"])
    UC02(["UC-02: Đổi mật khẩu & Đăng xuất - token_version"])
    UC03(["UC-03: Quản lý Tài khoản & Khóa / Reset MK"])
    UC04(["UC-04: Quản lý Giảng viên"])
    UC05(["UC-05: Quản lý Phòng học"])
    UC06(["UC-06: Quản lý Khóa học & Ngữ cảnh AI"])
    UC07(["UC-07: Quản lý Học viên & Xuất CSV"])
    UC08(["UC-08: Sinh & Theo dõi Lộ trình Idempotent"])
    UC09(["UC-09: Quản lý Lớp học & Sĩ số"])
    UC10(["UC-10: Ghi danh ACID, Hủy & Chuyển lớp"])
    UC11(["UC-11: Xếp lịch chống xung đột & Ngoại lệ"])
    UC12(["UC-12: Thu học phí, Hoàn phí & Hủy phiếu"])
    UC13(["UC-13: In phiếu giao dịch & Xuất CSV"])
    UC14(["UC-14: Điểm danh theo từng buổi"])
    UC15(["UC-15: Chấm điểm đa hình & Mở khóa lộ trình"])
    UC16(["UC-16: Gửi Email Bảng điểm / Nhắc phí 202"])
    UC17(["UC-17: Email Logs, Thu hồi PENDING & Retry"])
    UC18(["UC-18: Dashboard Doanh thu, Phổ điểm & Nợ"])
    UC19(["UC-19: Xem TKB cá nhân - me/timetable"])
    UC20(["UC-20: Xem Lộ trình cá nhân - me/roadmap"])
    UC21(["UC-21: Xem Điểm & Học phí cá nhân"])
    UC22(["UC-22: AI Tư vấn Lộ trình học"])
    UC23(["UC-23: AI Gợi ý Nhận xét & Rủi ro Lớp"])
    UC24(["UC-24: Theo dõi AI Interaction Logs"])
  end

  Admin --> UC01
  Admin --> UC02
  Admin --> UC03
  Admin --> UC04
  Admin --> UC05
  Admin --> UC06
  Admin --> UC18
  Admin --> UC24

  Staff --> UC01
  Staff --> UC02
  Staff --> UC04
  Staff --> UC05
  Staff --> UC07
  Staff --> UC08
  Staff --> UC09
  Staff --> UC10
  Staff --> UC11
  Staff --> UC12
  Staff --> UC13
  Staff --> UC14
  Staff --> UC15
  Staff --> UC16
  Staff --> UC17
  Staff --> UC18
  Staff --> UC22
  Staff --> UC23
  Staff --> UC24

  Teacher --> UC01
  Teacher --> UC02
  Teacher --> UC09
  Teacher --> UC11
  Teacher --> UC14
  Teacher --> UC15
  Teacher --> UC16
  Teacher --> UC23

  Student --> UC01
  Student --> UC02
  Student --> UC19
  Student --> UC20
  Student --> UC21
  Student --> UC22

  UC14 -.->|"«include» Đồng bộ CC"| UC15
  UC17 -.->|"«extend» Retry / Thu hồi"| UC16
  UC16 -.-> Smtp
  UC22 -.-> AIExt
  UC23 -.-> AIExt
```

---

## 3. Biểu đồ Lớp (Class Diagram – OOP & SOLID)

- Mã nguồn PlantUML: [02_class_oop_solid.puml](diagrams/02_class_oop_solid.puml)

```mermaid
classDiagram
  direction LR

  class CreatedAtMixin {
    +int id
    +datetime created_at
  }
  class TimestampMixin {
    +datetime updated_at
  }
  CreatedAtMixin <|-- TimestampMixin

  class User {
    +str username
    +Role role
    +bool is_active
    +int token_version
    +set_active(active) void
    +set_password_hash(hash) void
    +revoke_sessions() void
  }
  class Student {
    +str student_code
    +float placement_score
    +str target_goal
    +str roadmap_track
  }
  class Teacher {
    +str teacher_code
    +str specialization
    +Decimal hourly_rate
  }
  class Room {
    +str room_code
    +int capacity
    +RoomStatus status
    +availability_issues(max_students) tuple
    +ensure_available_for(max_students) void
  }
  class Course {
    +str course_code
    +CourseCategory category
    +str roadmap_track
    +int level_order
    +str target_cefr_or_band
    +str description
  }
  class LearningPath {
    +PathStatus status
    +datetime completed_at
    +transition(status) void
  }
  class SchoolClass {
    +str class_code
    +date start_date
    +date end_date
    +int max_students
    +overlaps_period(other) bool
    +ensure_can_enroll(active_count) void
  }
  class ClassSchedule {
    +int day_of_week
    +time start_time
    +time end_time
    +overlaps_with(other) bool
    +fullcalendar_day() int
  }
  class ScheduleException {
    +date original_date
    +ExceptionType exception_type
    +date new_date
  }
  class Enrollment {
    +int attended_sessions
    +int total_sessions
    +EnrollStatus status
    +mark_dropped() void
    +reactivate(...) void
    +record_attendance_count(n) void
  }
  class Attendance {
    +date session_date
    +AttendanceStatus status
  }
  class Tuition {
    +Decimal total_amount
    +Decimal discount_amount
    +Decimal paid_amount
    +PaymentStatus payment_status
    +net_amount() Decimal
    +remaining_balance() Decimal
    +is_overdue(today) bool
    +apply_payment(amount) void
    +reverse_payment(amount) void
    +forgive_remaining_balance() void
    +reset_for_enrollment(...) void
  }
  class PaymentTransaction {
    +str receipt_code
    +Decimal amount
    +TxType tx_type
    +int void_of_id
    +ensure_voidable() void
  }
  class Grade {
    +float total_score
    +str grade_rank
    +dict skill_scores
    +reset() void
    +apply_scores(...) void
    +recalculate(course, att, total) bool
  }
  class EmailLog {
    +str recipient
    +EmailType email_type
    +EmailStatus status
  }
  class AIInteractionLog {
    +AIFeature feature
    +str provider
    +str model
    +AIStatus status
    +int latency_ms
    +int token_usage
  }
  class RateLimitHit {
    +str bucket_key
    +int hit_at_ms
  }

  TimestampMixin <|-- User
  TimestampMixin <|-- Student
  TimestampMixin <|-- Teacher
  TimestampMixin <|-- Room
  TimestampMixin <|-- Course
  TimestampMixin <|-- LearningPath
  TimestampMixin <|-- SchoolClass
  TimestampMixin <|-- ClassSchedule
  TimestampMixin <|-- ScheduleException
  TimestampMixin <|-- Enrollment
  TimestampMixin <|-- Attendance
  TimestampMixin <|-- Tuition
  TimestampMixin <|-- Grade
  CreatedAtMixin <|-- PaymentTransaction
  CreatedAtMixin <|-- EmailLog
  CreatedAtMixin <|-- AIInteractionLog

  User "1" -- "0..1" Student : user_id
  User "1" -- "0..1" Teacher : user_id
  Enrollment "1" -- "0..1" Tuition
  Enrollment "1" -- "0..1" Grade
  Enrollment "1" -- "0..*" Attendance
  ClassSchedule "1" -- "0..*" ScheduleException
  Tuition "1" -- "0..*" PaymentTransaction

  class IGradingStrategy {
    <<interface>>
    +calculate_total(grade) float
    +classify_rank(total) str
  }
  class GradingStrategyFactory {
    +create(category)$ IGradingStrategy
  }
  IGradingStrategy <|.. AcademicEnglishGrading
  IGradingStrategy <|.. CommunicationGrading
  IGradingStrategy <|.. KidsEnglishGrading
  GradingStrategyFactory ..> IGradingStrategy
  Grade ..> GradingStrategyFactory

  class IUnitOfWork {
    <<interface>>
    +commit() void
    +rollback() void
    +flush() void
  }
  class IReadRepository~T~ {
    <<interface>>
    +get_by_id(id) T
    +list_all() list
  }
  class IAppendOnlyRepository~T~ {
    <<interface>>
    +create(obj) T
  }
  class ICrudRepository~T~ {
    <<interface>>
    +update(obj) T
    +delete(obj) void
  }
  IReadRepository <|-- IAppendOnlyRepository
  IAppendOnlyRepository <|-- ICrudRepository
  IUnitOfWork <|.. SqlAlchemyUnitOfWork

  class INotificationChannel {
    <<interface>>
    +send(to, subject, html) void
  }
  class IAIProvider {
    <<interface>>
    +complete(req) AIResponse
    +stream(req) AsyncIterator
  }
  INotificationChannel <|.. SmtpEmailChannel
  INotificationChannel <|.. ConsoleChannel
  IAIProvider <|.. OpenAICompatibleAIProvider
  IAIProvider <|.. RuleBasedFallbackAIProvider

  NotificationService --> INotificationChannel
  AICopilotService --> IAIProvider
  AICopilotService --> StudentPortalService
  AICopilotService --> IUnitOfWork
  EnrollmentService --> IUnitOfWork
  TuitionService --> IUnitOfWork
  GradingService --> IUnitOfWork
  AttendanceService --> GradingService
  ScheduleConflictService --> IUnitOfWork
```

---

## 4. Biểu đồ Tuần tự (Sequence Diagrams)

### 4.1. Xếp lịch chống xung đột & Ngoại lệ nghỉ / dạy bù
- Mã nguồn PlantUML: [04_sequence_schedule_conflict.puml](diagrams/04_sequence_schedule_conflict.puml)

```mermaid
sequenceDiagram
  autonumber
  actor Staff as "Giáo vụ (STAFF)"
  participant UI as "React FullCalendar"
  participant Router as "Router /schedules"
  participant Svc as "ScheduleConflictService"
  participant Dom as "Room / SchoolClass"
  participant DB as "IUnitOfWork / MySQL"

  Staff->>UI: Chọn lớp, phòng, thứ, khung giờ
  UI->>Router: POST /api/v1/schedules
  Router->>Svc: create(None, class_id, day, start, end, room_id)
  Svc->>DB: classes.get_for_update(class_id) (FOR UPDATE)
  Svc->>DB: schedules.same_day(day) & rooms.get_by_id(room_id)
  Svc->>Dom: room.availability_issues() & overlaps_period()
  alt Phòng bảo trì / sai giờ / thiếu chỗ
    Svc-->>Router: raise DomainError
    Router-->>UI: HTTP 400 Bad Request
  else Trùng phòng hoặc Trùng giảng viên
    Svc-->>Router: raise ConflictError(conflicts[])
    Router-->>UI: HTTP 409 Conflict + ConflictAlertModal
  else Hợp lệ
    Svc->>DB: schedules.create() & uow.commit()
    Router-->>UI: HTTP 201 ScheduleOut
  end
```

### 4.2. Ghi danh ACID, Chuyển lớp, Thu / Hoàn / Hủy học phí
- Mã nguồn PlantUML: [05_sequence_enroll_tuition.puml](diagrams/05_sequence_enroll_tuition.puml)

```mermaid
sequenceDiagram
  autonumber
  actor Staff as "Giáo vụ / Kế toán"
  participant UI as "ClassesPage / TuitionsPage"
  participant Router as "FastAPI Router"
  participant Svc as "EnrollmentService / TuitionService"
  participant Dom as "Enrollment / Tuition"
  participant DB as "IUnitOfWork / MySQL"

  Staff->>UI: Ghi danh mới hoặc Chuyển lớp
  UI->>Router: POST /classes/{id}/enroll hoặc /enrollments/{id}/transfer
  Router->>Svc: enroll(...) / transfer(...)
  Svc->>DB: classes.get_for_update(target_class_id)
  Svc->>Dom: ensure_can_enroll() & mark_dropped() (nếu transfer)
  Svc->>DB: Upsert Enrollment + Tuition + Grade + LearningPath
  Svc->>DB: uow.commit() (lỗi -> uow.rollback())
  Router-->>UI: HTTP 201 / 200 (enrollment_id, tuition_id)

  Staff->>UI: Thu tiền / Hoàn phí / Hủy phiếu thu sai
  UI->>Router: POST /tuitions/{id}/transactions | /refund | /transactions/{tx_id}/void
  Router->>Svc: pay() / refund() / void_transaction()
  Svc->>DB: tuitions.get_for_update(tid) & tx.get_for_update(tx_id)
  Svc->>Dom: apply_payment() hoặc reverse_payment()
  alt Vi phạm số dư hoặc phiếu đã hủy
    Dom-->>Svc: raise DomainError
    Svc->>DB: uow.rollback()
    Router-->>UI: HTTP 400 Bad Request
  else Hợp lệ
    Svc->>DB: tx.create(PaymentTransaction) & uow.commit()
    Router-->>UI: HTTP 201 (receipt_code, tuition)
  end
```

### 4.3. Điểm danh, Chấm điểm đa hình, Mở khóa lộ trình & Email nền 202
- Mã nguồn PlantUML: [06_sequence_grading_email.puml](diagrams/06_sequence_grading_email.puml)

```mermaid
sequenceDiagram
  autonumber
  actor Teacher as "Giảng viên (TEACHER)"
  participant UI as "React Gradebook"
  participant Router as "Router /grades & /notifications"
  participant Svc as "AttendanceService / GradingService"
  participant Dom as "Grade + StrategyFactory"
  participant Notif as "NotificationService"
  participant Mail as "INotificationChannel"
  participant DB as "MySQL 8.0"

  Teacher->>UI: Lưu điểm danh theo buổi học
  UI->>Router: POST /api/v1/classes/{cid}/attendance/bulk
  Router->>Svc: mark_bulk(cid, date, items, user.id)
  Svc->>DB: UPSERT attendances & count PRESENT/LATE
  Svc->>Dom: grade.recalculate(course, attended, total)
  Svc->>DB: uow.commit()
  Router-->>UI: HTTP 200 AttendanceOut[]

  Teacher->>UI: Bấm "Gửi Email Bảng điểm"
  UI->>Router: POST /api/v1/notifications/send-grades
  Router->>Notif: queue_grade_report(eid)
  Notif->>DB: INSERT email_logs (PENDING) & commit()
  Router-->>UI: HTTP 202 QueuedEmailOut
  par Chạy nền (BackgroundTasks / email_worker.py)
    Notif->>Mail: send(to, subject, html)
    alt Thành công
      Notif->>DB: UPDATE email_logs -> SENT
    else Lỗi SMTP
      Notif->>DB: UPDATE email_logs -> FAILED
    end
  end
```

### 4.4. Luồng AI Copilot bất đồng bộ (Rate-limit, Fallback & Audit)
- Mã nguồn PlantUML: [07_sequence_ai_copilot.puml](diagrams/07_sequence_ai_copilot.puml)

```mermaid
sequenceDiagram
  autonumber
  actor User as "Staff / Teacher / Student"
  participant UI as "Roadmap / Grades UI"
  participant Router as "Router /api/v1/ai (Async)"
  participant Lim as "ai_limiter"
  participant AI as "AICopilotService"
  participant Prov as "IAIProvider (OpenAI)"
  participant Fb as "RuleBasedFallbackAIProvider"
  participant DB as "MySQL (ai_interaction_logs)"

  User->>UI: Bấm "Tư vấn AI" / "Gợi ý nhận xét" / "Rủi ro lớp"
  UI->>Router: POST /ai/students/{sid}/roadmap-advice hoặc /grades/{eid}/suggest-comment
  Router->>Router: Kiểm tra RBAC / current_student / assert_can_manage_class
  Router->>AI: await suggest_*()
  AI->>Lim: check("ai:user:{id}")
  alt Vượt giới hạn AI_RATE_LIMIT_MAX
    Lim-->>AI: retry_after > 0
    Router-->>UI: HTTP 429 Too Many Requests + Retry-After
  else Trong hạn mức
    AI->>DB: Tổng hợp ngữ cảnh học vụ (Student, Course, Attendance, Grade)
    AI->>Prov: await complete(AIRequest)
    alt Provider ngoài thành công
      Prov-->>AI: AIResponse (SUCCESS, token_usage)
    else Lỗi mạng / Timeout / Chưa cấu hình Key
      AI->>Fb: await complete(AIRequest)
      Fb-->>AI: AIResponse (FALLBACK)
    end
    AI->>DB: INSERT ai_interaction_logs & uow.commit()
    Router-->>UI: HTTP 200 OK
  end
```

---

## 5. Biểu đồ Tương tác / Giao tiếp (Communication Diagram)

- Mã nguồn PlantUML: [08_communication_interaction.puml](diagrams/08_communication_interaction.puml)

Biểu đồ Tương tác (Giao tiếp giữa các đối tượng qua liên kết thông điệp đánh số phân cấp):

```mermaid
flowchart LR
  subgraph FlowA["Luồng A: Ghi danh & Thu học phí ACID"]
    direction LR
    StaffA[":Staff"] -->|"1: Chọn HV, ưu đãi"| UIA[":ClassesPage"]
    UIA -->|"1.1: POST /classes/{cid}/enroll"| RtrA[":AcademicRouter"]
    RtrA -->|"1.1.1: enroll(cid, sid, disc)"| EnrSvc["svc : EnrollmentService"]
    EnrSvc -->|"1.1.2: ensure_can_enroll()"| ClsObj["cls : SchoolClass"]
    EnrSvc -->|"1.1.3: create/reactivate()"| EnrObj["enr : Enrollment"]
    EnrSvc -->|"1.1.4: create/reset()"| TuitObj["tuit : Tuition"]
    EnrSvc -->|"1.1.5: set_status(IN_PROGRESS)"| PathSvc["pathSvc : LearningPathService"]
    EnrSvc -->|"1.1.6: commit()"| UowA["uow : IUnitOfWork"]
  end

  subgraph FlowB["Luồng B: Điểm danh, Chấm điểm & Email 202"]
    direction LR
    TchB[":Teacher"] -->|"2: Lưu điểm danh & điểm"| UIB[":GradesPage"]
    UIB -->|"2.1: POST /attendance/bulk"| RtrB[":FinanceRouter"]
    RtrB -->|"2.1.1: mark_bulk()"| AttSvc["attSvc : AttendanceService"]
    AttSvc -->|"2.1.2: recalculate_enrollment()"| GrSvc["gradeSvc : GradingService"]
    GrSvc -->|"2.1.2.1: recalculate()"| GrObj["gr : Grade"]
    GrObj -->|"2.1.2.1.1: create(category)"| FacB["factory : GradingStrategyFactory"]
    UIB -->|"2.2: POST /notifications/send-grades"| RtrB
    RtrB -->|"2.2.1: queue_grade_report()"| NotifSvc["notifSvc : NotificationService"]
    NotifSvc -->|"2.2.2: async send()"| MailCh["chan : INotificationChannel"]
  end

  subgraph FlowC["Luồng C: AI Copilot (Rate-limit, DIP & Fallback)"]
    direction LR
    ActC[":Actor"] -->|"3: Yêu cầu Tư vấn / Gợi ý"| UIC[":Roadmap / GradesUI"]
    UIC -->|"3.1: POST /api/v1/ai/..."| RtrC[":AIRouter"]
    RtrC -->|"3.1.1: await suggest_*()"| AISvc["aiSvc : AICopilotService"]
    AISvc -->|"3.1.1.1: check(user_id)"| LimC["limiter : ai_limiter"]
    AISvc -->|"3.1.1.2: await complete()"| ProvC["prov : IAIProvider"]
    AISvc -->|"3.1.1.3: fallback complete()"| FbC["fb : RuleBasedFallback"]
    AISvc -->|"3.1.1.4: create(AIInteractionLog)"| LogC["logs : IAIInteractionLogRepo"]
  end
```

**Bảng trình tự thông điệp phân cấp:**

| Thứ tự | Đối tượng nguồn -> Đối tượng đích | Thông điệp / Ý nghĩa |
|---|---|---|
| `1 -> 1.1.6` | `Staff` -> `ClassesPage` -> `AcademicRouter` -> `EnrollmentService` -> `Domain` / `IUnitOfWork` | Kiểm tra sĩ số trên `SchoolClass`, tạo/kích hoạt `Enrollment` + `Tuition` + `Grade`, mở khóa `LearningPath` và `commit()` nguyên tử. |
| `2 -> 2.1.2.1.1` | `Teacher` -> `GradesPage` -> `FinanceRouter` -> `AttendanceService` -> `GradingService` -> `Grade` -> `GradingStrategyFactory` | Đồng bộ số buổi `PRESENT`/`LATE`, chọn chiến lược đa hình tính điểm tổng kết và mở khóa lộ trình khi đạt điểm chuẩn. |
| `2.2 -> 2.2.2` | `GradesPage` -> `FinanceRouter` -> `NotificationService` -> `INotificationChannel` | Tạo hàng đợi `EmailLog (PENDING)` trả `HTTP 202` ngay, đồng thời đẩy gửi SMTP ở tiến trình nền. |
| `3 -> 3.1.1.4` | `Actor` -> `UI` -> `AIRouter` -> `AICopilotService` -> `ai_limiter` / `IAIProvider` / `Fallback` / `AIInteractionLog` | Kiểm quota theo user, gọi provider AI bất đồng bộ, tự động fallback nếu lỗi và ghi nhật ký audit đầy đủ. |

---

## 6. Biểu đồ Hoạt động (Activity Diagrams)

### 6.1. Quy trình Đăng nhập RBAC, Xếp lịch & Tài chính
- Mã nguồn PlantUML: [09_activity_core_workflows.puml](diagrams/09_activity_core_workflows.puml)

```mermaid
flowchart TD
  Start1((("Bắt đầu"))) --> LoginStep["Nhập username & password"]
  LoginStep --> RateCheck{"Vượt 5 lần sai trong 300s?"}
  RateCheck -->|Có| Err429["Trả HTTP 429 + Retry-After"] --> Stop1((("Kết thúc")))
  RateCheck -->|Không| AuthCheck{"Mật khẩu đúng & is_active = true?"}
  AuthCheck -->|Sai| Err401["Tăng bộ đếm lỗi & Trả 401/403"] --> Stop1
  AuthCheck -->|Đúng| IssueJwt["Cấp JWT (role + token_version)"]
  IssueJwt --> Branch{"Chọn nghiệp vụ STAFF"}

  Branch -->|"Xếp lịch học"| LockCls["Khóa dòng lớp (FOR UPDATE)"]
  LockCls --> RoomChk{"Phòng bảo trì / thiếu chỗ?"}
  RoomChk -->|Có| Err400A["Trả HTTP 400 Bad Request"]
  RoomChk -->|Không| ConfChk{"Trùng phòng hoặc Giảng viên?"}
  ConfChk -->|Có| Err409["Trả HTTP 409 + ConflictAlertModal"]
  ConfChk -->|Không| SaveSched["Lưu ClassSchedule & Hiển thị FullCalendar"]

  Branch -->|"Ghi danh / Thu - Hoàn - Hủy phí"| LockDom["Khóa dòng Class / Tuition (FOR UPDATE)"]
  LockDom --> BizChk{"Hợp lệ quy tắc Domain?"}
  BizChk -->|Không| Rollback["Rollback IUnitOfWork & Trả 400"]
  BizChk -->|Có| CommitTx["Ghi PaymentTransaction bất biến & Commit UoW"]
  CommitTx --> PrintSheet["In phiếu giao dịch (@media print)"]

  Err400A --> Stop1
  Err409 --> Stop1
  SaveSched --> Stop1
  Rollback --> Stop1
  PrintSheet --> Stop1
```

### 6.2. Quy trình Điểm danh, Chấm điểm, Email 202 & AI Copilot
- Mã nguồn PlantUML: [10_activity_grading_ai.puml](diagrams/10_activity_grading_ai.puml)

```mermaid
flowchart TD
  Start2((("Bắt đầu"))) --> AttStep["Điểm danh theo buổi (/attendance/bulk)"]
  AttStep --> SyncAtt["Đếm PRESENT + LATE -> cập nhật attended_sessions"]
  SyncAtt --> InputGrade["Nhập Quiz / GK / CK / skill_scores & Nhận xét"]
  InputGrade --> Calc["Grade.recalculate() qua GradingStrategyFactory"]
  Calc --> PassChk{"total_score >= passing_score & final > 0?"}
  PassChk -->|Đạt| Unlock["LearningPath = COMPLETED & Enrollment = COMPLETED"]
  PassChk -->|Chưa đạt| KeepActive["Giữ trạng thái IN_PROGRESS / ACTIVE"]
  Unlock --> CommitG["Commit CSDL qua IUnitOfWork"]
  KeepActive --> CommitG

  CommitG --> WantEmail{"Có gửi Email bảng điểm?"}
  WantEmail -->|Có| QueueMail["Ghi EmailLog = PENDING & Trả HTTP 202"]
  QueueMail --> ForkBg["Phân luồng song song"]
  ForkBg --> ClaimMail["Claim nguyên tử PENDING -> PROCESSING"]
  ClaimMail --> SmtpRun["BackgroundTasks / email_worker gửi SMTP"]
  ForkBg --> WatchStale["Startup / Thu hồi PENDING & PROCESSING > 10 phút -> FAILED"]
  SmtpRun --> MailOk{"Gửi SMTP thành công?"}
  MailOk -->|Có| MarkSent["EmailLog = SENT"]
  MailOk -->|Lỗi| MarkFail["EmailLog = FAILED (lưu lỗi để Retry)"]

  CommitG --> WantAI{"Có gọi AI Tư vấn / Gợi ý / Rủi ro?"}
  WantEmail -->|Không| WantAI
  WantAI -->|Có| QuotaChk{"Vượt ai_limiter (20 lượt/giờ)?"}
  QuotaChk -->|Có| Err429AI["Trả HTTP 429 Too Many Requests"]
  QuotaChk -->|Không| CallLLM["Thu thập ngữ cảnh & gọi async IAIProvider.complete()"]
  CallLLM --> LLMOk{"Provider ngoài thành công?"}
  LLMOk -->|Có| ResOk["Nhận kết quả AI (status = SUCCESS)"]
  LLMOk -->|Lỗi / Chưa đặt Key| ResFb["Dùng RuleBasedFallbackAIProvider (status = FALLBACK)"]
  ResOk --> LogAI["Ghi ai_interaction_logs & hiển thị trên UI"]
  ResFb --> LogAI

  MarkSent --> Stop2((("Kết thúc")))
  MarkFail --> Stop2
  WatchStale --> Stop2
  Err429AI --> Stop2
  LogAI --> Stop2
  WantAI -->|Không| Stop2
```
