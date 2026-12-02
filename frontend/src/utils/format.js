export const DAY_OPTIONS = [
  { value: 2, label: 'Thứ 2' },
  { value: 3, label: 'Thứ 3' },
  { value: 4, label: 'Thứ 4' },
  { value: 5, label: 'Thứ 5' },
  { value: 6, label: 'Thứ 6' },
  { value: 7, label: 'Thứ 7' },
  { value: 8, label: 'Chủ nhật' },
]

export const DAY_LABEL = Object.fromEntries(DAY_OPTIONS.map((d) => [d.value, d.label]))

export const CATEGORY_META = {
  ACADEMIC_ENGLISH: { label: 'Tiếng Anh Học thuật', color: '#0d6b73', weights: '10% CC / 20% Quiz / 30% GK / 40% CK' },
  COMMUNICATION: { label: 'Giao tiếp Phản xạ', color: '#2f6fb0', weights: '20% CC / 20% Quiz / 20% GK / 40% CK' },
  KIDS_ENGLISH: { label: 'Tiếng Anh thiếu nhi', color: '#b7791f', weights: '20% CC / 30% Hoạt động / 50% Cuối khóa' },
}

export const ROLE_META = {
  ADMIN: { label: 'Quản trị viên', color: 'red' },
  STAFF: { label: 'Giáo vụ / Kế toán', color: 'cyan' },
  TEACHER: { label: 'Giảng viên', color: 'purple' },
  STUDENT: { label: 'Học viên', color: 'green' },
}

export function formatMoney(val) {
  return new Intl.NumberFormat('vi-VN').format(Math.round(Number(val || 0))) + ' đ'
}

export function extractError(err) {
  const data = err?.response?.data
  if (!data) return err?.message || 'Lỗi kết nối máy chủ.'
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.detail)) return data.detail.map((e) => e.msg || JSON.stringify(e)).join('; ')
  return 'Thao tác không hợp lệ.'
}
