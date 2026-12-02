import { ArrowLeftOutlined, BulbOutlined, ThunderboltOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Descriptions, Space, Spin, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { academicApi, aiApi } from '../../api/endpoints'
import RoadmapStepper from '../../components/RoadmapStepper'
import { extractError } from '../../utils/format'

export default function StudentRoadmapPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [student, setStudent] = useState(null)
  const [steps, setSteps] = useState([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [advising, setAdvising] = useState(false)
  const [advice, setAdvice] = useState(null)

  const load = async () => {
    setLoading(true)
    try {
      const [s, rm] = await Promise.all([academicApi.getStudent(id), academicApi.getRoadmap(id)])
      setStudent(s)
      setSteps(rm)
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    setAdvice(null)
  }, [id])

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const res = await academicApi.generateRoadmap(id)
      setSteps(res.roadmap)
      if (res.created_steps > 0) {
        message.success(`Đã sinh thêm ${res.created_steps} chặng lộ trình mới.`)
      } else {
        message.info('Lộ trình đã đầy đủ, không tạo trùng dữ liệu (Idempotent).')
      }
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setGenerating(false)
    }
  }

  const handleAdvise = async () => {
    setAdvising(true)
    try {
      setAdvice(await aiApi.roadmapAdvice(id))
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setAdvising(false)
    }
  }

  if (loading) {
    return <Spin style={{ display: 'block', margin: '80px auto' }} size="large" />
  }

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card
        title={
          <Space>
            <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/students')} />
            <Typography.Title level={4} style={{ margin: 0 }}>
              Hồ sơ & Lộ trình Học tập: {student?.full_name}
            </Typography.Title>
          </Space>
        }
        extra={
          <Space>
            <Button icon={<BulbOutlined />} loading={advising} onClick={handleAdvise}>
              Tư vấn AI
            </Button>
            <Button type="primary" icon={<ThunderboltOutlined />} loading={generating} onClick={handleGenerate}>
              Sinh lộ trình tự động
            </Button>
          </Space>
        }
      >
        <Descriptions bordered size="small" column={{ xs: 1, sm: 3 }}>
          <Descriptions.Item label="Mã học viên">{student?.student_code}</Descriptions.Item>
          <Descriptions.Item label="Nhánh mục tiêu">
            <Tag color="cyan">{student?.roadmap_track}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="Điểm đầu vào">{student?.placement_score ?? '—'}</Descriptions.Item>
          <Descriptions.Item label="Mục tiêu">{student?.target_goal || '—'}</Descriptions.Item>
          <Descriptions.Item label="Email">{student?.email}</Descriptions.Item>
          <Descriptions.Item label="Điện thoại">{student?.phone || '—'}</Descriptions.Item>
        </Descriptions>
      </Card>

      {advice && (
        <Alert
          type="info"
          showIcon
          icon={<BulbOutlined />}
          message={`Gợi ý lộ trình (${advice.provider} · ${advice.status})`}
          description={advice.advice}
        />
      )}

      <Card title="Tiến độ từng chặng lộ trình">
        <RoadmapStepper steps={steps} />
      </Card>
    </Space>
  )
}
