import { Button, Result, Spin } from 'antd'
import { Navigate, useNavigate } from 'react-router-dom'
import { defaultRouteForRole, useAuth } from '../context/AuthContext'

export default function ProtectedRoute({ roles, children }) {
  const { user, loading } = useAuth()
  const navigate = useNavigate()

  if (loading) {
    return (
      <div style={{ minHeight: '60vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Spin size="large" />
      </div>
    )
  }
  if (!user) {
    return <Navigate to="/login" replace />
  }
  if (roles && !roles.includes(user.role)) {
    return (
      <Result
        status="403"
        title="403 – Không có quyền truy cập"
        subTitle="Vai trò hiện tại của bạn không được phép truy cập trang này."
        extra={
          <Button type="primary" onClick={() => navigate(defaultRouteForRole(user.role))}>
            Về trang chính
          </Button>
        }
      />
    )
  }
  return children
}
