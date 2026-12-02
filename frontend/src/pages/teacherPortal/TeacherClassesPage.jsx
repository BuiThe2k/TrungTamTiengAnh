import { FileTextOutlined } from '@ant-design/icons'
import { Button, Card, Progress, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { academicApi } from '../../api/endpoints'
import { extractError } from '../../utils/format'

export default function TeacherClassesPage() {
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    setLoading(true)
    academicApi
      .listClasses()
      .then(setRows)
      .catch((err) => message.error(extractError(err)))
      .finally(() => setLoading(false))
  }, [])

  return (
    <Card title={<Typography.Title level={4} style={{ margin: 0 }}>Danh sách Lớp phụ trách</Typography.Title>}>
      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        columns={[
          { title: 'Mã lớp', dataIndex: 'class_code', render: (v) => <b>{v}</b> },
          { title: 'Khóa học', dataIndex: 'course' },
          { title: 'Phòng', dataIndex: 'room' },
          { title: 'Thời gian', render: (_, r) => `${r.start_date} → ${r.end_date}` },
          {
            title: 'Sĩ số',
            render: (_, r) => (
              <Progress percent={Math.round((r.enrolled / Math.max(r.max_students, 1)) * 100)} format={() => `${r.enrolled}/${r.max_students}`} size="small" />
            ),
          },
          { title: 'Trạng thái', dataIndex: 'status', render: (s) => <Tag color="green">{s}</Tag> },
          {
            title: 'Sổ điểm',
            render: (_, r) => (
              <Button size="small" type="primary" icon={<FileTextOutlined />} onClick={() => navigate(`/teacher/gradebook?classId=${r.id}`)}>
                Nhập điểm
              </Button>
            ),
          },
        ]}
      />
    </Card>
  )
}
