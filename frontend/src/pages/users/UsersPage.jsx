import { KeyOutlined, PlusOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Form, Input, Modal, Select, Space, Switch, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { adminApi } from '../../api/endpoints'
import { ROLE_META, extractError } from '../../utils/format'

export default function UsersPage() {
  const [rows, setRows] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [roleFilter, setRoleFilter] = useState()
  const [loading, setLoading] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const [pwUser, setPwUser] = useState(null)
  const [form] = Form.useForm()
  const [pwForm] = Form.useForm()

  const load = async (p = page, r = roleFilter, query = q) => {
    setLoading(true)
    try {
      const res = await adminApi.listUsersPaged({
        page: p,
        page_size: 10,
        role: r || undefined,
        q: query || undefined,
      })
      setRows(res.items)
      setTotal(res.total)
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load(page, roleFilter, q)
  }, [page, roleFilter])

  const handleCreate = async (vals) => {
    try {
      await adminApi.createUser(vals)
      message.success('Tạo tài khoản thành công.')
      setCreateOpen(false)
      form.resetFields()
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const toggleActive = async (record, checked) => {
    try {
      await adminApi.patchUser(record.id, { is_active: checked })
      message.success(checked ? 'Đã mở khóa tài khoản.' : 'Đã khóa tài khoản.')
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const handleResetPw = async (vals) => {
    try {
      await adminApi.patchUser(pwUser.id, { new_password: vals.new_password })
      message.success('Đã đặt lại mật khẩu và thu hồi phiên cũ.')
      setPwUser(null)
      pwForm.resetFields()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  return (
    <Card
      title={<Typography.Title level={4} style={{ margin: 0 }}>Quản lý Tài khoản (RBAC)</Typography.Title>}
      extra={
        <Space wrap>
          <Input.Search
            allowClear
            placeholder="Tìm username / họ tên / email"
            style={{ width: 220 }}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onSearch={(val) => {
              setPage(1)
              load(1, roleFilter, val)
            }}
          />
          <Select
            allowClear
            placeholder="Lọc theo vai trò"
            style={{ width: 170 }}
            value={roleFilter}
            onChange={(v) => {
              setPage(1)
              setRoleFilter(v)
            }}
            options={Object.entries(ROLE_META).map(([v, m]) => ({ value: v, label: m.label }))}
          />
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
            Tạo tài khoản
          </Button>
        </Space>
      }
    >
      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        pagination={{ current: page, pageSize: 10, total, onChange: setPage }}
        columns={[
          { title: 'Username', dataIndex: 'username' },
          { title: 'Họ tên', dataIndex: 'full_name' },
          { title: 'Email', dataIndex: 'email' },
          {
            title: 'Vai trò',
            dataIndex: 'role',
            render: (r) => <Tag color={ROLE_META[r]?.color}>{ROLE_META[r]?.label || r}</Tag>,
          },
          {
            title: 'Trạng thái',
            dataIndex: 'is_active',
            render: (v, rec) => (
              <Switch
                checked={v}
                checkedChildren="Hoạt động"
                unCheckedChildren="Đã khóa"
                onChange={(c) => toggleActive(rec, c)}
              />
            ),
          },
          {
            title: 'Thao tác',
            render: (_, rec) => (
              <Button size="small" icon={<KeyOutlined />} onClick={() => setPwUser(rec)}>
                Đặt lại MK
              </Button>
            ),
          },
        ]}
      />

      <Modal title="Tạo tài khoản mới" open={createOpen} onCancel={() => setCreateOpen(false)} onOk={() => form.submit()}>
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 12 }}
          message="Để thêm Giảng viên hoặc Học viên, vui lòng dùng trang Quản lý Giảng viên / Học viên để tạo đầy đủ hồ sơ chuyên môn."
        />
        <Form form={form} layout="vertical" onFinish={handleCreate} initialValues={{ role: 'STAFF' }}>
          <Form.Item name="username" label="Tên đăng nhập" rules={[{ required: true, min: 3 }]}>
            <Input />
          </Form.Item>
          <Form.Item name="full_name" label="Họ tên" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="email" label="Email" rules={[{ required: true, type: 'email' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="password" label="Mật khẩu" rules={[{ required: true, min: 6 }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="role" label="Vai trò" rules={[{ required: true }]}>
            <Select
              options={Object.entries(ROLE_META)
                .filter(([v]) => v === 'ADMIN' || v === 'STAFF')
                .map(([v, m]) => ({ value: v, label: m.label }))}
            />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title={`Đặt lại mật khẩu: ${pwUser?.username}`} open={Boolean(pwUser)} onCancel={() => setPwUser(null)} onOk={() => pwForm.submit()}>
        <Form form={pwForm} layout="vertical" onFinish={handleResetPw}>
          <Form.Item name="new_password" label="Mật khẩu mới" rules={[{ required: true, min: 6 }]}>
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
