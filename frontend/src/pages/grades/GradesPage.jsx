import { AlertOutlined, BulbOutlined, CheckSquareOutlined, DownloadOutlined, MailOutlined, SaveOutlined } from '@ant-design/icons'
import { Alert, Button, Card, DatePicker, Input, InputNumber, Modal, Select, Space, Table, Tabs, Tag, Typography, message } from 'antd'
import dayjs from 'dayjs'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { academicApi, aiApi, financeApi } from '../../api/endpoints'
import { downloadCsv } from '../../utils/exportCsv'
import { CATEGORY_META, extractError } from '../../utils/format'

const ATT_OPTIONS = [
  { value: 'PRESENT', label: 'Có mặt' },
  { value: 'LATE', label: 'Đi muộn' },
  { value: 'EXCUSED', label: 'Nghỉ có phép' },
  { value: 'ABSENT', label: 'Vắng không phép' },
]

export default function GradesPage() {
  const [searchParams] = useSearchParams()
  const [classes, setClasses] = useState([])
  const [classId, setClassId] = useState()
  const [rows, setRows] = useState([])
  const [edits, setEdits] = useState({})
  const [sessionDate, setSessionDate] = useState(dayjs())
  const [attRows, setAttRows] = useState([])
  const [loading, setLoading] = useState(false)
  const [riskData, setRiskData] = useState(null)
  const [riskLoading, setRiskLoading] = useState(false)

  useEffect(() => {
    academicApi
      .listClasses()
      .then((cls) => {
        setClasses(cls)
        const q = Number(searchParams.get('classId'))
        if (q && cls.some((c) => c.id === q)) setClassId(q)
        else if (cls.length) setClassId(cls[0].id)
      })
      .catch((err) => message.error(extractError(err)))
  }, [])

  const loadGradebook = async (cid = classId) => {
    if (!cid) return
    setLoading(true)
    try {
      const data = await financeApi.getGradebook(cid)
      setRows(data)
      setEdits(
        Object.fromEntries(
          data.map((r) => [
            r.enrollment_id,
            {
              attended: r.attended,
              quiz_score: r.quiz_score,
              midterm_score: r.midterm_score,
              final_score: r.final_score,
              teacher_comment: r.teacher_comment || '',
            },
          ]),
        ),
      )
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setLoading(false)
    }
  }

  const loadSessionAttendance = async (cid = classId, d = sessionDate) => {
    if (!cid || !d) return
    try {
      setAttRows(await financeApi.getClassAttendance(cid, d.format('YYYY-MM-DD')))
    } catch (err) {
      message.error(extractError(err))
    }
  }

  useEffect(() => {
    loadGradebook(classId)
    loadSessionAttendance(classId, sessionDate)
  }, [classId])

  useEffect(() => {
    loadSessionAttendance(classId, sessionDate)
  }, [sessionDate])

  const patchField = (eid, key, val) => {
    setEdits((prev) => ({ ...prev, [eid]: { ...prev[eid], [key]: val } }))
  }

  const saveRow = async (eid) => {
    const e = edits[eid]
    try {
      await financeApi.updateAttendance(eid, { attended_sessions: e.attended })
      await financeApi.updateGrade(eid, {
        quiz_score: e.quiz_score,
        midterm_score: e.midterm_score,
        final_score: e.final_score,
        teacher_comment: e.teacher_comment,
      })
      message.success('Đã lưu chuyên cần & bảng điểm.')
      loadGradebook()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const saveBulkAttendance = async () => {
    try {
      await financeApi.markClassAttendance(classId, {
        session_date: sessionDate.format('YYYY-MM-DD'),
        items: attRows.map((r) => ({ enrollment_id: r.enrollment_id, status: r.status, note: r.note })),
      })
      message.success(`Đã lưu điểm danh ngày ${sessionDate.format('DD/MM/YYYY')} và đồng bộ điểm chuyên cần.`)
      loadGradebook()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const sendEmail = async (payload) => {
    try {
      const res = await financeApi.sendGrades(payload)
      message.success(`Đã xếp hàng gửi ${res.queued} email bảng điểm (HTTP 202).`)
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const suggestComment = async (eid) => {
    try {
      const res = await aiApi.suggestGradeComment(eid)
      patchField(eid, 'teacher_comment', res.suggested_comment)
      message.success('Đã điền gợi ý nhận xét từ AI (có thể chỉnh sửa trước khi Lưu).')
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const analyzeRisk = async () => {
    if (!classId) return
    setRiskLoading(true)
    try {
      setRiskData(await aiApi.classRiskSummary(classId))
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setRiskLoading(false)
    }
  }

  const exportCsv = () => {
    const clsCode = selectedClass?.class_code || 'lop'
    downloadCsv(
      `bang-diem-${clsCode}.csv`,
      ['Mã HV', 'Học viên', 'Chuyên cần', 'Quiz', 'Giữa kỳ', 'Cuối kỳ', 'Tổng kết', 'Xếp loại', 'Nhận xét'],
      rows.map((r) => [
        r.student_code,
        r.student,
        `${r.attended}/${r.total_sessions}`,
        r.quiz_score,
        r.midterm_score,
        r.final_score,
        r.total_score,
        r.grade_rank || '',
        r.teacher_comment || '',
      ]),
    )
  }

  const selectedClass = classes.find((c) => c.id === classId)

  return (
    <Card
      title={<Typography.Title level={4} style={{ margin: 0 }}>Điểm danh & Sổ điểm</Typography.Title>}
      extra={
        <Space wrap>
          <Select
            style={{ width: 240 }}
            value={classId}
            onChange={setClassId}
            options={classes.map((c) => ({ value: c.id, label: `${c.class_code} – ${c.course}` }))}
          />
          {classId && (
            <>
              <Button icon={<AlertOutlined />} loading={riskLoading} onClick={analyzeRisk}>
                Rủi ro lớp (AI)
              </Button>
              <Button icon={<DownloadOutlined />} onClick={exportCsv}>
                Xuất CSV
              </Button>
              <Button type="primary" icon={<MailOutlined />} onClick={() => sendEmail({ class_id: classId })}>
                Gửi Email cả lớp
              </Button>
            </>
          )}
        </Space>
      }
    >
      {selectedClass && (
        <Typography.Paragraph type="secondary">
          Chiến lược tính điểm: <Tag color={CATEGORY_META[selectedClass.course_category]?.color}>{selectedClass.course_category}</Tag>{' '}
          ({CATEGORY_META[selectedClass.course_category]?.weights})
        </Typography.Paragraph>
      )}

      <Tabs
        items={[
          {
            key: 'grades',
            label: 'Sổ điểm & Tổng kết',
            children: (
              <Table
                rowKey="enrollment_id"
                loading={loading}
                dataSource={rows}
                scroll={{ x: 960 }}
                columns={[
                  { title: 'Học viên', dataIndex: 'student', fixed: 'left' },
                  {
                    title: 'Buổi có mặt',
                    render: (_, r) => (
                      <Space size={4}>
                        <InputNumber
                          size="small"
                          min={0}
                          max={r.total_sessions}
                          style={{ width: 64 }}
                          value={edits[r.enrollment_id]?.attended}
                          onChange={(v) => patchField(r.enrollment_id, 'attended', v ?? 0)}
                        />
                        <span>/{r.total_sessions}</span>
                      </Space>
                    ),
                  },
                  {
                    title: 'Quiz',
                    render: (_, r) => (
                      <InputNumber
                        size="small"
                        min={0}
                        max={10}
                        step={0.5}
                        style={{ width: 66 }}
                        value={edits[r.enrollment_id]?.quiz_score}
                        onChange={(v) => patchField(r.enrollment_id, 'quiz_score', v ?? 0)}
                      />
                    ),
                  },
                  {
                    title: 'Giữa kỳ',
                    render: (_, r) => (
                      <InputNumber
                        size="small"
                        min={0}
                        max={10}
                        step={0.5}
                        style={{ width: 66 }}
                        value={edits[r.enrollment_id]?.midterm_score}
                        onChange={(v) => patchField(r.enrollment_id, 'midterm_score', v ?? 0)}
                      />
                    ),
                  },
                  {
                    title: 'Cuối kỳ',
                    render: (_, r) => (
                      <InputNumber
                        size="small"
                        min={0}
                        max={10}
                        step={0.5}
                        style={{ width: 66 }}
                        value={edits[r.enrollment_id]?.final_score}
                        onChange={(v) => patchField(r.enrollment_id, 'final_score', v ?? 0)}
                      />
                    ),
                  },
                  { title: 'Tổng kết', dataIndex: 'total_score', render: (v) => <b>{v}</b> },
                  {
                    title: 'Xếp loại',
                    render: (_, r) => (
                      <Tag color={r.total_score >= r.passing_score ? 'green' : 'red'}>{r.grade_rank || 'Chưa xếp'}</Tag>
                    ),
                  },
                  {
                    title: 'Nhận xét',
                    render: (_, r) => (
                      <Space size={4}>
                        <Input
                          size="small"
                          style={{ minWidth: 160 }}
                          value={edits[r.enrollment_id]?.teacher_comment}
                          onChange={(ev) => patchField(r.enrollment_id, 'teacher_comment', ev.target.value)}
                        />
                        <Button
                          size="small"
                          title="Gợi ý nhận xét bằng AI"
                          icon={<BulbOutlined />}
                          onClick={() => suggestComment(r.enrollment_id)}
                        />
                      </Space>
                    ),
                  },
                  {
                    title: 'Thao tác',
                    render: (_, r) => (
                      <Space>
                        <Button size="small" type="primary" icon={<SaveOutlined />} onClick={() => saveRow(r.enrollment_id)}>
                          Lưu
                        </Button>
                        <Button size="small" icon={<MailOutlined />} onClick={() => sendEmail({ enrollment_id: r.enrollment_id })}>
                          Gửi
                        </Button>
                      </Space>
                    ),
                  },
                ]}
              />
            ),
          },
          {
            key: 'attendance',
            label: 'Điểm danh theo buổi',
            children: (
              <Space direction="vertical" style={{ width: '100%' }}>
                <Space wrap>
                  <span>Ngày học:</span>
                  <DatePicker value={sessionDate} onChange={(d) => d && setSessionDate(d)} />
                  <Button type="primary" icon={<CheckSquareOutlined />} onClick={saveBulkAttendance}>
                    Lưu điểm danh buổi học
                  </Button>
                </Space>
                <Table
                  rowKey="enrollment_id"
                  pagination={false}
                  dataSource={attRows}
                  columns={[
                    { title: 'Mã HV', dataIndex: 'student_code' },
                    { title: 'Họ tên', dataIndex: 'student' },
                    {
                      title: 'Trạng thái',
                      render: (_, r, idx) => (
                        <Select
                          style={{ width: 170 }}
                          value={r.status}
                          options={ATT_OPTIONS}
                          onChange={(val) =>
                            setAttRows((prev) => prev.map((x, i) => (i === idx ? { ...x, status: val } : x)))
                          }
                        />
                      ),
                    },
                    {
                      title: 'Ghi chú',
                      render: (_, r, idx) => (
                        <Input
                          placeholder="Ghi chú buổi học"
                          value={r.note || ''}
                          onChange={(e) =>
                            setAttRows((prev) => prev.map((x, i) => (i === idx ? { ...x, note: e.target.value } : x)))
                          }
                        />
                      ),
                    },
                  ]}
                />
              </Space>
            ),
          },
        ]}
      />

      <Modal
        width={680}
        title={`Phân tích Rủi ro Học tập – ${riskData?.class_code || ''}`}
        open={Boolean(riskData)}
        onCancel={() => setRiskData(null)}
        footer={null}
      >
        {riskData && (
          <Space direction="vertical" style={{ width: '100%' }}>
            <Alert type="info" showIcon message={`Tổng hợp (${riskData.provider} · ${riskData.status})`} description={riskData.summary} />
            <Table
              rowKey="enrollment_id"
              size="small"
              pagination={false}
              dataSource={riskData.students || []}
              columns={[
                { title: 'Học viên', dataIndex: 'student' },
                { title: 'Vắng', dataIndex: 'absences' },
                { title: 'Điểm TK', dataIndex: 'total_score' },
                {
                  title: 'Mức rủi ro',
                  dataIndex: 'risk_level',
                  render: (lv) => <Tag color={lv === 'HIGH' ? 'red' : lv === 'MEDIUM' ? 'orange' : 'green'}>{lv}</Tag>,
                },
                { title: 'Dấu hiệu', dataIndex: 'reasons', render: (rs) => (rs?.length ? rs.join('; ') : 'Ổn định') },
              ]}
            />
          </Space>
        )}
      </Modal>
    </Card>
  )
}
