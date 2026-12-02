import { EditOutlined, LinkOutlined, PlusOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Form, Input, InputNumber, Modal, Select, Space, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { adminApi } from '../../api/endpoints'
import { useAuth } from '../../context/AuthContext'
import { extractError, formatMoney } from '../../utils/format'

export default function TeachersPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'ADMIN'
  const [rows, setRows] = useState([])
  const [specFilter, setSpecFilter] = useState()
  const [loading, setLoading] = useState(false)
  const [editing, setEditing] = useState(null)
  const [open, setOpen] = useState(false)
  const [linkOpen, setLinkOpen] = useState(false)
  const [unlinkedUsers, setUnlinkedUsers] = useState([])
  const [linkLoading, setLinkLoading] = useState(false)
  const [form] = Form.useForm()
  const [linkForm] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      setRows(await adminApi.listTeachers())
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const openModal = (rec = null) => {
    setEditing(rec)
    form.resetFields()
    if (rec) {
      form.setFieldsValue(rec)
    } else {
      form.setFieldsValue({ hourly_rate: 300000, password: 'Teacher@123', specialization: 'IELTS' })
    }
    setOpen(true)
  }

  const openLinkModal = async () => {
    linkForm.resetFields()
    linkForm.setFieldsValue({ hourly_rate: 300000, specialization: 'IELTS' })
    setLinkOpen(true)
    setLinkLoading(true)
    try {
      setUnlinkedUsers(await adminApi.listUnlinkedTeacherUsers())
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setLinkLoading(false)
    }
  }

  const onSave = async (vals) => {
    try {
      if (editing) {
        await adminApi.updateTeacher(editing.id, vals)
        message.success('Cập nhật giảng viên thành công.')
      } else {
        await adminApi.createTeacher(vals)
        message.success('Đã tạo tài khoản & hồ sơ giảng viên.')
      }
      setOpen(false)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const onLinkSave = async (vals) => {
    try {
      await adminApi.linkTeacher(vals)
      message.success('Đã liên kết hồ sơ giảng viên thành công.')
      setLinkOpen(false)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const renderProfileFields = () => (
    <>
      <Form.Item name="teacher_code" label="Mã giảng viên (để trống tự sinh)">
        <Input />
      </Form.Item>
      <Form.Item name="specialization" label="Chuyên môn" rules={[{ required: true }]}>
        <Input placeholder="IELTS / Giao tiếp / Tiếng Anh thiếu nhi" />
      </Form.Item>
      <Form.Item name="certification" label="Chứng chỉ">
        <Input placeholder="IELTS 8.5, CELTA..." />
      </Form.Item>
      <Form.Item name="hourly_rate" label="Định mức thù lao / giờ (đ)">
        <InputNumber style={{ width: '100%' }} min={0} step={50000} />
      </Form.Item>
    </>
  )

  const specs = [...new Set(rows.map((r) => r.specialization))]
  const filtered = specFilter ? rows.filter((r) => r.specialization === specFilter) : rows

  return (
    <Card
      title={<Typography.Title level={4} style={{ margin: 0 }}>Quản lý Giảng viên</Typography.Title>}
      extra={
        <Space wrap>
          <Select
            allowClear
            placeholder="Lọc chuyên môn"
            style={{ width: 160 }}
            value={specFilter}
            onChange={setSpecFilter}
            options={specs.map((s) => ({ value: s, label: s }))}
          />
          {isAdmin && (
            <>
              <Button icon={<LinkOutlined />} onClick={openLinkModal}>
                Liên kết tài khoản GV đã có
              </Button>
              <Button type="primary" icon={<PlusOutlined />} onClick={() => openModal(null)}>
                Thêm giảng viên
              </Button>
            </>
          )}
        </Space>
      }
    >
      <Table
        rowKey="id"
        loading={loading}
        dataSource={filtered}
        columns={[
          { title: 'Mã GV', dataIndex: 'teacher_code' },
          { title: 'Họ tên', dataIndex: 'full_name' },
          { title: 'Username', dataIndex: 'username' },
          { title: 'Email', dataIndex: 'email' },
          { title: 'Chuyên môn', dataIndex: 'specialization', render: (s) => <Tag color="blue">{s}</Tag> },
          { title: 'Chứng chỉ', dataIndex: 'certification' },
          { title: 'Thù lao/giờ', dataIndex: 'hourly_rate', render: formatMoney },
          ...(isAdmin
            ? [
                {
                  title: '',
                  render: (_, rec) => (
                    <Button size="small" icon={<EditOutlined />} onClick={() => openModal(rec)}>
                      Sửa
                    </Button>
                  ),
                },
              ]
            : []),
        ]}
      />

      <Modal
        title={editing ? `Cập nhật ${editing.full_name}` : 'Thêm giảng viên mới'}
        open={open}
        onCancel={() => setOpen(false)}
        onOk={() => form.submit()}
      >
        <Form form={form} layout="vertical" onFinish={onSave}>
          {!editing && (
            <>
              <Form.Item name="username" label="Tên đăng nhập" rules={[{ required: true, min: 3 }]}>
                <Input />
              </Form.Item>
              <Form.Item name="password" label="Mật khẩu" rules={[{ required: true, min: 6 }]}>
                <Input.Password />
              </Form.Item>
            </>
          )}
          <Form.Item name="full_name" label="Họ tên" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="email" label="Email" rules={[{ required: true, type: 'email' }]}>
            <Input />
          </Form.Item>
          {renderProfileFields()}
        </Form>
      </Modal>

      <Modal
        title="Liên kết tài khoản giảng viên đã có"
        open={linkOpen}
        onCancel={() => setLinkOpen(false)}
        onOk={() => linkForm.submit()}
        okButtonProps={{ disabled: linkLoading || unlinkedUsers.length === 0 }}
      >
        {!linkLoading && unlinkedUsers.length === 0 && (
          <Alert
            type="info"
            showIcon
            style={{ marginBottom: 12 }}
            message="Hiện không có tài khoản TEACHER nào chưa liên kết hồ sơ giảng viên."
          />
        )}
        <Form form={linkForm} layout="vertical" onFinish={onLinkSave}>
          <Form.Item
            name="user_id"
            label="Tài khoản giảng viên (role TEACHER)"
            rules={[{ required: true, message: 'Vui lòng chọn tài khoản giảng viên' }]}
          >
            <Select
              loading={linkLoading}
              showSearch
              optionFilterProp="label"
              placeholder="Chọn tài khoản chưa có hồ sơ giảng viên"
              options={unlinkedUsers.map((u) => ({
                value: u.id,
                label: `${u.full_name} (${u.username} — ${u.email})`,
              }))}
            />
          </Form.Item>
          {renderProfileFields()}
        </Form>
      </Modal>
    </Card>
  )
}
