import { CalendarOutlined, DeleteOutlined, PlusOutlined } from '@ant-design/icons'
import dayGridPlugin from '@fullcalendar/daygrid'
import interactionPlugin from '@fullcalendar/interaction'
import FullCalendar from '@fullcalendar/react'
import timeGridPlugin from '@fullcalendar/timegrid'
import { Button, Card, DatePicker, Divider, Form, Input, Modal, Popconfirm, Select, Space, Table, Tag, TimePicker, Typography, message } from 'antd'
import dayjs from 'dayjs'
import { useEffect, useState } from 'react'
import { academicApi, adminApi } from '../../api/endpoints'
import ConflictAlertModal from '../../components/ConflictAlertModal'
import { useAuth } from '../../context/AuthContext'
import { CATEGORY_META, DAY_OPTIONS, extractError } from '../../utils/format'

export default function TimetablePage({ studentMode = false }) {
  const { user } = useAuth()
  const canEdit = !studentMode && (user?.role === 'ADMIN' || user?.role === 'STAFF')
  const [schedules, setSchedules] = useState([])
  const [classes, setClasses] = useState([])
  const [rooms, setRooms] = useState([])
  const [teachers, setTeachers] = useState([])
  const [filters, setFilters] = useState({ room_id: undefined, teacher_id: undefined, class_id: undefined })
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [exceptions, setExceptions] = useState([])
  const [exType, setExType] = useState('CANCELLED')
  const [conflicts, setConflicts] = useState([])
  const [conflictOpen, setConflictOpen] = useState(false)
  const [form] = Form.useForm()
  const [exForm] = Form.useForm()

  const loadEvents = async (f = filters) => {
    try {
      if (studentMode) {
        setSchedules(await academicApi.myTimetable())
      } else {
        setSchedules(await academicApi.getTimetable(f))
      }
    } catch (err) {
      message.error(extractError(err))
    }
  }

  useEffect(() => {
    loadEvents()
    if (canEdit) {
      Promise.all([academicApi.listClasses(), academicApi.listRooms(), adminApi.listTeachers()])
        .then(([c, r, t]) => {
          setClasses(c)
          setRooms(r)
          setTeachers(t)
        })
        .catch(() => {})
    }
  }, [studentMode])

  const loadExceptions = async (sid) => {
    try {
      setExceptions(await academicApi.listScheduleExceptions(sid))
    } catch {
      setExceptions([])
    }
  }

  const openScheduleModal = (rec = null) => {
    setEditing(rec)
    form.resetFields()
    exForm.resetFields()
    setExType('CANCELLED')
    if (rec) {
      form.setFieldsValue({
        class_id: rec.class_id,
        room_id: rec.room_id,
        day_of_week: rec.day_of_week,
        range: [dayjs(rec.start_time, 'HH:mm'), dayjs(rec.end_time, 'HH:mm')],
      })
      loadExceptions(rec.id)
    } else {
      setExceptions([])
      form.setFieldsValue({
        day_of_week: 2,
        range: [dayjs('18:00', 'HH:mm'), dayjs('19:30', 'HH:mm')],
      })
    }
    setModalOpen(true)
  }

  const saveSchedule = async (vals) => {
    const payload = {
      class_id: vals.class_id,
      room_id: vals.room_id,
      day_of_week: vals.day_of_week,
      start_time: vals.range[0].format('HH:mm:00'),
      end_time: vals.range[1].format('HH:mm:00'),
    }
    try {
      if (editing) {
        await academicApi.updateSchedule(editing.id, payload)
        message.success('Đã cập nhật lịch học.')
      } else {
        await academicApi.createSchedule(payload)
        message.success('Xếp lịch học thành công (không có xung đột).')
      }
      setModalOpen(false)
      loadEvents()
    } catch (err) {
      if (err?.response?.status === 409 && err?.response?.data?.conflicts) {
        setConflicts(err.response.data.conflicts)
        setConflictOpen(true)
      } else {
        message.error(extractError(err))
      }
    }
  }

  const deleteSchedule = async () => {
    if (!editing) return
    try {
      await academicApi.deleteSchedule(editing.id)
      message.success('Đã xóa lịch học.')
      setModalOpen(false)
      loadEvents()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const addException = async (vals) => {
    if (!editing) return
    try {
      await academicApi.addScheduleException(editing.id, {
        original_date: vals.original_date.format('YYYY-MM-DD'),
        exception_type: vals.exception_type,
        new_date: vals.new_date ? vals.new_date.format('YYYY-MM-DD') : null,
        new_start_time: vals.new_range ? vals.new_range[0].format('HH:mm:00') : null,
        new_end_time: vals.new_range ? vals.new_range[1].format('HH:mm:00') : null,
        new_room_id: vals.new_room_id || null,
        reason: vals.reason,
      })
      message.success('Đã lưu ngoại lệ lịch (nghỉ / dạy bù).')
      exForm.resetFields()
      loadExceptions(editing.id)
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const removeException = async (exId) => {
    try {
      await academicApi.deleteScheduleException(exId)
      message.success('Đã xóa ngoại lệ lịch.')
      loadExceptions(editing.id)
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const events = schedules.map((s) => {
    const color = CATEGORY_META[s.course_category]?.color || '#0d6b73'
    return {
      id: String(s.id),
      title: `${s.class_code} · ${s.room} (${s.teacher})`,
      daysOfWeek: [s.fullcalendar_day],
      startTime: s.start_time,
      endTime: s.end_time,
      startRecur: s.start_date,
      endRecur: s.end_date,
      backgroundColor: color,
      borderColor: color,
      extendedProps: s,
    }
  })

  const todayStr = dayjs().format('YYYY-MM-DD')
  const inRange = schedules.some((s) => s.start_date <= todayStr && todayStr <= s.end_date)
  const initialDate = schedules.length > 0 ? (inRange ? todayStr : schedules[0].start_date) : undefined

  return (
    <Card
      title={<Typography.Title level={4} style={{ margin: 0 }}>{studentMode ? 'Thời khóa biểu của tôi' : 'Thời khóa biểu & Xếp lịch'}</Typography.Title>}
      extra={
        <Space wrap>
          {Object.entries(CATEGORY_META).map(([k, m]) => (
            <Tag key={k} color={m.color}>
              {m.label}
            </Tag>
          ))}
          {canEdit && (
            <Button type="primary" icon={<PlusOutlined />} onClick={() => openScheduleModal(null)}>
              Xếp lịch mới
            </Button>
          )}
        </Space>
      }
    >
      {canEdit && (
        <Space wrap style={{ marginBottom: 16 }}>
          <Select
            allowClear
            placeholder="Lọc theo phòng"
            style={{ width: 170 }}
            value={filters.room_id}
            onChange={(v) => {
              const next = { ...filters, room_id: v }
              setFilters(next)
              loadEvents(next)
            }}
            options={rooms.map((r) => ({ value: r.id, label: r.room_code }))}
          />
          <Select
            allowClear
            placeholder="Lọc theo giảng viên"
            style={{ width: 190 }}
            value={filters.teacher_id}
            onChange={(v) => {
              const next = { ...filters, teacher_id: v }
              setFilters(next)
              loadEvents(next)
            }}
            options={teachers.map((t) => ({ value: t.id, label: t.full_name }))}
          />
          <Select
            allowClear
            placeholder="Lọc theo lớp"
            style={{ width: 170 }}
            value={filters.class_id}
            onChange={(v) => {
              const next = { ...filters, class_id: v }
              setFilters(next)
              loadEvents(next)
            }}
            options={classes.map((c) => ({ value: c.id, label: c.class_code }))}
          />
        </Space>
      )}

      <FullCalendar
        plugins={[timeGridPlugin, dayGridPlugin, interactionPlugin]}
        initialView="timeGridWeek"
        initialDate={initialDate}
        firstDay={1}
        slotMinTime="07:00:00"
        slotMaxTime="22:00:00"
        allDaySlot={false}
        height="auto"
        locale="vi"
        headerToolbar={{
          left: 'prev,next today',
          center: 'title',
          right: 'timeGridWeek,dayGridMonth',
        }}
        events={events}
        eventClick={(info) => {
          if (canEdit) openScheduleModal(info.event.extendedProps)
        }}
      />

      <Modal
        width={editing ? 680 : 520}
        title={editing ? `Cập nhật lịch lớp ${editing.class_code}` : 'Xếp lịch học mới'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={[
          editing && (
            <Popconfirm key="del" title="Xóa ca học này?" onConfirm={deleteSchedule}>
              <Button danger icon={<DeleteOutlined />}>
                Xóa ca
              </Button>
            </Popconfirm>
          ),
          <Button key="cancel" onClick={() => setModalOpen(false)}>
            Hủy
          </Button>,
          <Button key="ok" type="primary" onClick={() => form.submit()}>
            {editing ? 'Cập nhật' : 'Kiểm tra & Xếp lịch'}
          </Button>,
        ]}
      >
        <Form form={form} layout="vertical" onFinish={saveSchedule}>
          <Form.Item name="class_id" label="Lớp học" rules={[{ required: true }]}>
            <Select options={classes.map((c) => ({ value: c.id, label: `${c.class_code} – ${c.teacher} (tối đa ${c.max_students})` }))} />
          </Form.Item>
          <Form.Item name="day_of_week" label="Thứ trong tuần" rules={[{ required: true }]}>
            <Select options={DAY_OPTIONS} />
          </Form.Item>
          <Form.Item name="range" label="Khung giờ học" rules={[{ required: true }]}>
            <TimePicker.RangePicker format="HH:mm" style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="room_id" label="Phòng học" rules={[{ required: true }]}>
            <Select options={rooms.map((r) => ({ value: r.id, label: `${r.room_code} (${r.capacity} chỗ – ${r.status})` }))} />
          </Form.Item>
        </Form>

        {editing && (
          <>
            <Divider>
              <CalendarOutlined /> Ngoại lệ lịch (Nghỉ lễ / Dạy bù buổi lẻ)
            </Divider>
            <Form form={exForm} layout="inline" onFinish={addException} initialValues={{ exception_type: 'CANCELLED' }} style={{ rowGap: 8, marginBottom: 12 }}>
              <Form.Item name="original_date" rules={[{ required: true, message: 'Chọn ngày gốc' }]}>
                <DatePicker placeholder="Ngày gốc" />
              </Form.Item>
              <Form.Item name="exception_type">
                <Select
                  style={{ width: 130 }}
                  onChange={setExType}
                  options={[{ value: 'CANCELLED', label: 'Nghỉ buổi' }, { value: 'RESCHEDULED', label: 'Dạy bù' }]}
                />
              </Form.Item>
              {exType === 'RESCHEDULED' && (
                <>
                  <Form.Item name="new_date" rules={[{ required: true, message: 'Ngày bù' }]}>
                    <DatePicker placeholder="Ngày bù" />
                  </Form.Item>
                  <Form.Item name="new_range" rules={[{ required: true, message: 'Giờ bù' }]}>
                    <TimePicker.RangePicker format="HH:mm" />
                  </Form.Item>
                  <Form.Item name="new_room_id">
                    <Select allowClear placeholder="Phòng bù" style={{ width: 120 }} options={rooms.map((r) => ({ value: r.id, label: r.room_code }))} />
                  </Form.Item>
                </>
              )}
              <Form.Item name="reason">
                <Input placeholder="Lý do (vd: Nghỉ lễ)" style={{ width: 150 }} />
              </Form.Item>
              <Form.Item>
                <Button type="dashed" htmlType="submit">
                  Thêm ngoại lệ
                </Button>
              </Form.Item>
            </Form>
            <Table
              rowKey="id"
              size="small"
              pagination={false}
              dataSource={exceptions}
              columns={[
                { title: 'Ngày gốc', dataIndex: 'original_date' },
                {
                  title: 'Loại',
                  dataIndex: 'exception_type',
                  render: (t) => <Tag color={t === 'CANCELLED' ? 'red' : 'blue'}>{t === 'CANCELLED' ? 'Nghỉ' : 'Dạy bù'}</Tag>,
                },
                { title: 'Lịch bù', render: (_, r) => (r.new_date ? `${r.new_date} (${r.new_start_time}-${r.new_end_time}, ${r.new_room || ''})` : '—') },
                { title: 'Lý do', dataIndex: 'reason' },
                {
                  title: '',
                  render: (_, r) => (
                    <Button size="small" danger icon={<DeleteOutlined />} onClick={() => removeException(r.id)} />
                  ),
                },
              ]}
            />
          </>
        )}
      </Modal>

      <ConflictAlertModal open={conflictOpen} messages={conflicts} onClose={() => setConflictOpen(false)} />
    </Card>
  )
}
