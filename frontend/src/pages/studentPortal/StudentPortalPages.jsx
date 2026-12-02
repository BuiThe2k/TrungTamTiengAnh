import { BulbOutlined, CopyOutlined, QrcodeOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Descriptions, Modal, QRCode, Space, Spin, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { academicApi, aiApi } from '../../api/endpoints'
import RoadmapStepper from '../../components/RoadmapStepper'
import { extractError, formatMoney } from '../../utils/format'
import {
  BANK_PAYMENT_CONFIG,
  buildTransferMemo,
  buildVietQrImageUrl,
  buildVietQrPayload,
} from '../../utils/vietqr'

export function StudentMyRoadmapPage() {
  const [steps, setSteps] = useState([])
  const [loading, setLoading] = useState(true)
  const [advising, setAdvising] = useState(false)
  const [advice, setAdvice] = useState(null)

  useEffect(() => {
    academicApi
      .myRoadmap()
      .then(setSteps)
      .catch((err) => message.error(extractError(err)))
      .finally(() => setLoading(false))
  }, [])

  const askAi = async () => {
    setAdvising(true)
    try {
      setAdvice(await aiApi.myRoadmapAdvice())
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setAdvising(false)
    }
  }

  if (loading) return <Spin style={{ display: 'block', margin: '80px auto' }} size="large" />
  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card
        title={<Typography.Title level={4} style={{ margin: 0 }}>Lộ trình Học tập của tôi</Typography.Title>}
        extra={
          <Button icon={<BulbOutlined />} loading={advising} onClick={askAi}>
            Tư vấn lộ trình (AI)
          </Button>
        }
      >
        {advice && (
          <Alert
            type="info"
            showIcon
            style={{ marginBottom: 16 }}
            message={`Gợi ý lộ trình (${advice.provider})`}
            description={advice.advice}
          />
        )}
        <RoadmapStepper steps={steps} />
      </Card>
    </Space>
  )
}

export function StudentMyGradesPage() {
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    academicApi
      .myGrades()
      .then(setRows)
      .catch((err) => message.error(extractError(err)))
      .finally(() => setLoading(false))
  }, [])

  return (
    <Card title={<Typography.Title level={4} style={{ margin: 0 }}>Bảng điểm & Nhận xét Giảng viên</Typography.Title>}>
      <Table
        rowKey="enrollment_id"
        loading={loading}
        dataSource={rows}
        columns={[
          { title: 'Lớp', dataIndex: 'class', render: (v) => <b>{v}</b> },
          { title: 'Chuyên cần', render: (_, r) => `${r.attended}/${r.total_sessions} (${r.attendance_score})` },
          { title: 'Quiz', dataIndex: 'quiz_score' },
          { title: 'Giữa kỳ', dataIndex: 'midterm_score' },
          { title: 'Cuối kỳ', dataIndex: 'final_score' },
          { title: 'Tổng kết', dataIndex: 'total_score', render: (v) => <b>{v}</b> },
          {
            title: 'Xếp loại',
            render: (_, r) => <Tag color={r.total_score >= r.passing_score ? 'green' : 'orange'}>{r.grade_rank || 'Chưa có'}</Tag>,
          },
          { title: 'Nhận xét giảng viên', dataIndex: 'teacher_comment', render: (c) => c || '—' },
        ]}
      />
    </Card>
  )
}

export function StudentMyTuitionsPage() {
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(true)
  const [qrTuition, setQrTuition] = useState(null)
  const [qrImgFailed, setQrImgFailed] = useState(false)

  useEffect(() => {
    academicApi
      .myTuitions()
      .then(setRows)
      .catch((err) => message.error(extractError(err)))
      .finally(() => setLoading(false))
  }, [])

  const openQr = (rec) => {
    setQrImgFailed(false)
    setQrTuition(rec)
  }

  const copyText = async (label, value) => {
    try {
      await navigator.clipboard?.writeText(String(value))
      message.success(`Đã sao chép ${label}.`)
    } catch {
      message.info(`${label}: ${value}`)
    }
  }

  const qrMemo = qrTuition ? buildTransferMemo(qrTuition) : ''
  const qrAmount = qrTuition ? Math.max(0, Math.round(Number(qrTuition.remaining) || 0)) : 0
  const qrImgUrl = qrTuition ? buildVietQrImageUrl({ amount: qrAmount, addInfo: qrMemo }) : ''
  const qrPayload = qrTuition ? buildVietQrPayload({ amount: qrAmount, addInfo: qrMemo }) : ''

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card title={<Typography.Title level={4} style={{ margin: 0 }}>Học phí & Lịch sử Phiếu thu của tôi</Typography.Title>}>
        <Table
          rowKey="id"
          loading={loading}
          dataSource={rows}
          expandable={{
            expandedRowRender: (rec) => (
              <Table
                rowKey="receipt_code"
                size="small"
                pagination={false}
                dataSource={rec.transactions || []}
                columns={[
                  { title: 'Mã phiếu thu', dataIndex: 'receipt_code' },
                  { title: 'Số tiền', dataIndex: 'amount', render: formatMoney },
                  { title: 'Hình thức', dataIndex: 'method' },
                  { title: 'Ngày thu', dataIndex: 'paid_at', render: (v) => new Date(v).toLocaleString('vi-VN') },
                ]}
              />
            ),
          }}
          columns={[
            { title: 'Lớp', dataIndex: 'class_code', render: (v) => <b>{v}</b> },
            { title: 'Phải đóng', dataIndex: 'net_amount', render: formatMoney },
            { title: 'Đã đóng', dataIndex: 'paid_amount', render: formatMoney },
            { title: 'Còn nợ', dataIndex: 'remaining', render: formatMoney },
            { title: 'Hạn đóng', dataIndex: 'due_date' },
            {
              title: 'Trạng thái',
              render: (_, r) =>
                r.payment_status === 'PAID' ? (
                  <Tag color="green">Đã đóng đủ</Tag>
                ) : r.is_overdue ? (
                  <Tag color="red">Quá hạn</Tag>
                ) : (
                  <Tag color="orange">{r.payment_status}</Tag>
                ),
            },
            {
              title: 'Thanh toán',
              render: (_, r) =>
                Number(r.remaining) > 0 && r.payment_status !== 'PAID' ? (
                  <Button type="primary" size="small" icon={<QrcodeOutlined />} onClick={() => openQr(r)}>
                    Thanh toán QR
                  </Button>
                ) : (
                  '—'
                ),
            },
          ]}
        />
      </Card>

      <Modal
        title={qrTuition ? `Thanh toán VietQR – Lớp ${qrTuition.class_code}` : 'Thanh toán VietQR'}
        open={Boolean(qrTuition)}
        onCancel={() => setQrTuition(null)}
        footer={[
          <Button key="close" onClick={() => setQrTuition(null)}>
            Đóng
          </Button>,
        ]}
        width={480}
      >
        {qrTuition && (
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            <div style={{ textAlign: 'center' }}>
              {!qrImgFailed ? (
                <img
                  src={qrImgUrl}
                  alt="Mã VietQR thanh toán học phí"
                  style={{ maxWidth: 280, width: '100%', borderRadius: 8, border: '1px solid #f0f0f0' }}
                  onError={() => setQrImgFailed(true)}
                />
              ) : (
                <div style={{ display: 'inline-block', padding: 12, background: '#fff', border: '1px solid #f0f0f0', borderRadius: 8 }}>
                  <QRCode value={qrPayload} size={220} />
                </div>
              )}
            </div>

            <Descriptions bordered size="small" column={1}>
              <Descriptions.Item label="Ngân hàng">{BANK_PAYMENT_CONFIG.bankName}</Descriptions.Item>
              <Descriptions.Item label="Số tài khoản">
                <Space>
                  <b>{BANK_PAYMENT_CONFIG.accountNo}</b>
                  <Button size="small" icon={<CopyOutlined />} onClick={() => copyText('số tài khoản', BANK_PAYMENT_CONFIG.accountNo)}>
                    Copy
                  </Button>
                </Space>
              </Descriptions.Item>
              <Descriptions.Item label="Chủ tài khoản">
                <b>{BANK_PAYMENT_CONFIG.accountName}</b>
              </Descriptions.Item>
              <Descriptions.Item label="Số tiền cần đóng">
                <Space>
                  <b style={{ color: '#cf1322' }}>{formatMoney(qrAmount)}</b>
                  <Button size="small" icon={<CopyOutlined />} onClick={() => copyText('số tiền', qrAmount)}>
                    Copy
                  </Button>
                </Space>
              </Descriptions.Item>
              <Descriptions.Item label="Nội dung chuyển khoản">
                <Space>
                  <code>{qrMemo}</code>
                  <Button size="small" icon={<CopyOutlined />} onClick={() => copyText('nội dung chuyển khoản', qrMemo)}>
                    Copy
                  </Button>
                </Space>
              </Descriptions.Item>
            </Descriptions>

            <Alert
              type="info"
              showIcon
              message="Mở ứng dụng ngân hàng và quét mã QR để tự động điền đúng số tiền & nội dung. Sau khi chuyển khoản thành công, giáo vụ sẽ xác nhận và xuất phiếu thu trên hệ thống."
            />
          </Space>
        )}
      </Modal>
    </Space>
  )
}
