import {
  BookOutlined, CalendarOutlined, DashboardOutlined, DollarOutlined, FileTextOutlined,
  HomeOutlined, KeyOutlined, LogoutOutlined, MailOutlined, NodeIndexOutlined, ReadOutlined,
  SolutionOutlined, TeamOutlined, UserOutlined,
} from '@ant-design/icons'
import { Breadcrumb, Button, Form, Input, Layout, Menu, Modal, Space, Tag, Typography, message } from 'antd'
import { useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ROLE_META, extractError } from '../utils/format'

const { Header, Sider, Content } = Layout

const MENUS_BY_ROLE = {
  ADMIN: [
    { key: '/dashboard', icon: <DashboardOutlined />, label: 'Dashboard' },
    { key: '/users', icon: <UserOutlined />, label: 'Tài khoản' },
    { key: '/teachers', icon: <SolutionOutlined />, label: 'Giảng viên' },
    { key: '/rooms', icon: <HomeOutlined />, label: 'Phòng học' },
    { key: '/courses', icon: <BookOutlined />, label: 'Khóa học' },
    { key: '/students', icon: <TeamOutlined />, label: 'Học viên & Lộ trình' },
    { key: '/classes', icon: <ReadOutlined />, label: 'Lớp học' },
    { key: '/timetable', icon: <CalendarOutlined />, label: 'Thời khóa biểu' },
    { key: '/tuitions', icon: <DollarOutlined />, label: 'Học phí' },
    { key: '/grades', icon: <FileTextOutlined />, label: 'Bảng điểm & Điểm danh' },
    { key: '/email-logs', icon: <MailOutlined />, label: 'Nhật ký Email' },
  ],
  STAFF: [
    { key: '/dashboard', icon: <DashboardOutlined />, label: 'Dashboard' },
    { key: '/teachers', icon: <SolutionOutlined />, label: 'Giảng viên' },
    { key: '/rooms', icon: <HomeOutlined />, label: 'Phòng học' },
    { key: '/courses', icon: <BookOutlined />, label: 'Khóa học' },
    { key: '/students', icon: <TeamOutlined />, label: 'Học viên & Lộ trình' },
    { key: '/classes', icon: <ReadOutlined />, label: 'Lớp học' },
    { key: '/timetable', icon: <CalendarOutlined />, label: 'Thời khóa biểu' },
    { key: '/tuitions', icon: <DollarOutlined />, label: 'Học phí' },
    { key: '/grades', icon: <FileTextOutlined />, label: 'Bảng điểm & Điểm danh' },
    { key: '/email-logs', icon: <MailOutlined />, label: 'Nhật ký Email' },
  ],
  TEACHER: [
    { key: '/teacher/timetable', icon: <CalendarOutlined />, label: 'Lịch dạy' },
    { key: '/teacher/classes', icon: <ReadOutlined />, label: 'Lớp phụ trách' },
    { key: '/teacher/gradebook', icon: <FileTextOutlined />, label: 'Điểm danh & Sổ điểm' },
  ],
  STUDENT: [
    { key: '/student/timetable', icon: <CalendarOutlined />, label: 'Thời khóa biểu' },
    { key: '/student/roadmap', icon: <NodeIndexOutlined />, label: 'Lộ trình học tập' },
    { key: '/student/grades', icon: <FileTextOutlined />, label: 'Bảng điểm của tôi' },
    { key: '/student/tuitions', icon: <DollarOutlined />, label: 'Học phí của tôi' },
  ],
}

const ROUTE_TITLES = {
  dashboard: 'Dashboard Thống kê',
  users: 'Quản lý Tài khoản',
  teachers: 'Quản lý Giảng viên',
  rooms: 'Quản lý Phòng học',
  courses: 'Quản lý Khóa học',
  students: 'Học viên',
  roadmap: 'Lộ trình học tập',
  classes: 'Quản lý Lớp học',
  timetable: 'Thời khóa biểu',
  tuitions: 'Quản lý Học phí',
  grades: 'Bảng điểm & Điểm danh',
  'email-logs': 'Nhật ký Email',
  teacher: 'Cổng Giảng viên',
  gradebook: 'Sổ điểm & Điểm danh',
  student: 'Cổng Học viên',
}

export default function MainLayout() {
  const [collapsed, setCollapsed] = useState(false)
  const [pwOpen, setPwOpen] = useState(false)
  const [pwForm] = Form.useForm()
  const { user, changePassword, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const items = MENUS_BY_ROLE[user?.role] || []
  const selectedKey = items.find((m) => location.pathname.startsWith(m.key))?.key || location.pathname
  const crumbs = location.pathname.split('/').filter(Boolean)
  const roleMeta = ROLE_META[user?.role] || { label: user?.role, color: 'default' }

  const onChangePw = async (vals) => {
    try {
      await changePassword(vals.current_password, vals.new_password)
      message.success('Đổi mật khẩu thành công. Các phiên đăng nhập cũ đã được thu hồi.')
      setPwOpen(false)
      pwForm.resetFields()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider collapsible collapsed={collapsed} onCollapse={setCollapsed} width={232} theme="dark" style={{ background: '#102a33' }}>
        <div style={{ padding: '16px 14px', color: '#fff', borderBottom: '1px solid rgba(255,255,255,0.12)' }}>
          <Typography.Title level={5} style={{ color: '#fff', margin: 0, lineHeight: 1.3 }}>
            {collapsed ? 'T&H' : 'Trung tâm Anh ngữ T&H'}
          </Typography.Title>
          {!collapsed && <Typography.Text style={{ color: '#9ec5cc', fontSize: 12 }}>Quản lý Trung tâm Anh ngữ</Typography.Text>}
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[selectedKey]}
          items={items}
          onClick={({ key }) => navigate(key)}
          style={{ background: '#102a33', borderRight: 0 }}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            background: '#fff',
            padding: '0 24px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            borderBottom: '1px solid #e5e7eb',
          }}
        >
          <Breadcrumb
            items={[
              { title: 'Trang chủ' },
              ...crumbs.map((seg) => ({ title: ROUTE_TITLES[seg] || seg })),
            ]}
          />
          <Space>
            <Tag color={roleMeta.color}>{roleMeta.label}</Tag>
            <Typography.Text strong>{user?.full_name}</Typography.Text>
            <Button icon={<KeyOutlined />} onClick={() => setPwOpen(true)}>
              Đổi MK
            </Button>
            <Button
              icon={<LogoutOutlined />}
              onClick={() => {
                logout()
                navigate('/login')
              }}
            >
              Đăng xuất
            </Button>
          </Space>
        </Header>
        <Content style={{ margin: 20, padding: 20, background: '#f5f7f9', borderRadius: 8 }}>
          <Outlet />
        </Content>
      </Layout>

      <Modal title="Đổi mật khẩu cá nhân" open={pwOpen} onCancel={() => setPwOpen(false)} onOk={() => pwForm.submit()}>
        <Form form={pwForm} layout="vertical" onFinish={onChangePw}>
          <Form.Item name="current_password" label="Mật khẩu hiện tại" rules={[{ required: true }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="new_password" label="Mật khẩu mới" rules={[{ required: true, min: 6 }]}>
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>
    </Layout>
  )
}
