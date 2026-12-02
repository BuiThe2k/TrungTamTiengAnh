import { DownloadOutlined, EditOutlined, NodeIndexOutlined, PlusOutlined } from '@ant-design/icons'
import { Button, Card, Form, Input, InputNumber, Modal, Select, Space, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { academicApi } from '../../api/endpoints'
import { downloadCsv } from '../../utils/exportCsv'
import { extractError } from '../../utils/format'

const STATUS_TAG = {
  ACTIVE: { color: 'green', label: 'Đang học' },
  RESERVED: { color: 'orange', label: 'Bảo lưu' },
  GRADUATED: { color: 'blue', label: 'Tốt nghiệp' },
}

export default function StudentsPage() {
  const [rows, setRows] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [track, setTrack] = useState()
  const [loading, setLoading] = useState(false)
  const [editing, setEditing] = useState(null)
  const [open, setOpen] = useState(false)
  const [form] = Form.useForm()
  const navigate = useNavigate()

  const load = async (p = page, query = q, tr = track) => {
    setLoading(true)
    try {
      const res = await academicApi.listStudentsPaged({
        page: p,
        page_size: 10,
        q: query || undefined,
        roadmap_track: tr || undefined,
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
    load(page, q, track)
  }, [page, track])

  const openModal = (rec = null) => {
    setEditing(rec)
    form.resetFields()
    form.setFieldsValue(rec || { roadmap_track: 'IELTS', password: 'Student@123', status: 'ACTIVE' })
    setOpen(true)
  }

  const onSave = async (vals) => {
    try {
      if (editing) {
        await academicApi.updateStudent(editing.id, vals)
        message.success('Đã cập nhật hồ sơ học viên.')
      } else {
        await academicApi.createStudent(vals)
        message.success('Đã tạo tài khoản & hồ sơ học viên.')
      }
      setOpen(false)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const exportCsv = async () => {
    try {
      const all = await academicApi.listStudents()
      downloadCsv(
        'danh-sach-hoc-vien.csv',
        ['Mã HV', 'Họ tên', 'Email', 'Nhánh lộ trình', 'Điểm đầu vào', 'Mục tiêu', 'Trạng thái'],
        all.map((s) => [s.student_code, s.full_name, s.email, s.roadmap_track, s.placement_score ?? '', s.target_goal ?? '', s.status]),
      )
    } catch (err) {
      message.error(extractError(err))
    }
  }

  return (
    <Card
      title={<Typography.Title level={4} style={{ margin: 0 }}>Quản lý Học viên</Typography.Title>}
      extra={
        <Space wrap>
          <Input.Search
            allowClear
            placeholder="Tìm mã HV / tên / email"
            style={{ width: 220 }}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onSearch={(val) => {
              setPage(1)
              load(1, val, track)
            }}
          />
          <Select
            allowClear
            placeholder="Nhánh lộ trình"
            style={{ width: 150 }}
            value={track}
            onChange={(v) => {
              setPage(1)
              setTrack(v)
            }}
            options={[{ value: 'IELTS', label: 'IELTS' }, { value: 'Giao tiếp', label: 'Giao tiếp' }, { value: 'Tiếng Anh thiếu nhi', label: 'Tiếng Anh thiếu nhi' }]}
          />
          <Button icon={<DownloadOutlined />} onClick={exportCsv}>
            Xuất CSV
          </Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openModal(null)}>
            Thêm học viên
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
          { title: 'Mã HV', dataIndex: 'student_code' },
          { title: 'Họ tên', dataIndex: 'full_name' },
          { title: 'Email', dataIndex: 'email' },
          { title: 'Nhánh lộ trình', dataIndex: 'roadmap_track', render: (t) => <Tag color="cyan">{t}</Tag> },
          { title: 'Đầu vào', dataIndex: 'placement_score' },
          { title: 'Mục tiêu', dataIndex: 'target_goal' },
          {
            title: 'Trạng thái',
            dataIndex: 'status',
            render: (s) => <Tag color={STATUS_TAG[s]?.color}>{STATUS_TAG[s]?.label || s}</Tag>,
          },
          {
            title: 'Thao tác',
            render: (_, rec) => (
              <Space>
                <Button size="small" type="primary" ghost icon={<NodeIndexOutlined />} onClick={() => navigate(`/students/${rec.id}/roadmap`)}>
                  Lộ trình
                </Button>
                <Button size="small" icon={<EditOutlined />} onClick={() => openModal(rec)}>
                  Sửa
                </Button>
              </Space>
            ),
          },
        ]}
      />

      <Modal title={editing ? `Cập nhật ${editing.full_name}` : 'Thêm học viên mới'} open={open} onCancel={() => setOpen(false)} onOk={() => form.submit()}>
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
          <Form.Item name="roadmap_track" label="Nhánh lộ trình" rules={[{ required: true }]}>
            <Select options={[{ value: 'IELTS', label: 'IELTS' }, { value: 'Giao tiếp', label: 'Giao tiếp' }, { value: 'Tiếng Anh thiếu nhi', label: 'Tiếng Anh thiếu nhi' }]} />
          </Form.Item>
          <Form.Item name="placement_score" label="Điểm kiểm tra đầu vào">
            <InputNumber min={0} max={10} step={0.5} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="target_goal" label="Mục tiêu đầu ra">
            <Input placeholder="IELTS 6.5 / Giao tiếp tự tin..." />
          </Form.Item>
          <Form.Item name="phone" label="Số điện thoại">
            <Input />
          </Form.Item>
          {editing && (
            <Form.Item name="status" label="Trạng thái">
              <Select options={Object.entries(STATUS_TAG).map(([v, m]) => ({ value: v, label: m.label }))} />
            </Form.Item>
          )}
        </Form>
      </Modal>
    </Card>
  )
}
