import { DollarOutlined, DownloadOutlined, HistoryOutlined, MailOutlined, PrinterOutlined, RollbackOutlined, StopOutlined } from '@ant-design/icons'
import { Button, Card, Col, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Row, Select, Space, Statistic, Switch, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { financeApi } from '../../api/endpoints'
import { downloadCsv } from '../../utils/exportCsv'
import { extractError, formatMoney } from '../../utils/format'

const TX_TAG = {
  PAYMENT: { color: 'green', label: 'Thu tiền' },
  REFUND: { color: 'orange', label: 'Hoàn phí' },
  VOID: { color: 'red', label: 'Hủy phiếu' },
}

export default function TuitionsPage() {
  const [rows, setRows] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [overdueOnly, setOverdueOnly] = useState(false)
  const [statusFilter, setStatusFilter] = useState()
  const [loading, setLoading] = useState(false)
  const [payTarget, setPayTarget] = useState(null)
  const [refundTarget, setRefundTarget] = useState(null)
  const [drawerTuition, setDrawerTuition] = useState(null)
  const [txs, setTxs] = useState([])
  const [printTx, setPrintTx] = useState(null)
  const [form] = Form.useForm()
  const [refundForm] = Form.useForm()

  const load = async (p = page, query = q, st = statusFilter, od = overdueOnly) => {
    setLoading(true)
    try {
      const res = await financeApi.listTuitionsPaged({
        page: p,
        page_size: 10,
        q: query || undefined,
        payment_status: st || undefined,
        overdue_only: od || undefined,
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
    load(page, q, statusFilter, overdueOnly)
  }, [page, statusFilter, overdueOnly])

  const openPay = (rec) => {
    setPayTarget(rec)
    form.setFieldsValue({ amount: rec.remaining, method: 'TRANSFER', note: '' })
  }

  const submitPay = async (vals) => {
    try {
      const res = await financeApi.payTuition(payTarget.id, vals)
      message.success(`Đã lập phiếu thu ${res.receipt_code}.`)
      setPayTarget(null)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const openRefund = (rec) => {
    setRefundTarget(rec)
    refundForm.setFieldsValue({ amount: rec.paid_amount, method: 'TRANSFER', note: 'Hoàn học phí' })
  }

  const submitRefund = async (vals) => {
    try {
      const res = await financeApi.refundTuition(refundTarget.id, vals)
      message.success(`Đã lập phiếu hoàn ${res.receipt_code}.`)
      setRefundTarget(null)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const openDrawer = async (rec) => {
    setDrawerTuition(rec)
    try {
      setTxs(await financeApi.listTransactions(rec.id))
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const voidTx = async (tx) => {
    try {
      const res = await financeApi.voidTransaction(tx.id, `Hủy phiếu ${tx.receipt_code}`)
      message.success(`Đã hủy phiếu ${tx.receipt_code} (bút toán đối trừ ${res.receipt_code}).`)
      openDrawer(drawerTuition)
      load()
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const printReceipt = (tx) => {
    setPrintTx(tx)
    setTimeout(() => window.print(), 120)
  }

  const sendReminder = async (tid) => {
    try {
      await financeApi.sendTuitionReminder(tid)
      message.success('Đã xếp hàng gửi email nhắc học phí (HTTP 202).')
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const exportCsv = async () => {
    try {
      const all = await financeApi.listTuitions()
      downloadCsv(
        'danh-sach-hoc-phi.csv',
        ['Học viên', 'Lớp', 'Phải đóng', 'Đã đóng', 'Còn nợ', 'Hạn đóng', 'Trạng thái', 'Quá hạn'],
        all.map((t) => [t.student, t.class_code, t.net_amount, t.paid_amount, t.remaining, t.due_date, t.payment_status, t.is_overdue ? 'Quá hạn' : '']),
      )
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const totalNet = rows.reduce((s, r) => s + r.net_amount, 0)
  const totalPaid = rows.reduce((s, r) => s + r.paid_amount, 0)
  const totalRemain = rows.reduce((s, r) => s + r.remaining, 0)

  return (
    <>
      <Space direction="vertical" size="middle" style={{ width: '100%' }} className="no-print">
        <Row gutter={16}>
          <Col xs={24} sm={8}><Card><Statistic title="Phải thu (trang hiện tại)" value={totalNet} formatter={formatMoney} /></Card></Col>
          <Col xs={24} sm={8}><Card><Statistic title="Đã thu (trang hiện tại)" value={totalPaid} formatter={formatMoney} valueStyle={{ color: '#17703f' }} /></Card></Col>
          <Col xs={24} sm={8}><Card><Statistic title="Còn nợ (trang hiện tại)" value={totalRemain} formatter={formatMoney} valueStyle={{ color: '#cf1322' }} /></Card></Col>
        </Row>

        <Card
          title={<Typography.Title level={4} style={{ margin: 0 }}>Quản lý Học phí & Phiếu thu</Typography.Title>}
          extra={
            <Space wrap>
              <Input.Search
                allowClear
                placeholder="Tìm học viên / mã lớp"
                style={{ width: 200 }}
                value={q}
                onChange={(e) => setQ(e.target.value)}
                onSearch={(val) => {
                  setPage(1)
                  load(1, val, statusFilter, overdueOnly)
                }}
              />
              <Select
                allowClear
                placeholder="Trạng thái"
                style={{ width: 140 }}
                value={statusFilter}
                onChange={(v) => {
                  setPage(1)
                  setStatusFilter(v)
                }}
                options={[{ value: 'UNPAID', label: 'Chưa đóng' }, { value: 'PARTIAL', label: 'Một phần' }, { value: 'PAID', label: 'Đã đóng đủ' }]}
              />
              <Space size={4}>
                <span>Chỉ quá hạn:</span>
                <Switch
                  checked={overdueOnly}
                  onChange={(v) => {
                    setPage(1)
                    setOverdueOnly(v)
                  }}
                />
              </Space>
              <Button icon={<DownloadOutlined />} onClick={exportCsv}>
                Xuất CSV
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
              { title: 'Học viên', dataIndex: 'student' },
              { title: 'Lớp', dataIndex: 'class_code' },
              { title: 'Phải đóng', dataIndex: 'net_amount', render: formatMoney },
              { title: 'Đã đóng', dataIndex: 'paid_amount', render: formatMoney },
              { title: 'Còn nợ', dataIndex: 'remaining', render: formatMoney },
              { title: 'Hạn đóng', dataIndex: 'due_date' },
              {
                title: 'Trạng thái',
                render: (_, r) => {
                  if (r.enrollment_status === 'DROPPED') return <Tag>Đã nghỉ lớp</Tag>
                  if (r.payment_status === 'PAID') return <Tag color="green">Đã đóng đủ</Tag>
                  if (r.is_overdue) return <Tag color="red">Quá hạn</Tag>
                  if (r.payment_status === 'PARTIAL') return <Tag color="orange">Đóng một phần</Tag>
                  return <Tag color="gold">Chưa đóng</Tag>
                },
              },
              {
                title: 'Thao tác',
                render: (_, r) => (
                  <Space wrap>
                    {r.remaining > 0 && r.enrollment_status !== 'DROPPED' && (
                      <>
                        <Button size="small" type="primary" icon={<DollarOutlined />} onClick={() => openPay(r)}>
                          Thu tiền
                        </Button>
                        <Button size="small" icon={<MailOutlined />} onClick={() => sendReminder(r.id)}>
                          Nhắc phí
                        </Button>
                      </>
                    )}
                    {r.paid_amount > 0 && (
                      <Button size="small" icon={<RollbackOutlined />} onClick={() => openRefund(r)}>
                        Hoàn phí
                      </Button>
                    )}
                    <Button size="small" icon={<HistoryOutlined />} onClick={() => openDrawer(r)}>
                      Phiếu thu
                    </Button>
                  </Space>
                ),
              },
            ]}
          />
        </Card>

        <Modal title={`Thu học phí – ${payTarget?.student}`} open={Boolean(payTarget)} onCancel={() => setPayTarget(null)} onOk={() => form.submit()}>
          <Typography.Paragraph>
            Còn nợ: <b>{formatMoney(payTarget?.remaining)}</b>
          </Typography.Paragraph>
          <Form form={form} layout="vertical" onFinish={submitPay}>
            <Form.Item name="amount" label="Số tiền thu đợt này (đ)" rules={[{ required: true }]}>
              <InputNumber min={1000} step={100000} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="method" label="Hình thức thanh toán" rules={[{ required: true }]}>
              <Select options={[{ value: 'CASH', label: 'Tiền mặt' }, { value: 'TRANSFER', label: 'Chuyển khoản' }, { value: 'QR', label: 'Quét mã QR' }]} />
            </Form.Item>
            <Form.Item name="note" label="Ghi chú">
              <Input />
            </Form.Item>
          </Form>
        </Modal>

        <Modal title={`Hoàn học phí – ${refundTarget?.student}`} open={Boolean(refundTarget)} onCancel={() => setRefundTarget(null)} onOk={() => refundForm.submit()}>
          <Typography.Paragraph>
            Đã đóng: <b>{formatMoney(refundTarget?.paid_amount)}</b>
          </Typography.Paragraph>
          <Form form={refundForm} layout="vertical" onFinish={submitRefund}>
            <Form.Item name="amount" label="Số tiền hoàn (đ)" rules={[{ required: true }]}>
              <InputNumber min={1000} max={refundTarget?.paid_amount} step={100000} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="method" label="Hình thức hoàn" rules={[{ required: true }]}>
              <Select options={[{ value: 'CASH', label: 'Tiền mặt' }, { value: 'TRANSFER', label: 'Chuyển khoản' }, { value: 'QR', label: 'Quét mã QR' }]} />
            </Form.Item>
            <Form.Item name="note" label="Lý do hoàn phí">
              <Input />
            </Form.Item>
          </Form>
        </Modal>

        <Drawer
          title={`Lịch sử phiếu thu – ${drawerTuition?.student} (${drawerTuition?.class_code})`}
          open={Boolean(drawerTuition)}
          onClose={() => setDrawerTuition(null)}
          width={680}
        >
          <Table
            rowKey="receipt_code"
            size="small"
            pagination={false}
            dataSource={txs}
            columns={[
              { title: 'Mã phiếu', dataIndex: 'receipt_code' },
              {
                title: 'Loại',
                dataIndex: 'tx_type',
                render: (t) => <Tag color={TX_TAG[t]?.color}>{TX_TAG[t]?.label || t}</Tag>,
              },
              { title: 'Số tiền', dataIndex: 'amount', render: formatMoney },
              { title: 'Hình thức', dataIndex: 'method' },
              { title: 'Thời gian', dataIndex: 'paid_at', render: (v) => new Date(v).toLocaleString('vi-VN') },
              {
                title: '',
                render: (_, tx) => (
                  <Space>
                    <Button size="small" icon={<PrinterOutlined />} onClick={() => printReceipt(tx)}>
                      In
                    </Button>
                    {tx.tx_type === 'PAYMENT' && !txs.some((x) => x.void_of_id === tx.id) && (
                      <Popconfirm title={`Hủy phiếu ${tx.receipt_code}?`} onConfirm={() => voidTx(tx)}>
                        <Button size="small" danger icon={<StopOutlined />}>
                          Hủy
                        </Button>
                      </Popconfirm>
                    )}
                  </Space>
                ),
              },
            ]}
          />
        </Drawer>
      </Space>

      {printTx && drawerTuition && (
        <div className="print-only-sheet" style={{ maxWidth: 520, margin: '0 auto', border: '1px solid #333' }}>
          <h2 style={{ textAlign: 'center', margin: '0 0 8px' }}>PHIẾU GIAO DỊCH HỌC PHÍ – TRUNG TÂM ANH NGỮ T&H</h2>
          <p style={{ textAlign: 'center', margin: '0 0 16px' }}>Mã phiếu: <b>{printTx.receipt_code}</b></p>
          <p><b>Học viên:</b> {drawerTuition.student}</p>
          <p><b>Lớp học:</b> {drawerTuition.class_code}</p>
          <p><b>Loại giao dịch:</b> {TX_TAG[printTx.tx_type]?.label || printTx.tx_type}</p>
          <p><b>Số tiền:</b> {formatMoney(printTx.amount)}</p>
          <p><b>Hình thức:</b> {printTx.method}</p>
          <p><b>Thời gian:</b> {new Date(printTx.paid_at).toLocaleString('vi-VN')}</p>
          {printTx.note && <p><b>Ghi chú:</b> {printTx.note}</p>}
          <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 32 }}>
            <span>Người nộp tiền</span>
            <span>Người lập phiếu</span>
          </div>
        </div>
      )}
    </>
  )
}
