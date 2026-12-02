# Đặc tả Wireframe 4 Màn hình Trọng tâm (WBS-1.3)

Tài liệu mô tả bố cục chi tiết 4 màn hình trọng tâm phục vụ thiết kế và đối chiếu Frontend ReactJS (`Ant Design 5 + FullCalendar 6 + Recharts`).

## 1. Dashboard Thống kê (`/dashboard` – ADMIN, STAFF)
```
+-------------------------------------------------------------------------+
| Sidebar | Header: Breadcrumb | Role Tag | Họ tên | Đăng xuất            |
+---------+---------------------------------------------------------------+
|         | [Thực thu tháng] [Công nợ còn] [HV đang học] [Lớp đang mở]    |
| Menu    +---------------------------------------------------------------+
| dọc     | [ Biểu đồ cột Doanh thu 12 tháng ] | [ Biểu đồ tròn Phổ điểm ]|
| theo    |    (Select chọn năm: 2025/2026)  |   (Xuất sắc/Giỏi/Khá...) |
| Role    +------------------------------------+--------------------------+
|         | [ Bảng công nợ quá hạn + Nhắc phí ]| [ Tiến độ lấp đầy lớp ]  |
+---------+---------------------------------------------------------------+
```

## 2. Thời khóa biểu Tương tác FullCalendar (`/timetable`)
```
+-------------------------------------------------------------------------+
| [Lọc Phòng v] [Lọc Giảng viên v] [Lọc Lớp v]         [+ Xếp lịch mới]  |
+-------------------------------------------------------------------------+
|  Thứ 2  |  Thứ 3  |  Thứ 4  |  Thứ 5  |  Thứ 6  |  Thứ 7  |  Chủ nhật   |
|  PRE-K12| IELTS55 | PRE-K12 | IELTS55 | GT-K05  |KIDS-K03 |             |
|  P101   | P201    | P101    | P201    | P102    | P102    |             |
+-------------------------------------------------------------------------+
  -> Click [+ Xếp lịch mới] hoặc click sự kiện -> Modal xếp/sửa/xóa lịch
  -> Trùng phòng/GV -> ConflictAlertModal (HTTP 409) liệt kê từng xung đột
```

## 3. Lộ trình Học tập Stepper (`/students/:id/roadmap` & `/student/roadmap`)
```
+-------------------------------------------------------------------------+
| <- Quay lại   Hồ sơ & Lộ trình: Nguyễn Minh Anh   [Sinh lộ trình tự động]|
+-------------------------------------------------------------------------+
| Mã HV: HV2026001 | Nhánh: IELTS | Đầu vào: 5.5 | Mục tiêu: IELTS 6.5    |
+-------------------------------------------------------------------------+
| ( ) Chặng 1: Tiếng Anh nền tảng ---> (*) Chặng 2: Pre-IELTS             |
|     [Dự kiến]                            [Đang học]                     |
|                                                                         |
| ---> (v) Chặng 3: IELTS Intensive ---> ( ) Chặng 4: IELTS Master        |
|          [Đã hoàn thành]                   [Dự kiến]                    |
+-------------------------------------------------------------------------+
```

## 4. Cổng Học viên (`/student/timetable`, `/roadmap`, `/grades`, `/tuitions`)
- Sidebar chỉ hiển thị đúng 4 mục tự phục vụ, mọi dữ liệu gọi qua `/api/v1/students/me/*` (lấy `student_id` trực tiếp từ JWT để chống IDOR).
- Trang Học phí hiển thị bảng hóa đơn (Tag đỏ `Quá hạn` tính động theo `is_overdue`) kèm nút mở rộng xem lịch sử từng phiếu thu (`receipt_code`, `amount`, `method`, `paid_at`).
