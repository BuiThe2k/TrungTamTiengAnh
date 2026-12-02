import { ReloadOutlined, RetweetOutlined, SyncOutlined } from '@ant-design/icons'
import { Button, Card, Input, Select, Space, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { financeApi } from '../../api/endpoints'
import { extractError } from '../../utils/format'

const STATUS_TAG = {
  SENT: { color: 'green', label: 'SENT' },
  FAILED: { color: 'red', label: 'FAILED' },
  PENDING: { color: 'gold', label: 'PENDING' },
  PROCESSING: { color: 'blue', label: 'PROCESSING' },
}

export default function EmailLogsPage() {
  const [rows, setRows] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [statusFilter, setStatusFilter] = useState()
  const [loading, setLoading] = useState(false)

  const load = async (p = page, query = q, st = statusFilter) => {
    setLoading(true)
    try {
      const res = await financeApi.listEmailLogsPaged({
        page: p,
        page_size: 10,
        q: query || undefined,
        status: st || undefined,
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
    load(page, q, statusFilter)
  }, [page, statusFilter])

  const retry = async (id) => {
    try {
      await financeApi.retryEmail(id)
      message.success('Đã đưa email vào hàng đợi gửi lại (HTTP 202).')
      setTimeout(() => load(), 400)
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const recoverStale = async () => {
    try {
      const res = await financeApi.recoverStaleEmails()
      message.info(`Đã chuyển ${res.recovered} email kẹt PENDING quá 10 phút sang FAILED để gửi lại.`)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  return (
    <Card
      title={<Typography.Title level={4} style={{ margin: 0 }}>Nhật ký Gửi Email (Audit Log)</Typography.Title>}
      extra={
        <Space wrap>
          <Input.Search
            allowClear
            placeholder="Tìm người nhận / lỗi SMTP"
            style={{ width: 210 }}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onSearch={(val) => {
              setPage(1)
              load(1, val, statusFilter)
            }}
          />
          <Select
            allowClear
            placeholder="Trạng thái"
            style={{ width: 130 }}
            value={statusFilter}
            onChange={(v) => {
              setPage(1)
              setStatusFilter(v)
            }}
            options={['SENT', 'PROCESSING', 'FAILED', 'PENDING'].map((s) => ({ value: s, label: s }))}
          />
          <Button icon={<SyncOutlined />} onClick={recoverStale}>
            Thu hồi PENDING kẹt
          </Button>
          <Button icon={<ReloadOutlined />} onClick={() => load()}>
            Làm mới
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
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: 'Người nhận', dataIndex: 'recipient' },
          { title: 'Loại email', dataIndex: 'type', render: (t) => <Tag>{t}</Tag> },
          {
            title: 'Trạng thái',
            dataIndex: 'status',
            render: (s) => <Tag color={STATUS_TAG[s]?.color}>{STATUS_TAG[s]?.label || s}</Tag>,
          },
          { title: 'Lỗi SMTP', dataIndex: 'error', render: (e) => e || '—' },
          { title: 'Thời gian tạo', dataIndex: 'created_at', render: (v) => new Date(v).toLocaleString('vi-VN') },
          {
            title: 'Thao tác',
            render: (_, r) =>
              r.status === 'FAILED' ? (
                <Button size="small" type="primary" danger icon={<RetweetOutlined />} onClick={() => retry(r.id)}>
                  Gửi lại
                </Button>
              ) : null,
          },
        ]}
      />
    </Card>
  )
}
