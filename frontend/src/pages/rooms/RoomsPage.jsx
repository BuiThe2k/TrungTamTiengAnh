import { DeleteOutlined, EditOutlined, PlusOutlined } from '@ant-design/icons'
import { Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { academicApi } from '../../api/endpoints'
import { useAuth } from '../../context/AuthContext'
import { extractError } from '../../utils/format'

export default function RoomsPage() {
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
      setRows(await academicApi.listRooms())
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
    form.setFieldsValue(rec || { capacity: 20, status: 'AVAILABLE' })
    setOpen(true)
  }

  const onSave = async (vals) => {
    try {
      if (editing) {
        await academicApi.updateRoom(editing.id, vals)
        message.success('Đã cập nhật phòng học.')
      } else {
        await academicApi.createRoom(vals)
        message.success('Đã thêm phòng học.')
      }
      setOpen(false)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const onDelete = async (id) => {
    try {
      await academicApi.deleteRoom(id)
      message.success('Đã xóa phòng học.')
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  return (
    <Card
      title={<Typography.Title level={4} style={{ margin: 0 }}>Quản lý Phòng học</Typography.Title>}
      extra={
        <Button type="primary" icon={<PlusOutlined />} onClick={() => openModal(null)}>
          Thêm phòng học
        </Button>
      }
    >
      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        columns={[
          { title: 'Mã phòng', dataIndex: 'room_code' },
          { title: 'Sức chứa', dataIndex: 'capacity', render: (c) => `${c} học viên` },
          {
            title: 'Trạng thái',
            dataIndex: 'status',
            render: (s) => <Tag color={s === 'AVAILABLE' ? 'green' : 'red'}>{s === 'AVAILABLE' ? 'Sẵn sàng' : 'Bảo trì'}</Tag>,
          },
          {
            title: 'Thao tác',
            render: (_, rec) => (
              <Space>
                <Button size="small" icon={<EditOutlined />} onClick={() => openModal(rec)}>
                  Sửa
                </Button>
                {isAdmin && (
                  <Popconfirm title="Xóa phòng học này?" onConfirm={() => onDelete(rec.id)}>
                    <Button size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                )}
              </Space>
            ),
          },
        ]}
      />

      <Modal title={editing ? `Sửa phòng ${editing.room_code}` : 'Thêm phòng học'} open={open} onCancel={() => setOpen(false)} onOk={() => form.submit()}>
        <Form form={form} layout="vertical" onFinish={onSave}>
          <Form.Item name="room_code" label="Mã phòng" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="capacity" label="Sức chứa" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="status" label="Trạng thái" rules={[{ required: true }]}>
            <Select options={[{ value: 'AVAILABLE', label: 'Sẵn sàng' }, { value: 'MAINTENANCE', label: 'Bảo trì' }]} />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
