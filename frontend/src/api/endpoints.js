import api from './axiosClient'

const withTotal = (promise) =>
  promise.then((r) => ({
    items: r.data,
    total: Number(r.headers?.['x-total-count'] ?? r.data?.length ?? 0),
  }))

export const authApi = {
  config: () => api.get('/auth/config').then((r) => r.data),
  login: (data) => api.post('/auth/login', data).then((r) => r.data),
  register: (data) => api.post('/auth/register', data).then((r) => r.data),
  setupAdmin: (data) => api.post('/auth/setup-admin', data).then((r) => r.data),
  changePassword: (data) => api.post('/auth/change-password', data).then((r) => r.data),
  logout: () => api.post('/auth/logout').then((r) => r.data),
  me: () => api.get('/auth/me').then((r) => r.data),
}

export const adminApi = {
  listUsers: (role) => api.get('/users', { params: role ? { role } : {} }).then((r) => r.data),
  listUsersPaged: (params) => withTotal(api.get('/users', { params })),
  createUser: (data) => api.post('/users', data).then((r) => r.data),
  patchUser: (id, data) => api.patch(`/users/${id}`, data).then((r) => r.data),
  listTeachers: () => api.get('/teachers').then((r) => r.data),
  listTeachersPaged: (params) => withTotal(api.get('/teachers', { params })),
  listUnlinkedTeacherUsers: () => api.get('/teachers/unlinked-users').then((r) => r.data),
  linkTeacher: (data) => api.post('/teachers/link', data).then((r) => r.data),
  createTeacher: (data) => api.post('/teachers', data).then((r) => r.data),
  updateTeacher: (id, data) => api.put(`/teachers/${id}`, data).then((r) => r.data),
}

export const academicApi = {
  listRooms: () => api.get('/rooms').then((r) => r.data),
  createRoom: (data) => api.post('/rooms', data).then((r) => r.data),
  updateRoom: (id, data) => api.put(`/rooms/${id}`, data).then((r) => r.data),
  deleteRoom: (id) => api.delete(`/rooms/${id}`),

  listCourses: () => api.get('/courses').then((r) => r.data),
  createCourse: (data) => api.post('/courses', data).then((r) => r.data),
  updateCourse: (id, data) => api.put(`/courses/${id}`, data).then((r) => r.data),
  deleteCourse: (id) => api.delete(`/courses/${id}`),

  listStudents: () => api.get('/students').then((r) => r.data),
  listStudentsPaged: (params) => withTotal(api.get('/students', { params })),
  getStudent: (id) => api.get(`/students/${id}`).then((r) => r.data),
  createStudent: (data) => api.post('/students', data).then((r) => r.data),
  updateStudent: (id, data) => api.put(`/students/${id}`, data).then((r) => r.data),
  getRoadmap: (id) => api.get(`/students/${id}/roadmap`).then((r) => r.data),
  generateRoadmap: (id) => api.post(`/students/${id}/roadmap/generate`).then((r) => r.data),

  listClasses: () => api.get('/classes').then((r) => r.data),
  listClassesPaged: (params) => withTotal(api.get('/classes', { params })),
  getClass: (id) => api.get(`/classes/${id}`).then((r) => r.data),
  createClass: (data) => api.post('/classes', data).then((r) => r.data),
  updateClass: (id, data) => api.put(`/classes/${id}`, data).then((r) => r.data),
  enrollStudent: (classId, data) => api.post(`/classes/${classId}/enroll`, data).then((r) => r.data),
  dropEnrollment: (eid) => api.post(`/enrollments/${eid}/drop`).then((r) => r.data),
  transferEnrollment: (eid, targetClassId) =>
    api.post(`/enrollments/${eid}/transfer`, { target_class_id: targetClassId }).then((r) => r.data),

  getTimetable: (params) => api.get('/schedules/timetable', { params }).then((r) => r.data),
  checkConflict: (data, excludeId) =>
    api.post('/schedules/check-conflict', data, { params: excludeId ? { exclude_id: excludeId } : {} }).then((r) => r.data),
  createSchedule: (data) => api.post('/schedules', data).then((r) => r.data),
  updateSchedule: (id, data) => api.put(`/schedules/${id}`, data).then((r) => r.data),
  deleteSchedule: (id) => api.delete(`/schedules/${id}`),
  listScheduleExceptions: (sid) => api.get(`/schedules/${sid}/exceptions`).then((r) => r.data),
  addScheduleException: (sid, data) => api.post(`/schedules/${sid}/exceptions`, data).then((r) => r.data),
  deleteScheduleException: (exId) => api.delete(`/schedules/exceptions/${exId}`),

  myRoadmap: () => api.get('/students/me/roadmap').then((r) => r.data),
  myTimetable: () => api.get('/students/me/timetable').then((r) => r.data),
  myGrades: () => api.get('/students/me/grades').then((r) => r.data),
  myTuitions: () => api.get('/students/me/tuitions').then((r) => r.data),
}

export const financeApi = {
  listTuitions: () => api.get('/tuitions').then((r) => r.data),
  listTuitionsPaged: (params) => withTotal(api.get('/tuitions', { params })),
  listTransactions: (tid) => api.get(`/tuitions/${tid}/transactions`).then((r) => r.data),
  payTuition: (tid, data) => api.post(`/tuitions/${tid}/transactions`, data).then((r) => r.data),
  refundTuition: (tid, data) => api.post(`/tuitions/${tid}/refund`, data).then((r) => r.data),
  voidTransaction: (txId, note) => api.post(`/tuitions/transactions/${txId}/void`, { note }).then((r) => r.data),

  getGradebook: (classId) => api.get(`/classes/${classId}/gradebook`).then((r) => r.data),
  updateAttendance: (eid, data) => api.patch(`/enrollments/${eid}/attendance`, data).then((r) => r.data),
  getClassAttendance: (classId, sessionDate) =>
    api.get(`/classes/${classId}/attendance`, { params: { session_date: sessionDate } }).then((r) => r.data),
  markClassAttendance: (classId, data) => api.post(`/classes/${classId}/attendance/bulk`, data).then((r) => r.data),
  updateGrade: (eid, data) => api.put(`/grades/${eid}`, data).then((r) => r.data),

  sendGrades: (data) => api.post('/notifications/send-grades', data).then((r) => r.data),
  sendTuitionReminder: (tuitionId) =>
    api.post('/notifications/send-tuition-reminder', { tuition_id: tuitionId }).then((r) => r.data),
  listEmailLogs: () => api.get('/notifications/logs').then((r) => r.data),
  listEmailLogsPaged: (params) => withTotal(api.get('/notifications/logs', { params })),
  retryEmail: (logId) => api.post(`/notifications/logs/${logId}/retry`).then((r) => r.data),
  recoverStaleEmails: () => api.post('/notifications/logs/recover-stale').then((r) => r.data),

  dashboardSummary: () => api.get('/reports/dashboard-summary').then((r) => r.data),
  revenueMonthly: (year) => api.get('/reports/revenue-monthly', { params: { year } }).then((r) => r.data),
}

export const aiApi = {
  roadmapAdvice: (studentId, focusNote) =>
    api.post(`/ai/students/${studentId}/roadmap-advice`, { focus_note: focusNote || null }, { timeout: 30000 }).then((r) => r.data),
  myRoadmapAdvice: () => api.get('/ai/me/roadmap-advice', { timeout: 30000 }).then((r) => r.data),
  suggestGradeComment: (enrollmentId, tone = 'constructive') =>
    api.post(`/ai/grades/${enrollmentId}/suggest-comment`, { tone }, { timeout: 30000 }).then((r) => r.data),
  classRiskSummary: (classId) =>
    api.get(`/ai/classes/${classId}/risk-summary`, { timeout: 30000 }).then((r) => r.data),
  listLogsPaged: (params) => withTotal(api.get('/ai/logs', { params })),
}
