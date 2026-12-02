import { DownloadOutlined, MailOutlined } from '@ant-design/icons'
import { Button, Card, Col, Progress, Row, Select, Space, Spin, Statistic, Table, Tag, Typography, message } from 'antd'
import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { financeApi } from '../../api/endpoints'
import { downloadCsv } from '../../utils/exportCsv'
import { extractError, formatMoney } from '../../utils/format'

const PIE_COLORS = ['#17703f', '#0d6b73', '#2f6fb0', '#b7791f', '#b3261e']

export default function DashboardPage() {
  const currentYear = new Date().getFullYear()
  const yearOptions = [currentYear - 1, currentYear, currentYear + 1].map((y) => ({ value: y, label: `Năm ${y}` }))
  const [year, setYear] = useState(currentYear)
  const [summary, setSummary] = useState(null)
  const [revenue, setRevenue] = useState([])
  const [loading, setLoading] = useState(true)

  const load = async (y) => {
    setLoading(true)
    try {
      const [s, r] = await Promise.all([financeApi.dashboardSummary(), financeApi.revenueMonthly(y)])
      setSummary(s)
      setRevenue(r.map((x) => ({ ...x, name: `T${x.month}` })))
    } catch (err) {
      message.error(extractError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load(year)
  }, [year])

  const remind = async (tuitionId) => {
    try {
      await financeApi.sendTuitionReminder(tuitionId)
      message.success('Đã xếp hàng gửi email nhắc học phí (HTTP 202).')
    } catch (err) {
      message.error(extractError(err))
    }
  }

  const exportRevenue = () => {
    downloadCsv(
      `doanh-thu-${year}.csv`,
      ['Tháng', 'Thực thu (VND)'],
      revenue.map((r) => [`Tháng ${r.month}`, r.revenue]),
    )
  }

  if (loading && !summary) {
    return <Spin style={{ display: 'block', margin: '80px auto' }} size="large" />
  }

  const pieData = Object.entries(summary?.grade_distribution || {}).map(([name, value]) => ({ name, value }))

  return (
    <div>
      <Typography.Title level={4} style={{ marginTop: 0 }}>Dashboard Thống kê Quản trị</Typography.Title>
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card><Statistic title="Thực thu tháng này" value={summary?.revenue_this_month || 0} formatter={formatMoney} valueStyle={{ color: '#17703f' }} /></Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card><Statistic title="Công nợ còn lại" value={summary?.total_outstanding || 0} formatter={formatMoney} valueStyle={{ color: '#cf1322' }} /></Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card><Statistic title="Học viên đang học" value={summary?.active_students || 0} /></Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card><Statistic title="Lớp đang mở / vận hành" value={summary?.open_classes || 0} /></Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={14}>
          <Card
            title="Doanh thu thực thu theo tháng"
            extra={
              <Space>
                <Select value={year} onChange={setYear} options={yearOptions} style={{ width: 110 }} />
                <Button icon={<DownloadOutlined />} onClick={exportRevenue}>
                  Xuất CSV
                </Button>
              </Space>
            }
          >
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={revenue}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis tickFormatter={(v) => `${(v / 1e6).toFixed(1)}tr`} />
                <Tooltip formatter={(v) => formatMoney(v)} />
                <Bar dataKey="revenue" name="Thực thu" fill="#0d6b73" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title="Phổ điểm tổng kết">
            {pieData.length === 0 ? (
              <Typography.Text type="secondary">Chưa có dữ liệu điểm.</Typography.Text>
            ) : (
              <ResponsiveContainer width="100%" height={280}>
                <PieChart>
                  <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={90} label>
                    {pieData.map((_, i) => (
                      <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            )}
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={14}>
          <Card title="Công nợ học phí quá hạn">
            <Table
              rowKey="tuition_id"
              size="small"
              pagination={{ pageSize: 5 }}
              dataSource={summary?.overdue || []}
              columns={[
                { title: 'Học viên', dataIndex: 'student' },
                { title: 'Lớp', dataIndex: 'class' },
                { title: 'Còn nợ', dataIndex: 'remaining', render: formatMoney },
                { title: 'Hạn đóng', dataIndex: 'due_date', render: (d) => <Tag color="red">{d} (Quá hạn)</Tag> },
                {
                  title: '',
                  render: (_, r) => (
                    <Button size="small" icon={<MailOutlined />} onClick={() => remind(r.tuition_id)}>
                      Nhắc phí
                    </Button>
                  ),
                },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title="Tỷ lệ lấp đầy lớp học">
            <Table
              rowKey="class"
              size="small"
              pagination={false}
              dataSource={summary?.class_fill || []}
              columns={[
                { title: 'Lớp', dataIndex: 'class' },
                {
                  title: 'Sĩ số',
                  render: (_, r) => (
                    <Progress percent={Math.round((r.enrolled / Math.max(r.max, 1)) * 100)} format={() => `${r.enrolled}/${r.max}`} size="small" />
                  ),
                },
              ]}
            />
          </Card>
        </Col>
      </Row>
    </div>
  )
}
