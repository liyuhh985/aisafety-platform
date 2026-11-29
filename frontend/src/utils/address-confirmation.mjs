const LEGAL_TEXT_RE = /(禁止|不得|擅自|应当|违法|处罚|条例|规定|范围内|法律责任|责令|整改)/
const RELATIVE_OR_PLACEHOLDER_RE = /^(未知|不详|不清楚|没有|无|暂无|这里|那边|附近|楼道|楼下|家门口|小区|现场|隐患点|地址)$/

function asFiniteNumber(value) {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null
  if (typeof value === 'string' && value.trim()) {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? parsed : null
  }
  return null
}

function asText(value) {
  return typeof value === 'string' ? value.trim() : ''
}

function hasFiniteCoordinates(longitude, latitude) {
  return (
    typeof longitude === 'number' && Number.isFinite(longitude)
    && typeof latitude === 'number' && Number.isFinite(latitude)
  )
}

export function canSubmitTask({ address, longitude, latitude } = {}) {
  const text = asText(address)
  if (hasFiniteCoordinates(longitude, latitude)) return true
  if (text.length < 4) return false
  if (LEGAL_TEXT_RE.test(text)) return false
  if (RELATIVE_OR_PLACEHOLDER_RE.test(text)) return false
  return true
}

export function canConfirmAddressSelection({ source = 'none', address, longitude, latitude } = {}) {
  if (source === 'candidate') {
    return asText(address).length > 0 && hasFiniteCoordinates(longitude, latitude)
  }
  if (source === 'model') {
    return canSubmitTask({ address, longitude, latitude })
  }
  return false
}

export function normalizeAddressSelection(candidate) {
  if (!candidate || typeof candidate !== 'object') {
    return { address: '', longitude: null, latitude: null, district: '' }
  }
  const name = asText(candidate.name)
  const baseAddress = asText(candidate.address)
  const address = baseAddress && name && !baseAddress.includes(name)
    ? `${baseAddress} ${name}`
    : (baseAddress || name)
  const location = candidate.location || {}
  const longitude = asFiniteNumber(location.lng ?? candidate.longitude)
  const latitude = asFiniteNumber(location.lat ?? candidate.latitude)
  return {
    address,
    longitude,
    latitude,
    district: asText(candidate.district),
  }
}

export function buildTaskInterruptReply({ decision = 'confirm', requestId = '', draft = {} } = {}) {
  const source = draft && typeof draft === 'object' ? draft : {}
  const longitude = asFiniteNumber(source.longitude)
  const latitude = asFiniteNumber(source.latitude)
  const severityValue = Number(source.severity)
  const severity = Number.isInteger(severityValue) && severityValue >= 0 && severityValue <= 2
    ? severityValue
    : 1
  const address = asText(source.address)
  return {
    decision: decision === 'decline' ? 'decline' : 'confirm',
    request_id: asText(requestId) || asText(source.request_id),
    // task_gate 的地址阶段读取顶层字段；确认阶段同时使用 draft。
    address,
    longitude,
    latitude,
    draft: {
      ...source,
      address,
      longitude,
      latitude,
      severity,
    },
  }
}
