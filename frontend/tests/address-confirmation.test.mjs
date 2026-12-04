import fs from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import test from 'node:test'
import assert from 'node:assert/strict'
import {
  buildTaskInterruptReply,
  canConfirmAddressSelection,
  canSubmitTask,
  normalizeAddressSelection,
} from '../src/utils/address-confirmation.mjs'

test('requires a concrete address or coordinates', () => {
  assert.equal(canSubmitTask({ address: '', longitude: null, latitude: null }), false)
  assert.equal(canSubmitTask({ address: '未知', longitude: null, latitude: null }), false)
  assert.equal(canSubmitTask({ address: '楼道', longitude: null, latitude: null }), false)
  assert.equal(canSubmitTask({ address: '城市道路范围内禁止擅自占用城市', longitude: null, latitude: null }), false)
  assert.equal(canSubmitTask({ address: '三明市梅列区东新四路', longitude: null, latitude: null }), true)
  assert.equal(canSubmitTask({ address: '', longitude: 117.63, latitude: 26.26 }), true)
  assert.equal(canSubmitTask({ address: '', longitude: '117.63', latitude: 26.26 }), false)
})

test('normalizes a selected AMap result without mutating it', () => {
  const candidate = {
    name: '三明万达广场',
    address: '三明市梅列区东新四路',
    location: { lng: '117.63', lat: '26.26' },
    district: '梅列区',
  }
  assert.deepEqual(normalizeAddressSelection(candidate), {
    address: '三明市梅列区东新四路 三明万达广场',
    longitude: 117.63,
    latitude: 26.26,
    district: '梅列区',
  })
  assert.deepEqual(candidate.location, { lng: '117.63', lat: '26.26' })
})

test('failed or empty selections never create a non-empty address', () => {
  assert.deepEqual(normalizeAddressSelection(null), {
    address: '', longitude: null, latitude: null, district: '',
  })
  assert.deepEqual(normalizeAddressSelection({ name: '', address: '', location: null }), {
    address: '', longitude: null, latitude: null, district: '',
  })
})

test('builds the structured confirmation payload with coordinates', () => {
  const reply = buildTaskInterruptReply({
    decision: 'confirm',
    requestId: 'req-1',
    draft: {
      categoryList: ['fire/fire_lane_blocked'],
      address: '三明市梅列区东新四路 1 号',
      longitude: '117.63',
      latitude: '26.26',
      severity: '1',
    },
  })
  assert.equal(reply.decision, 'confirm')
  assert.equal(reply.request_id, 'req-1')
  assert.equal(reply.address, '三明市梅列区东新四路 1 号')
  assert.equal(reply.longitude, 117.63)
  assert.equal(reply.latitude, 26.26)
  assert.equal(reply.draft.longitude, 117.63)
  assert.equal(reply.draft.latitude, 26.26)
  assert.equal(reply.draft.severity, 1)
  assert.equal(reply.draft.address, '三明市梅列区东新四路 1 号')
})


const testDir = path.dirname(fileURLToPath(import.meta.url))
const homeSource = fs.readFileSync(path.resolve(testDir, '../src/views/HomeView.vue'), 'utf8')
const pickerSource = fs.readFileSync(path.resolve(testDir, '../src/components/AddressPicker.vue'), 'utf8')

test('task cards use a searchable address picker and gate submit on valid location', () => {
  assert.match(homeSource, /<AddressPicker/)
  assert.match(homeSource, /@select="onAddressSelected\(msg, \$event\)"/)
  assert.match(homeSource, /!canSubmitTask\(msg\.interrupt\.draft\)/)
  assert.match(homeSource, /buildTaskInterruptReply/)
})


test('address picker falls back to the authenticated backend search proxy', () => {
  assert.match(pickerSource, /\/api\/ai\/address\/search/)
  assert.match(pickerSource, /Authorization/)
  assert.match(pickerSource, /searchPlacesFromBackend/)
})


test('address phase reuses the original task confirmation form', () => {
  assert.match(homeSource, /v-if="hasInterruptDraft\(msg\)"/)
  assert.doesNotMatch(homeSource, /handleAddressSubmit\(msg\)/)
})


test('task card keeps address read-only and opens a visual address modal', () => {
  assert.match(homeSource, /address-readonly/)
  assert.match(homeSource, /openAddressPicker/)
  assert.doesNotMatch(homeSource, /v-model="msg\.interrupt\.draft\.address"/)
  assert.match(pickerSource, /address-picker-modal/)
  assert.match(pickerSource, /data-testid="address-map"/)
  assert.match(pickerSource, /role="dialog"/)
})


test('search text only becomes usable after an explicit coordinate-backed candidate selection', () => {
  assert.equal(canConfirmAddressSelection({
    source: 'none',
    address: '三明市三元区东新四路',
    longitude: null,
    latitude: null,
  }), false)
  assert.equal(canConfirmAddressSelection({
    source: 'candidate',
    address: '东新四路',
    longitude: null,
    latitude: null,
  }), false)
  assert.equal(canConfirmAddressSelection({
    source: 'candidate',
    address: '东新四路',
    longitude: 117.638652,
    latitude: 26.270497,
  }), true)
})

test('a valid model-extracted address remains usable without opening search', () => {
  assert.equal(canConfirmAddressSelection({
    source: 'model',
    address: '三明市三元区东新四路 1 号',
    longitude: null,
    latitude: null,
  }), true)
  assert.equal(canConfirmAddressSelection({
    source: 'model',
    address: '未知',
    longitude: null,
    latitude: null,
  }), false)
})

test('address picker separates the search query from the selected place', () => {
  assert.match(pickerSource, /selectionSource/)
  assert.match(pickerSource, /canConfirmAddressSelection/)
  assert.match(pickerSource, /selectionSource\.value = 'none'/)
  assert.match(pickerSource, /selectionSource\.value = 'candidate'/)
})

test('task card labels search-selected addresses without calling them model output', () => {
  assert.match(homeSource, /addressSource/)
  assert.match(homeSource, /draft\.addressSource = 'candidate'/)
  assert.match(homeSource, /搜索选择地址/)
  assert.match(homeSource, /模型识别地址/)
})
