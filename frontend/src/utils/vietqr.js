export const BANK_PAYMENT_CONFIG = {
  bankBin: '970422',
  bankName: 'MB Bank (Ngân hàng TMCP Quân Đội)',
  accountNo: '0332028321',
  accountName: 'BUI VAN ANH THE',
}

function tlv(tag, value) {
  const str = String(value)
  return `${tag}${String(str.length).padStart(2, '0')}${str}`
}

function crc16Ccitt(input) {
  let crc = 0xffff
  for (let i = 0; i < input.length; i += 1) {
    crc ^= input.charCodeAt(i) << 8
    for (let j = 0; j < 8; j += 1) {
      crc = (crc & 0x8000) !== 0 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff
    }
  }
  return crc.toString(16).toUpperCase().padStart(4, '0')
}

export function buildTransferMemo(tuition) {
  const raw = `HP${tuition.id} ${tuition.class_code || ''}`
  return raw.replace(/[^A-Za-z0-9\s-]/g, '').replace(/\s+/g, ' ').trim().slice(0, 50)
}

export function buildVietQrImageUrl({ amount, addInfo }) {
  const amt = Math.max(0, Math.round(Number(amount) || 0))
  const params = new URLSearchParams({
    amount: String(amt),
    addInfo: addInfo || '',
    accountName: BANK_PAYMENT_CONFIG.accountName,
  })
  return `https://img.vietqr.io/image/${BANK_PAYMENT_CONFIG.bankBin}-${BANK_PAYMENT_CONFIG.accountNo}-compact2.png?${params.toString()}`
}

export function buildVietQrPayload({ amount, addInfo }) {
  const amt = Math.max(0, Math.round(Number(amount) || 0))
  const bankInfo = tlv('00', BANK_PAYMENT_CONFIG.bankBin) + tlv('01', BANK_PAYMENT_CONFIG.accountNo)
  const merchant = tlv('00', 'A000000727') + tlv('01', bankInfo) + tlv('02', 'QRIBFTTA')
  const extra = addInfo ? tlv('62', tlv('08', addInfo.slice(0, 50))) : ''
  const body =
    tlv('00', '01') +
    tlv('01', amt > 0 ? '12' : '11') +
    tlv('38', merchant) +
    tlv('53', '704') +
    (amt > 0 ? tlv('54', String(amt)) : '') +
    tlv('58', 'VN') +
    extra +
    '6304'
  return `${body}${crc16Ccitt(body)}`
}
