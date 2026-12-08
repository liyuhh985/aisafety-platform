import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const srcDir = path.resolve(testDir, '../src')
const mapSource = fs.readFileSync(path.join(srcDir, 'views/MapPage.vue'), 'utf8')

test('mapHazards 工具统一五态色彩文案并严格校验经纬度避免假兜底', async () => {
  const mod = await import('../src/utils/mapHazards.js')
  const {
    MAP_STATUS_OPTIONS,
    formatMapStatus,
    getMapStatusStyle,
    normalizeMapHazard,
    filterMapHazards,
  } = mod

  // 状态 3 在筛选选项、文案格式化、样式映射三处完全统一
  const status3Option = MAP_STATUS_OPTIONS.find((item) => item.val === 3)
  assert.ok(status3Option, '应包含状态 3 筛选选项')
  assert.equal(status3Option.label, '待验收/已办结')
  assert.equal(status3Option.color, '#16a34a')
  assert.equal(formatMapStatus(3), '待验收/已办结')
  assert.equal(getMapStatusStyle(3).color, '#16a34a')

  // 有效坐标保留
  const validItem = normalizeMapHazard({
    id: 101,
    hazardTypes: 'fire/fire_lane_blocked',
    status: 3,
    district: '三元区',
    longitude: '117.6421',
    latitude: 26.2712,
  })
  assert.equal(validItem.hasValidLocation, true)
  assert.equal(validItem.lng, 117.6421)
  assert.equal(validItem.lat, 26.2712)

  // 缺失、零值、非法与越界坐标均不应假兜底为 117.635 / 26.265
  for (const bad of [
    { id: 1, longitude: null, latitude: null },
    { id: 2, longitude: '', latitude: '' },
    { id: 3, longitude: 0, latitude: 0 },
    { id: 4, longitude: 'abc', latitude: 26.2 },
    { id: 5, longitude: 200, latitude: 26.2 },
    { id: 6, longitude: 117.6, latitude: -120 },
  ]) {
    const normalized = normalizeMapHazard(bad)
    assert.equal(normalized.hasValidLocation, false, `id=${bad.id} 应识别为无有效坐标`)
    assert.equal(normalized.lng, null)
    assert.equal(normalized.lat, null)
  }

  // 过滤函数支持状态与类别筛选
  const missingItem = normalizeMapHazard({ id: 102, hazardTypes: 'municipal/manhole_missing', status: 0, district: '沙县区' })
  const filtered = filterMapHazards([validItem, missingItem], { status: 3, categoryCode: 'all' })
  assert.deepEqual(filtered.map((i) => i.id), [101])
})

test('MapPage 修复首屏渲染时机、视角保持、手机端抽屉定位与 emoji 清理', () => {
  // P0: loadDataAndInit 设置 mapInstance 后应立即渲染初始点位
  assert.match(
    mapSource,
    /mapInstance\s*=\s*map[\s\S]{0,160}renderMarkers\(\s*\{\s*fitView:\s*true\s*\}\s*\)/,
    '地图实例化后应立即渲染初始点位，不能只依赖 complete 事件'
  )

  // P1: 筛选操作不得强制 fitView 重置用户视角
  assert.match(mapSource, /function setFilterStatus[\s\S]{0,120}renderMarkers\(\)/)
  assert.match(mapSource, /function setFilterCategory[\s\S]{0,120}renderMarkers\(\)/)
  assert.match(mapSource, /function renderMarkers\(\{\s*fitView\s*=\s*false\s*\}\s*=\s*\{\}\)/)

  // P1: 手机端使用 100dvh 与 fixed 抽屉避让底栏
  assert.match(mapSource, /height:\s*100dvh/, 'map-page 应使用 100dvh 防止移动端溢出')
  assert.match(
    mapSource,
    /@media \(max-width:\s*767px\)[\s\S]*\.hazard-drawer[\s\S]*position:\s*fixed/,
    '移动端抽屉应基于视口 fixed 定位避免被推出屏幕'
  )

  // P1: 去除三明市中心硬编码假经纬度兜底
  assert.doesNotMatch(
    mapSource,
    /Number\(item\.longitude\)\s*\|\|\s*117\.635/,
    '不得把缺失坐标静默兜底到三明市中心'
  )

  // P2: 去除错误遮罩 emoji
  assert.doesNotMatch(mapSource, /⚠️/, '错误遮罩不应使用 emoji ⚠️')
})
