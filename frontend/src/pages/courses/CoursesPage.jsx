import { DeleteOutlined, EditOutlined, PlusOutlined } from '@ant-design/icons'
import { Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { academicApi } from '../../api/endpoints'
import { useAuth } from '../../context/AuthContext'
import { CATEGORY_META, extractError, formatMoney } from '../../utils/format'

export default function CoursesPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'ADMIN'
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(false)
  const [editing, setEditing] = useState(null)
  const [open, setOpen] = useState(false)
  const [form] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      setRows(await academicApi.listCourses())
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
    form.setFieldsValue(
      rec || { category: 'ACADEMIC_ENGLISH', level_order: 1, duration_sessions: 20, passing_score: 5, standard_tuition_fee: 4000000 },
    )
    setOpen(true)
  }

  const onSave = async (vals) => {
    try {
      if (editing) {
        await academicApi.updateCourse(editing.id, vals)
        message.success('Đã cập nhật khóa học.')
      } else {
        await academicApi.createCourse(vals)
        message.success('Đã thêm khóa học.')
      }
      setOpen(false)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const onDelete = async (id) => {
    try {
      await academicApi.deleteCourse(id)
      message.success('Đã xóa khóa học.')
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  return (
    <Card
      title={<Typography.Title level={4} style={{ margin: 0 }}>Quản lý Khóa học & Khung Lộ trình</Typography.Title>}
      extra={
        isAdmin && (
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openModal(null)}>
            Thêm khóa học
          </Button>
        )
      }
    >
      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        columns={[
          { title: 'Mã khóa', dataIndex: 'course_code' },
          { title: 'Tên khóa học', dataIndex: 'name' },
          {
            title: 'Nhóm (Strategy)',
            dataIndex: 'category',
            render: (c) => <Tag color={CATEGORY_META[c]?.color}>{CATEGORY_META[c]?.label || c}</Tag>,
          },
          { title: 'Nhánh lộ trình', dataIndex: 'roadmap_track' },
          { title: 'Chặng', dataIndex: 'level_order' },
          { title: 'Số buổi', dataIndex: 'duration_sessions' },
          { title: 'Chuẩn đầu ra', dataIndex: 'target_cefr_or_band', render: (v) => v || '—' },
          { title: 'Học phí chuẩn', dataIndex: 'standard_tuition_fee', render: formatMoney },
          { title: 'Điểm đạt', dataIndex: 'passing_score' },
          ...(isAdmin
            ? [
                {
                  title: 'Thao tác',
                  render: (_, rec) => (
                    <Space>
                      <Button size="small" icon={<EditOutlined />} onClick={() => openModal(rec)}>
                        Sửa
                      </Button>
                      <Popconfirm title="Xóa khóa học này?" onConfirm={() => onDelete(rec.id)}>
                        <Button size="small" danger icon={<DeleteOutlined />} />
                      </Popconfirm>
                    </Space>
                  ),
                },
              ]
            : []),
        ]}
      />

      <Modal title={editing ? `Cập nhật ${editing.course_code}` : 'Thêm khóa học'} open={open} onCancel={() => setOpen(false)} onOk={() => form.submit()}>
        <Form form={form} layout="vertical" onFinish={onSave}>
          <Form.Item name="course_code" label="Mã khóa học" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="name" label="Tên khóa học" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="category" label="Nhóm chiến lược tính điểm" rules={[{ required: true }]}>
            <Select options={Object.entries(CATEGORY_META).map(([v, m]) => ({ value: v, label: `${m.label} (${m.weights})` }))} />
          </Form.Item>
          <Form.Item name="roadmap_track" label="Nhánh lộ trình" rules={[{ required: true }]}>
            <Input placeholder="IELTS / Giao tiếp / Tiếng Anh thiếu nhi" />
          </Form.Item>
          <Form.Item name="level_order" label="Thứ tự chặng" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="duration_sessions" label="Số buổi học" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="standard_tuition_fee" label="Học phí chuẩn (đ)" rules={[{ required: true }]}>
            <InputNumber min={100000} step={500000} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="passing_score" label="Điểm đạt chuẩn (0-10)" rules={[{ required: true }]}>
            <InputNumber min={0} max={10} step={0.5} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="target_cefr_or_band" label="Mục tiêu chuẩn đầu ra (CEFR / Band)">
            <Input placeholder="VD: CEFR B1 / IELTS 5.5" />
          </Form.Item>
          <Form.Item name="description" label="Mô tả chương trình (ngữ cảnh cho AI tư vấn)">
            <Input.TextArea rows={2} placeholder="Nội dung trọng tâm và đối tượng phù hợp..." />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
