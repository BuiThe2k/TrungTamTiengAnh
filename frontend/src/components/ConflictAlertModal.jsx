import { WarningOutlined } from '@ant-design/icons'
import { Alert, List, Modal } from 'antd'

export default function ConflictAlertModal({ open, title, messages, onClose }) {
  return (
    <Modal
      open={open}
      onCancel={onClose}
      onOk={onClose}
      cancelButtonProps={{ style: { display: 'none' } }}
      okText="Đã hiểu"
      title={
        <span>
          <WarningOutlined style={{ color: '#cf1322', marginRight: 8 }} />
          {title || 'Phát hiện xung đột xếp lịch (HTTP 409)'}
        </span>
      }
    >
      <Alert
        type="error"
        showIcon
        message="Không thể lưu lịch học do vi phạm ràng buộc:"
        style={{ marginBottom: 12 }}
      />
      <List
        size="small"
        bordered
        dataSource={messages || []}
        renderItem={(item) => <List.Item style={{ color: '#a8071a' }}>• {item}</List.Item>}
      />
    </Modal>
  )
}
