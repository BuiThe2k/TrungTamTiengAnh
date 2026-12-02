-- Dữ liệu danh mục mẫu không tạo tài khoản.
-- Tài khoản và dữ liệu cá nhân phải được tạo qua giao diện sau khi setup Admin.
USE httt24;

INSERT INTO rooms (room_code, capacity, status)
SELECT 'P101', 20, 'AVAILABLE'
WHERE NOT EXISTS (SELECT 1 FROM rooms WHERE room_code = 'P101');

INSERT INTO rooms (room_code, capacity, status)
SELECT 'P102', 15, 'AVAILABLE'
WHERE NOT EXISTS (SELECT 1 FROM rooms WHERE room_code = 'P102');

INSERT INTO rooms (room_code, capacity, status)
SELECT 'P201', 30, 'AVAILABLE'
WHERE NOT EXISTS (SELECT 1 FROM rooms WHERE room_code = 'P201');

INSERT INTO rooms (room_code, capacity, status)
SELECT 'P202', 10, 'MAINTENANCE'
WHERE NOT EXISTS (SELECT 1 FROM rooms WHERE room_code = 'P202');

INSERT INTO courses (
  course_code, name, category, roadmap_track, level_order, duration_sessions,
  standard_tuition_fee, passing_score, target_cefr_or_band, description
)
SELECT 'IE-FND', 'Tiếng Anh nền tảng', 'ACADEMIC_ENGLISH', 'IELTS', 1, 20, 4000000, 5.0,
       'A2 / 3.5-4.0', 'Củng cố ngữ pháp, phát âm và từ vựng học thuật cơ bản.'
WHERE NOT EXISTS (SELECT 1 FROM courses WHERE course_code = 'IE-FND');

INSERT INTO courses (
  course_code, name, category, roadmap_track, level_order, duration_sessions,
  standard_tuition_fee, passing_score, target_cefr_or_band, description
)
SELECT 'IE-PRE', 'Pre-IELTS 4.0-5.0', 'ACADEMIC_ENGLISH', 'IELTS', 2, 20, 6000000, 5.0,
       'B1 / 4.0-5.0', 'Làm quen cấu trúc 4 kỹ năng IELTS và chiến lược làm bài.'
WHERE NOT EXISTS (SELECT 1 FROM courses WHERE course_code = 'IE-PRE');

INSERT INTO courses (
  course_code, name, category, roadmap_track, level_order, duration_sessions,
  standard_tuition_fee, passing_score, target_cefr_or_band, description
)
SELECT 'IE-INT', 'IELTS Intensive 5.5-6.5', 'ACADEMIC_ENGLISH', 'IELTS', 3, 20, 9000000, 5.5,
       'B2 / 5.5-6.5', 'Luyện đề chuyên sâu Listening, Reading, Writing và Speaking.'
WHERE NOT EXISTS (SELECT 1 FROM courses WHERE course_code = 'IE-INT');

INSERT INTO courses (
  course_code, name, category, roadmap_track, level_order, duration_sessions,
  standard_tuition_fee, passing_score, target_cefr_or_band, description
)
SELECT 'IE-MST', 'IELTS Master 7.0+', 'ACADEMIC_ENGLISH', 'IELTS', 4, 20, 12000000, 6.0,
       'C1 / 7.0+', 'Tối ưu lập luận Writing Task 2, Speaking Part 3 band 7.0+.'
WHERE NOT EXISTS (SELECT 1 FROM courses WHERE course_code = 'IE-MST');

INSERT INTO courses (
  course_code, name, category, roadmap_track, level_order, duration_sessions,
  standard_tuition_fee, passing_score, target_cefr_or_band, description
)
SELECT 'GT-1', 'Giao tiếp phản xạ', 'COMMUNICATION', 'Giao tiếp', 1, 20, 3500000, 5.0,
       'B1 Giao tiếp', 'Thực hành phản xạ hội thoại, phát âm tự nhiên theo tình huống.'
WHERE NOT EXISTS (SELECT 1 FROM courses WHERE course_code = 'GT-1');

INSERT INTO courses (
  course_code, name, category, roadmap_track, level_order, duration_sessions,
  standard_tuition_fee, passing_score, target_cefr_or_band, description
)
SELECT 'KIDS-1', 'Tiếng Anh thiếu nhi (Starters)', 'KIDS_ENGLISH', 'Tiếng Anh thiếu nhi', 1, 20, 3000000, 5.0,
       'Pre-A1 Starters', 'Phát triển từ vựng, phát âm chuẩn và phản xạ tiếng Anh tự nhiên cho trẻ em.'
WHERE NOT EXISTS (SELECT 1 FROM courses WHERE course_code = 'KIDS-1');
