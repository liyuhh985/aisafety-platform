import { matchHazardFilter } from '../constants/hazardTaxonomy.js'

/**
 * 地图五态统一配置（筛选芯片、地图点位、抽屉标签、信息窗共用同一套色彩与文案）
 */
export const MAP_STATUS_OPTIONS = Object.freeze([
  { val: -1, label: '全部', color: '#64748b', bg: '#f1f5f9', textColor: '#475569' },
  { val: 0, label: '待处理', color: '#64748b', bg: '#f1f5f9', textColor: '#475569' },
  { val: 1, label: '已接单', color: '#1a73e8', bg: '#eff6ff', textColor: '#1d4ed8' },
  { val: 2, label: '整改中', color: '#ea580c', bg: '#fff7ed', textColor: '#c2410c' },
  { val: 3, label: '待验收/已办结', color: '#16a34a', bg: '#f0fdf4', textColor: '#15803d' },
  { val: 4, label: '已驳回', color: '#dc2626', bg: '#fef2f2', textColor: '#dc2626' },
])

const STATUS_META_MAP = new Map(
  MAP_STATUS_OPTIONS.filter((item) => item.val !== -1).map((item) => [item.val, item])
)

export function formatMapStatus(status) {
  const meta = STATUS_META_MAP.get(Number(status))
  return meta ? meta.label : '待处理'
}

export function getMapStatusStyle(status) {
  const meta = STATUS_META_MAP.get(Number(status))
  return meta || STATUS_META_MAP.get(0)
}

function parseCoordinate(value, min, max) {
  if (value === null || value === undefined || value === '') return null
  const num = Number(value)
  if (!Number.isFinite(num) || num === 0) return null
  if (num < min || num > max) return null
  return num
}

/**
 * 归一化公开地图点位字段；缺失或非法坐标不再兜底成假市中心位置
 */
export function normalizeMapHazard(item = {}) {
  const lng = parseCoordinate(item.longitude, -180, 180)
  const lat = parseCoordinate(item.latitude, -90, 90)
  const hasValidLocation = lng !== null && lat !== null
  return {
    id: Number(item.id),
    hazardTypes: item.hazardTypes,
    status: item.status != null ? Number(item.status) : 0,
    district: item.district,
    lng: hasValidLocation ? lng : null,
    lat: hasValidLocation ? lat : null,
    hasValidLocation,
  }
}

export function filterMapHazards(items = [], { status = -1, categoryCode = 'all' } = {}) {
  return items.filter((item) => {
    if (status !== -1 && item.status !== status) {
      return false
    }
    if (categoryCode !== 'all' && !matchHazardFilter(item.hazardTypes, categoryCode)) {
      return false
    }
    return true
  })
}
