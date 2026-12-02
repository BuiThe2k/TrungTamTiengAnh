import { ConfigProvider, Spin } from 'antd'
import viVN from 'antd/locale/vi_VN'
import { Suspense, lazy } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import ProtectedRoute from './components/ProtectedRoute'
import { AuthProvider, defaultRouteForRole, useAuth } from './context/AuthContext'
import MainLayout from './layouts/MainLayout'
import LoginPage from './pages/auth/LoginPage'

const ClassesPage = lazy(() => import('./pages/classes/ClassesPage'))
const CoursesPage = lazy(() => import('./pages/courses/CoursesPage'))
const DashboardPage = lazy(() => import('./pages/dashboard/DashboardPage'))
const EmailLogsPage = lazy(() => import('./pages/emailLogs/EmailLogsPage'))
const GradesPage = lazy(() => import('./pages/grades/GradesPage'))
const RoomsPage = lazy(() => import('./pages/rooms/RoomsPage'))
const StudentMyGradesPage = lazy(() =>
  import('./pages/studentPortal/StudentPortalPages').then((m) => ({ default: m.StudentMyGradesPage })),
)
const StudentMyRoadmapPage = lazy(() =>
  import('./pages/studentPortal/StudentPortalPages').then((m) => ({ default: m.StudentMyRoadmapPage })),
)
const StudentMyTuitionsPage = lazy(() =>
  import('./pages/studentPortal/StudentPortalPages').then((m) => ({ default: m.StudentMyTuitionsPage })),
)
const StudentRoadmapPage = lazy(() => import('./pages/students/StudentRoadmapPage'))
const StudentsPage = lazy(() => import('./pages/students/StudentsPage'))
const TeacherClassesPage = lazy(() => import('./pages/teacherPortal/TeacherClassesPage'))
const TeachersPage = lazy(() => import('./pages/teachers/TeachersPage'))
const TimetablePage = lazy(() => import('./pages/timetable/TimetablePage'))
const TuitionsPage = lazy(() => import('./pages/tuitions/TuitionsPage'))
const UsersPage = lazy(() => import('./pages/users/UsersPage'))

function HomeRedirect() {
  const { user } = useAuth()
  return <Navigate to={user ? defaultRouteForRole(user.role) : '/login'} replace />
}

const PageLoader = <Spin size="large" style={{ display: 'block', margin: '80px auto' }} />

export default function App() {
  return (
    <ConfigProvider locale={viVN} theme={{ token: { colorPrimary: '#0d6b73' } }}>
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={PageLoader}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <MainLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<HomeRedirect />} />
                <Route path="dashboard" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><DashboardPage /></ProtectedRoute>} />
                <Route path="users" element={<ProtectedRoute roles={['ADMIN']}><UsersPage /></ProtectedRoute>} />
                <Route path="teachers" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><TeachersPage /></ProtectedRoute>} />
                <Route path="rooms" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><RoomsPage /></ProtectedRoute>} />
                <Route path="courses" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><CoursesPage /></ProtectedRoute>} />
                <Route path="students" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><StudentsPage /></ProtectedRoute>} />
                <Route path="students/:id/roadmap" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><StudentRoadmapPage /></ProtectedRoute>} />
                <Route path="classes" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><ClassesPage /></ProtectedRoute>} />
                <Route path="timetable" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><TimetablePage /></ProtectedRoute>} />
                <Route path="tuitions" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><TuitionsPage /></ProtectedRoute>} />
                <Route path="grades" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><GradesPage /></ProtectedRoute>} />
                <Route path="email-logs" element={<ProtectedRoute roles={['ADMIN', 'STAFF']}><EmailLogsPage /></ProtectedRoute>} />

                <Route path="teacher/timetable" element={<ProtectedRoute roles={['TEACHER']}><TimetablePage /></ProtectedRoute>} />
                <Route path="teacher/classes" element={<ProtectedRoute roles={['TEACHER']}><TeacherClassesPage /></ProtectedRoute>} />
                <Route path="teacher/gradebook" element={<ProtectedRoute roles={['TEACHER']}><GradesPage /></ProtectedRoute>} />

                <Route path="student/timetable" element={<ProtectedRoute roles={['STUDENT']}><TimetablePage studentMode /></ProtectedRoute>} />
                <Route path="student/roadmap" element={<ProtectedRoute roles={['STUDENT']}><StudentMyRoadmapPage /></ProtectedRoute>} />
                <Route path="student/grades" element={<ProtectedRoute roles={['STUDENT']}><StudentMyGradesPage /></ProtectedRoute>} />
                <Route path="student/tuitions" element={<ProtectedRoute roles={['STUDENT']}><StudentMyTuitionsPage /></ProtectedRoute>} />
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ConfigProvider>
  )
}
