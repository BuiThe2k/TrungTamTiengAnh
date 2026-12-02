import { LockOutlined, MailOutlined, PhoneOutlined, SafetyCertificateOutlined, UserAddOutlined, UserOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Divider, Form, Input, Modal, Select, Space, Tabs, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { authApi } from '../../api/endpoints'
import { defaultRouteForRole, useAuth } from '../../context/AuthContext'
import { extractError } from '../../utils/format'

const DEMO_ACCOUNTS = [
  { label: 'ADMIN', user: 'admin', pass: 'Admin@123' },
  { label: 'STAFF', user: 'staff', pass: 'Staff@123' },
  { label: 'TEACHER', user: 'teacher1', pass: 'Teacher@123' },
  { label: 'STUDENT', user: 'student1', pass: 'Student@123' },
]

export default function LoginPage() {
  const [form] = Form.useForm()
  const [regForm] = Form.useForm()
  const [adminForm] = Form.useForm()
  const [activeTab, setActiveTab] = useState('login')
  const [submitting, setSubmitting] = useState(false)
  const [allowDemo, setAllowDemo] = useState(false)
  const [allowRegister, setAllowRegister] = useState(true)
  const [needsSetup, setNeedsSetup] = useState(false)
  const [setupOpen, setSetupOpen] = useState(false)
  const [error, setError] = useState('')
  const { login, register, setupAdmin } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    authApi
      .config()
      .then((c) => {
        setAllowDemo(Boolean(c.allow_demo_login))
        setAllowRegister(c.allow_public_register !== false)
        setNeedsSetup(Boolean(c.needs_setup))
      })
      .catch(() => {
        setAllowDemo(false)
        setAllowRegister(true)
        setNeedsSetup(false)
      })
  }, [])

  const onFinishLogin = async (values) => {
    setError('')
    setSubmitting(true)
    try {
      const user = await login(values.username, values.password)
      message.success(`Xin chào ${user.full_name}`)
      navigate(defaultRouteForRole(user.role), { replace: true })
    } catch (err) {
      setError(extractError(err))
    } finally {
      setSubmitting(false)
    }
  }

  const onFinishRegister = async (values) => {
    setError('')
    setSubmitting(true)
    try {
      const { confirm_password, ...payload } = values
      const user = await register(payload)
      message.success(`Đăng ký thành công! Xin chào ${user.full_name}`)
      navigate(defaultRouteForRole(user.role), { replace: true })
    } catch (err) {
      setError(extractError(err))
    } finally {
      setSubmitting(false)
    }
  }

  const onFinishSetupAdmin = async (values) => {
    setSubmitting(true)
    try {
      const user = await setupAdmin(values)
      message.success(`Đã khởi tạo Quản trị viên ${user.full_name}`)
      setSetupOpen(false)
      navigate(defaultRouteForRole(user.role), { replace: true })
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#eef3f6', padding: 16 }}>
      <Card style={{ width: 460, boxShadow: '0 8px 28px rgba(16,42,51,0.12)' }}>
        <Typography.Title level={3} style={{ textAlign: 'center', marginBottom: 4, color: '#0d6b73' }}>
          Trung tâm Anh ngữ T&H
        </Typography.Title>
        <Typography.Paragraph type="secondary" style={{ textAlign: 'center', marginBottom: 16 }}>
          Quản lý Trung tâm Anh ngữ
        </Typography.Paragraph>

        {needsSetup && (
          <Alert
            type="warning"
            showIcon
            style={{ marginBottom: 16 }}
            message="Hệ thống chưa có dữ liệu tài khoản"
            description={
              <Space direction="vertical" size={6} style={{ width: '100%' }}>
                <span>CSDL hiện tại chưa có người dùng nào. Bạn có thể tạo Quản trị viên đầu tiên hoặc đăng ký tài khoản Học viên bên dưới.</span>
                <Button size="small" type="primary" icon={<SafetyCertificateOutlined />} onClick={() => setSetupOpen(true)}>
                  Khởi tạo Admin đầu tiên
                </Button>
              </Space>
            }
          />
        )}

        {error && <Alert type="error" message={error} showIcon style={{ marginBottom: 16 }} />}

        <Tabs
          centered
          activeKey={activeTab}
          onChange={(k) => {
            setError('')
            setActiveTab(k)
          }}
          items={[
            {
              key: 'login',
              label: 'Đăng nhập',
              children: (
                <>
                  <Form form={form} layout="vertical" onFinish={onFinishLogin}>
                    <Form.Item name="username" label="Tên đăng nhập" rules={[{ required: true, message: 'Vui lòng nhập tên đăng nhập' }]}>
                      <Input prefix={<UserOutlined />} placeholder="Nhập tên đăng nhập" size="large" />
                    </Form.Item>
                    <Form.Item name="password" label="Mật khẩu" rules={[{ required: true, message: 'Vui lòng nhập mật khẩu' }]}>
                      <Input.Password prefix={<LockOutlined />} placeholder="Mật khẩu" size="large" />
                    </Form.Item>
                    <Button type="primary" htmlType="submit" block size="large" loading={submitting} style={{ background: '#0d6b73' }}>
                      Đăng nhập
                    </Button>
                  </Form>
                  {allowRegister && (
                    <div style={{ textAlign: 'center', marginTop: 12 }}>
                      <Button type="link" icon={<UserAddOutlined />} onClick={() => { setError(''); setActiveTab('register') }}>
                        Chưa có tài khoản? Đăng ký Học viên ngay
                      </Button>
                    </div>
                  )}
                  {allowDemo && (
                    <>
                      <Divider style={{ fontSize: 12 }}>Tài khoản mẫu (Chế độ Development)</Divider>
                      <Space wrap style={{ width: '100%', justifyContent: 'center' }}>
                        {DEMO_ACCOUNTS.map((a) => (
                          <Button
                            key={a.user}
                            size="small"
                            onClick={() => form.setFieldsValue({ username: a.user, password: a.pass })}
                          >
                            {a.label}: {a.user}
                          </Button>
                        ))}
                      </Space>
                    </>
                  )}
                </>
              ),
            },
            ...(allowRegister
              ? [
                  {
                    key: 'register',
                    label: 'Đăng ký tài khoản',
              children: (
                <Form
                  form={regForm}
                  layout="vertical"
                  onFinish={onFinishRegister}
                  initialValues={{ roadmap_track: 'IELTS' }}
                >
                  <Form.Item name="full_name" label="Họ và tên" rules={[{ required: true, message: 'Nhập họ tên' }]}>
                    <Input prefix={<UserOutlined />} placeholder="Nguyễn Văn A" />
                  </Form.Item>
                  <Form.Item name="username" label="Tên đăng nhập" rules={[{ required: true, min: 3, message: 'Tối thiểu 3 ký tự' }]}>
                    <Input placeholder="hocvien01" />
                  </Form.Item>
                  <Form.Item name="email" label="Email" rules={[{ required: true, type: 'email', message: 'Email không hợp lệ' }]}>
                    <Input prefix={<MailOutlined />} placeholder="email@domain.com" />
                  </Form.Item>
                  <Space style={{ display: 'flex', width: '100%' }} styles={{ item: { flex: 1 } }}>
                    <Form.Item name="phone" label="Số điện thoại">
                      <Input prefix={<PhoneOutlined />} placeholder="09xx..." />
                    </Form.Item>
                    <Form.Item name="roadmap_track" label="Nhánh lộ trình" rules={[{ required: true }]}>
                      <Select options={[{ value: 'IELTS', label: 'IELTS' }, { value: 'Giao tiếp', label: 'Giao tiếp' }, { value: 'Tiếng Anh thiếu nhi', label: 'Tiếng Anh thiếu nhi' }]} />
                    </Form.Item>
                  </Space>
                  <Form.Item name="target_goal" label="Mục tiêu học tập">
                    <Input placeholder="VD: IELTS 6.5 / Giao tiếp công sở" />
                  </Form.Item>
                  <Form.Item name="password" label="Mật khẩu" rules={[{ required: true, min: 6, message: 'Tối thiểu 6 ký tự' }]}>
                    <Input.Password prefix={<LockOutlined />} placeholder="Ít nhất 6 ký tự" />
                  </Form.Item>
                  <Form.Item
                    name="confirm_password"
                    label="Xác nhận mật khẩu"
                    dependencies={['password']}
                    rules={[
                      { required: true, message: 'Vui lòng xác nhận mật khẩu' },
                      ({ getFieldValue }) => ({
                        validator(_, val) {
                          if (!val || getFieldValue('password') === val) return Promise.resolve()
                          return Promise.reject(new Error('Mật khẩu xác nhận không khớp'))
                        },
                      }),
                    ]}
                  >
                    <Input.Password prefix={<LockOutlined />} placeholder="Nhập lại mật khẩu" />
                  </Form.Item>
                  <Button type="primary" htmlType="submit" block size="large" loading={submitting} icon={<UserAddOutlined />} style={{ background: '#0d6b73' }}>
                    Đăng ký tài khoản Học viên
                  </Button>
                </Form>
                  ),
                },
                ]
              : []),
          ]}
        />
      </Card>

      <Modal
        title="Khởi tạo Tài khoản Quản trị viên đầu tiên (ADMIN)"
        open={setupOpen}
        onCancel={() => setSetupOpen(false)}
        onOk={() => adminForm.submit()}
        confirmLoading={submitting}
      >
        <Typography.Paragraph type="secondary">
          Chức năng này chỉ khả dụng duy nhất một lần khi hệ thống chưa có tài khoản nào.
        </Typography.Paragraph>
        <Form form={adminForm} layout="vertical" onFinish={onFinishSetupAdmin}>
          <Form.Item name="full_name" label="Họ tên" rules={[{ required: true }]}>
            <Input placeholder="Quản trị viên" />
          </Form.Item>
          <Form.Item name="username" label="Tên đăng nhập" rules={[{ required: true, min: 3 }]}>
            <Input placeholder="admin" />
          </Form.Item>
          <Form.Item name="email" label="Email" rules={[{ required: true, type: 'email' }]}>
            <Input placeholder="admin@center.vn" />
          </Form.Item>
          <Form.Item name="password" label="Mật khẩu" rules={[{ required: true, min: 6 }]}>
            <Input.Password placeholder="Ít nhất 6 ký tự" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
