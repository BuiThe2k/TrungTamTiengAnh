import { CheckCircleOutlined, ClockCircleOutlined, SyncOutlined } from '@ant-design/icons'
import { Empty, Steps, Tag } from 'antd'

const STATUS_CFG = {
  COMPLETED: { status: 'finish', label: 'Đã hoàn thành', color: 'success', icon: <CheckCircleOutlined /> },
  IN_PROGRESS: { status: 'process', label: 'Đang học', color: 'processing', icon: <SyncOutlined spin /> },
  PLANNED: { status: 'wait', label: 'Dự kiến', color: 'default', icon: <ClockCircleOutlined /> },
}

export default function RoadmapStepper({ steps }) {
  if (!steps || steps.length === 0) {
    return <Empty description='Chưa có lộ trình học tập. Bấm "Sinh lộ trình" để tạo tự động.' />
  }
  return (
    <Steps
      direction="horizontal"
      responsive
      items={steps.map((s) => {
        const cfg = STATUS_CFG[s.status] || STATUS_CFG.PLANNED
        return {
          status: cfg.status,
          icon: cfg.icon,
          title: `Chặng ${s.step}: ${s.course}`,
          description: (
            <div>
              <Tag color={cfg.color}>{cfg.label}</Tag>
              {s.completed_at && (
                <div style={{ fontSize: 12, color: '#64748b', marginTop: 4 }}>
                  Hoàn thành: {new Date(s.completed_at).toLocaleDateString('vi-VN')}
                </div>
              )}
            </div>
          ),
        }
      })}
    />
  )
}
