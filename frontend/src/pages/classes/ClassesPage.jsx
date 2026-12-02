import { EditOutlined, PlusOutlined, StopOutlined, SwapOutlined, UserAddOutlined } from '@ant-design/icons'
import {
  Button, Card, DatePicker, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Progress, Select, Space, Spin, Table, Tabs, Tag, Typography, message,
} from 'antd'
import dayjs from 'dayjs'
import { useEffect, useRef, useState } from 'react'
import { academicApi, adminApi, financeApi } from '../../api/endpoints'
import { CATEGORY_META, DAY_LABEL, extractError, formatMoney } from '../../utils/format'

const STATUS_TAG = { OPEN: 'blue', RUNNING: 'green', FINISHED: 'default' }

export default function ClassesPage() {
  const [classes, setClasses] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [courses, setCourses] = useState([])
  const [teachers, setTeachers] = useState([])
  const [rooms, setRooms] = useState([])
  const [students, setStudents] = useState([])
  const [allClasses, setAllClasses] = useState([])
  const [selected, setSelected] = useState(null)
  const [detailsOpen, setDetailsOpen] = useState(false)
  const [detailLoading, setDetailLoading] = useState(false)
  const [gradebook, setGradebook] = useState([])
  const [schedules, setSchedules] = useState([])
  const [tuitions, setTuitions] = useState([])
  const [loading, setLoading] = useState(false)
  const [classModal, setClassModal] = useState(false)
  const [editing, setEditing] = useState(null)
  const [enrollModal, setEnrollModal] = useState(false)
  const [transferTarget, setTransferTarget] = useState(null)
  const [classForm] = Form.useForm()
  const [enrollForm] = Form.useForm()
  const [transferForm] = Form.useForm()
  const detailRequestId = useRef(0)

  const loadBase = async (p = page, query = q) => {
    setLoading(true)
    try {
      const [clsPaged, clsAll, crs, tch, rms, sts] = await Promise.all([
        academicApi.listClassesPaged({ page: p, page_size: 10, q: query || undefined }),
        academicApi.listClasses(),
        academicApi.listCourses(),
        adminApi.listTeachers(),
        academicApi.listRooms(),
        academicApi.listStudents(),
      ])
      setClasses(clsPaged.items)
      setTotal(clsPaged.total)
      setAllClasses(clsAll)
      setCourses(crs)
      setTeachers(tch)
      setRooms(rms)
      setStudents(sts)
      if (selected) {
        const refreshed = clsAll.find((x) => x.id === selected.id)
        if (refreshed) {
          setSelected(refreshed)
          if (detailsOpen) loadClassDetails(refreshed, false)
        } else if (detailsOpen) {
          setDetailsOpen(false)
          setSelected(null)
        }
      }
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setLoading(false)
    }
  }

  const loadClassDetails = async (cls, open = true) => {
    const requestId = detailRequestId.current + 1
    detailRequestId.current = requestId
    setSelected(cls)
    if (open) setDetailsOpen(true)
    setDetailLoading(true)
    setGradebook([])
    setSchedules([])
    setTuitions([])
    try {
      const [gb, sch, tuit] = await Promise.all([
        financeApi.getGradebook(cls.id),
        academicApi.getTimetable({ class_id: cls.id }),
        financeApi.listTuitions(),
      ])
      if (requestId !== detailRequestId.current) return
      setGradebook(gb)
      setSchedules(sch)
      setTuitions(tuit)
    } catch (err) {
      if (requestId === detailRequestId.current) message.error(extractError(err))
    } finally {
      if (requestId === detailRequestId.current) setDetailLoading(false)
    }
  }

  useEffect(() => {
    loadBase(page, q)
  }, [page])

  const openClassModal = (rec = null) => {
    setEditing(rec)
    classForm.resetFields()
    if (rec) {
      classForm.setFieldsValue({ ...rec, dates: [dayjs(rec.start_date), dayjs(rec.end_date)] })
    } else {
      classForm.setFieldsValue({
        max_students: 15,
        status: 'OPEN',
        dates: [dayjs(), dayjs().add(5, 'month')],
      })
    }
    setClassModal(true)
  }

  const saveClass = async (vals) => {
    const payload = {
      class_code: vals.class_code,
      course_id: vals.course_id,
      teacher_id: vals.teacher_id,
      default_room_id: vals.default_room_id,
      start_date: vals.dates[0].format('YYYY-MM-DD'),
      end_date: vals.dates[1].format('YYYY-MM-DD'),
      max_students: vals.max_students,
      status: vals.status,
    }
    try {
      if (editing) {
        await academicApi.updateClass(editing.id, payload)
        message.success('Đã cập nhật lớp học.')
      } else {
        await academicApi.createClass(payload)
        message.success('Đã mở lớp học mới.')
      }
      setClassModal(false)
      loadBase()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const handleEnroll = async (vals) => {
    try {
      await academicApi.enrollStudent(selected.id, {
        student_id: vals.student_id,
        discount_amount: vals.discount_amount || 0,
        due_date: vals.due_date ? vals.due_date.format('YYYY-MM-DD') : null,
      })
      message.success('Ghi danh thành công (đã tạo ghi danh, hóa đơn & bảng điểm).')
      setEnrollModal(false)
      enrollForm.resetFields()
      loadBase()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const handleDrop = async (eid) => {
    try {
      await academicApi.dropEnrollment(eid)
      message.success('Đã hủy ghi danh học viên khỏi lớp.')
      loadBase()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const handleTransfer = async (vals) => {
    try {
      await academicApi.transferEnrollment(transferTarget.enrollment_id, vals.target_class_id)
      message.success('Đã chuyển lớp và chuyển phần học phí đã đóng sang lớp mới.')
      setTransferTarget(null)
      transferForm.resetFields()
      loadBase()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const tuitionByEnroll = Object.fromEntries(tuitions.map((t) => [t.enrollment_id, t]))

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card
        title={<Typography.Title level={4} style={{ margin: 0 }}>Quản lý Lớp học</Typography.Title>}
        extra={
          <Space wrap>
            <Input.Search
              allowClear
              placeholder="Tìm mã lớp / khóa / GV"
              style={{ width: 220 }}
              value={q}
              onChange={(e) => setQ(e.target.value)}
              onSearch={(val) => {
                setPage(1)
                loadBase(1, val)
              }}
            />
            <Button type="primary" icon={<PlusOutlined />} onClick={() => openClassModal(null)}>
              Mở lớp mới
            </Button>
          </Space>
        }
      >
        <Table
          rowKey="id"
          loading={loading}
          dataSource={classes}
          pagination={{ current: page, pageSize: 10, total, onChange: setPage }}
          onRow={(rec) => ({ onClick: () => loadClassDetails(rec), style: { cursor: 'pointer' } })}
          columns={[
            { title: 'Mã lớp', dataIndex: 'class_code', render: (v) => <b>{v}</b> },
            {
              title: 'Khóa học',
              dataIndex: 'course',
              render: (v, r) => (
                <>
                  {v} <Tag color={CATEGORY_META[r.course_category]?.color}>{r.course_category}</Tag>
                </>
              ),
            },
            { title: 'Giảng viên', dataIndex: 'teacher' },
            { title: 'Phòng', dataIndex: 'room' },
            {
              title: 'Sĩ số',
              render: (_, r) => (
                <Progress
                  percent={Math.round((r.enrolled / Math.max(r.max_students, 1)) * 100)}
                  format={() => `${r.enrolled}/${r.max_students}`}
                  size="small"
                  style={{ minWidth: 120 }}
                />
              ),
            },
            { title: 'Trạng thái', dataIndex: 'status', render: (s) => <Tag color={STATUS_TAG[s]}>{s}</Tag> },
            {
              title: '',
              render: (_, rec) => (
                <Space onClick={(e) => e.stopPropagation()}>
                  <Button
                    size="small"
                    loading={detailLoading && selected?.id === rec.id}
                    onClick={() => loadClassDetails(rec)}
                  >
                    Chi tiết
                  </Button>
                  <Button size="small" icon={<EditOutlined />} onClick={() => openClassModal(rec)} />
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Drawer
        title={selected ? `Chi tiết lớp ${selected.class_code} – ${selected.course}` : 'Chi tiết lớp'}
        open={detailsOpen && Boolean(selected)}
        onClose={() => {
          detailRequestId.current += 1
          setDetailsOpen(false)
          setDetailLoading(false)
        }}
        width="min(960px, 100vw)"
        extra={
          selected && (
            <Button
              type="primary"
              icon={<UserAddOutlined />}
              loading={detailLoading}
              onClick={() => setEnrollModal(true)}
            >
              Ghi danh học viên
            </Button>
          )
        }
      >
        <Spin spinning={detailLoading}>
          {selected && (
            <Tabs
              items={[
              {
                key: 'students',
                label: `Học viên (${gradebook.length}/${selected.max_students})`,
                children: (
                  <Table
                    rowKey="enrollment_id"
                    size="small"
                    pagination={false}
                    dataSource={gradebook}
                    columns={[
                      { title: 'Mã HV', dataIndex: 'student_code' },
                      { title: 'Họ tên', dataIndex: 'student' },
                      { title: 'Chuyên cần', render: (_, r) => `${r.attended}/${r.total_sessions}` },
                      {
                        title: 'Học phí',
                        render: (_, r) => {
                          const t = tuitionByEnroll[r.enrollment_id]
                          if (!t) return '—'
                          const color = t.payment_status === 'PAID' ? 'green' : t.is_overdue ? 'red' : 'orange'
                          return <Tag color={color}>{t.is_overdue ? 'Quá hạn' : t.payment_status} ({formatMoney(t.remaining)})</Tag>
                        },
                      },
                      {
                        title: 'Thao tác',
                        render: (_, r) => (
                          <Space>
                            <Button
                              size="small"
                              icon={<SwapOutlined />}
                              onClick={() => {
                                setTransferTarget(r)
                                transferForm.resetFields()
                              }}
                            >
                              Chuyển lớp
                            </Button>
                            <Popconfirm title={`Hủy ghi danh ${r.student}?`} onConfirm={() => handleDrop(r.enrollment_id)}>
                              <Button size="small" danger icon={<StopOutlined />}>
                                Nghỉ học
                              </Button>
                            </Popconfirm>
                          </Space>
                        ),
                      },
                    ]}
                  />
                ),
              },
              {
                key: 'schedules',
                label: `Lịch học (${schedules.length} ca/tuần)`,
                children: (
                  <Table
                    rowKey="id"
                    size="small"
                    pagination={false}
                    dataSource={schedules}
                    columns={[
                      { title: 'Thứ', dataIndex: 'day_of_week', render: (d) => DAY_LABEL[d] || d },
                      { title: 'Khung giờ', render: (_, r) => `${r.start_time} – ${r.end_time}` },
                      { title: 'Phòng', dataIndex: 'room' },
                      { title: 'Giảng viên', dataIndex: 'teacher' },
                    ]}
                  />
                ),
              },
              {
                key: 'grades',
                label: 'Tổng quan điểm',
                children: (
                  <Table
                    rowKey="enrollment_id"
                    size="small"
                    pagination={false}
                    dataSource={gradebook}
                    columns={[
                      { title: 'Học viên', dataIndex: 'student' },
                      { title: 'CC', dataIndex: 'attendance_score' },
                      { title: 'Quiz', dataIndex: 'quiz_score' },
                      { title: 'Giữa kỳ', dataIndex: 'midterm_score' },
                      { title: 'Cuối kỳ', dataIndex: 'final_score' },
                      { title: 'Tổng kết', dataIndex: 'total_score', render: (v) => <b>{v}</b> },
                      { title: 'Xếp loại', dataIndex: 'grade_rank', render: (v) => <Tag color="blue">{v || 'Chưa xếp'}</Tag> },
                    ]}
                  />
                ),
              },
              ]}
            />
          )}
        </Spin>
      </Drawer>

      <Modal title={editing ? `Cập nhật lớp ${editing.class_code}` : 'Mở lớp mới'} open={classModal} onCancel={() => setClassModal(false)} onOk={() => classForm.submit()}>
        <Form form={classForm} layout="vertical" onFinish={saveClass}>
          <Form.Item name="class_code" label="Mã lớp" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="course_id" label="Khóa học" rules={[{ required: true }]}>
            <Select options={courses.map((c) => ({ value: c.id, label: `${c.course_code} – ${c.name}` }))} />
          </Form.Item>
          <Form.Item name="teacher_id" label="Giảng viên" rules={[{ required: true }]}>
            <Select options={teachers.map((t) => ({ value: t.id, label: `${t.full_name} (${t.specialization})` }))} />
          </Form.Item>
          <Form.Item name="default_room_id" label="Phòng học mặc định" rules={[{ required: true }]}>
            <Select options={rooms.map((r) => ({ value: r.id, label: `${r.room_code} (${r.capacity} chỗ – ${r.status})` }))} />
          </Form.Item>
          <Form.Item name="dates" label="Thời gian lớp (Khai giảng – Kết thúc)" rules={[{ required: true }]}>
            <DatePicker.RangePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="max_students" label="Sĩ số tối đa" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="status" label="Trạng thái" rules={[{ required: true }]}>
            <Select options={['OPEN', 'RUNNING', 'FINISHED'].map((s) => ({ value: s, label: s }))} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`Ghi danh học viên vào lớp ${selected?.class_code}`}
        open={enrollModal}
        onCancel={() => setEnrollModal(false)}
        onOk={() => enrollForm.submit()}
      >
        <Form form={enrollForm} layout="vertical" onFinish={handleEnroll} initialValues={{ discount_amount: 0, due_date: dayjs().add(14, 'day') }}>
          <Form.Item name="student_id" label="Học viên" rules={[{ required: true }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={students.map((s) => ({ value: s.id, label: `${s.student_code} – ${s.full_name} (${s.roadmap_track})` }))}
            />
          </Form.Item>
          <Form.Item name="discount_amount" label="Ưu đãi / Học bổng (đ)">
            <InputNumber min={0} step={100000} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="due_date" label="Hạn đóng học phí">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`Chuyển lớp cho ${transferTarget?.student}`}
        open={Boolean(transferTarget)}
        onCancel={() => setTransferTarget(null)}
        onOk={() => transferForm.submit()}
      >
        <Typography.Paragraph type="secondary">
          Học phí đã đóng ở lớp cũ sẽ tự động chuyển thành phần đối trừ cho lớp mới.
        </Typography.Paragraph>
        <Form form={transferForm} layout="vertical" onFinish={handleTransfer}>
          <Form.Item name="target_class_id" label="Chọn lớp đích" rules={[{ required: true }]}>
            <Select
              options={allClasses
                .filter((c) => c.id !== selected?.id && c.status !== 'FINISHED')
                .map((c) => ({ value: c.id, label: `${c.class_code} – ${c.course} (${c.enrolled}/${c.max_students})` }))}
            />
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  )
}
