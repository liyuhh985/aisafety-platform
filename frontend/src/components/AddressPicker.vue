<template>
  <Teleport to="body">
    <div v-if="open" class="address-picker-backdrop" @click.self="close">
      <section class="address-picker-modal" role="dialog" aria-modal="true" aria-labelledby="address-picker-title">
        <header class="address-picker-header">
          <div>
            <span class="address-picker-kicker">隐患位置</span>
            <h3 id="address-picker-title">搜索并确认地址</h3>
            <p>搜索道路、小区或地标，选择一条可定位的地址。</p>
          </div>
          <button type="button" class="address-picker-close" aria-label="关闭地址选择" @click="close">×</button>
        </header>

        <div class="address-search-row">
          <input
            ref="inputRef"
            :value="draftAddress"
            type="text"
            class="address-search-input"
            placeholder="搜索地址，例如：三明市三元区东新四路"
            autocomplete="off"
            :disabled="disabled || searching"
            @input="handleInput"
            @keyup.enter="searchAddress"
          />
          <button
            type="button"
            class="address-search-button"
            :disabled="disabled || searching || !draftAddress.trim()"
            aria-label="搜索地址"
            @click="searchAddress"
          >
            {{ searching ? '搜索中…' : '搜索地址' }}
          </button>
        </div>

        <p v-if="needsCandidateSelection" class="address-picker-hint">搜索文字只用于查找，请从下方结果中选择具体地点。</p>
        <p v-if="searchUnavailable" class="address-picker-hint">浏览器地图搜索不可用，已切换服务端搜索；可选候选地址仍可正常使用。</p>
        <p v-else-if="errorMessage" class="address-picker-error">{{ errorMessage }}</p>

        <div class="address-picker-body">
          <div class="address-map-panel">
            <div ref="mapHost" data-testid="address-map" class="address-map"></div>
            <div v-if="!mapReady" class="address-map-state">
              <span>地图可视化暂不可用</span>
              <small>仍可通过右侧候选地址完成选择</small>
            </div>
          </div>

          <div class="address-results-panel">
            <div class="address-results-heading">
              <span>搜索结果</span>
              <span v-if="candidates.length">{{ candidates.length }} 条</span>
            </div>
            <div v-if="candidates.length" class="address-picker-results">
              <button
                v-for="candidate in candidates"
                :key="candidate.id"
                type="button"
                class="address-picker-result"
                :class="{ selected: isSelected(candidate) }"
                @click="selectCandidate(candidate)"
              >
                <span class="address-result-icon">📍</span>
                <span class="address-result-copy">
                  <strong>{{ candidate.name }}</strong>
                  <small>{{ candidate.address || candidate.district || '暂无详细地址' }}</small>
                </span>
              </button>
            </div>
            <div v-else class="address-results-empty">
              <span>输入关键词后搜索地址</span>
              <small>优先展示高德地址候选</small>
            </div>
          </div>
        </div>

        <footer class="address-picker-footer">
          <div class="address-selected-summary">
            <span>当前选择</span>
            <strong>{{ selectedAddress || '尚未选择地址' }}</strong>
            <small v-if="selectedLongitude !== null && selectedLatitude !== null">经纬度 {{ selectedLongitude.toFixed(5) }}, {{ selectedLatitude.toFixed(5) }}</small>
          </div>
          <div class="address-picker-actions">
            <button type="button" class="address-action-cancel" @click="close">取消</button>
            <button type="button" class="address-action-confirm" :disabled="!canUseSelection || disabled" @click="confirmSelection">使用此地址</button>
          </div>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { canConfirmAddressSelection, canSubmitTask, normalizeAddressSelection } from '../utils/address-confirmation.mjs'

const props = defineProps({
  modelValue: { type: String, default: '' },
  longitude: { type: Number, default: null },
  latitude: { type: Number, default: null },
  district: { type: String, default: '' },
  open: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue', 'select', 'close'])

let amapLoader = null
let placeSearch = null
let map = null
let marker = null
const inputRef = ref(null)
const mapHost = ref(null)
const draftAddress = ref(props.modelValue || '')
const selectedAddress = ref(props.modelValue || '')
const selectedLongitude = ref(typeof props.longitude === 'number' ? props.longitude : null)
const selectedLatitude = ref(typeof props.latitude === 'number' ? props.latitude : null)
const selectedDistrict = ref(props.district || '')
const selectionSource = ref(canSubmitTask({ address: props.modelValue, longitude: props.longitude, latitude: props.latitude }) ? 'model' : 'none')
const candidates = ref([])
const searching = ref(false)
const searchUnavailable = ref(false)
const errorMessage = ref('')
const mapReady = ref(false)
const canUseSelection = computed(() => canConfirmAddressSelection({
  source: selectionSource.value,
  address: selectedAddress.value,
  longitude: selectedLongitude.value,
  latitude: selectedLatitude.value,
}))
const needsCandidateSelection = computed(() => selectionSource.value === 'none' && Boolean(draftAddress.value.trim()))

function handleInput(event) {
  draftAddress.value = event.target.value
  selectedAddress.value = ''
  selectedLongitude.value = null
  selectedLatitude.value = null
  selectedDistrict.value = ''
  selectionSource.value = 'none'
  candidates.value = []
  errorMessage.value = ''
}

const DEFAULT_AMAP_KEY = '48713a38a66a06df6b7e8759a3dce2a9'
const DEFAULT_AMAP_SECURITY_CODE = 'c274a4620641cb3df2be0816472d461a'

function loadAmap() {
  if (typeof window === 'undefined') return Promise.reject(new Error('浏览器环境不可用'))
  if (window.AMap) return Promise.resolve(window.AMap)
  if (amapLoader) return amapLoader
  const key = String(import.meta.env.VITE_AMAP_KEY || DEFAULT_AMAP_KEY || '').trim()
  if (!key) return Promise.reject(new Error('未配置高德地图 Key'))
  const securityCode = String(import.meta.env.VITE_AMAP_SECURITY_CODE || DEFAULT_AMAP_SECURITY_CODE || '').trim()
  if (securityCode) window._AMapSecurityConfig = { securityJsCode: securityCode }
  amapLoader = new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = `https://webapi.amap.com/maps?v=2.0&key=${encodeURIComponent(key)}&plugin=AMap.AutoComplete,AMap.PlaceSearch`
    script.async = true
    script.onload = () => window.AMap ? resolve(window.AMap) : reject(new Error('高德地图加载失败'))
    script.onerror = () => reject(new Error('高德地图加载失败'))
    document.head.appendChild(script)
  })
  return amapLoader
}

async function initMap() {
  if (!mapHost.value) return
  try {
    const AMap = await loadAmap()
    if (!map) map = new AMap.Map(mapHost.value, { zoom: 13, center: [117.638, 26.270], mapStyle: 'amap://styles/whitesmoke' })
    mapReady.value = true
    if (selectedLongitude.value !== null && selectedLatitude.value !== null) setMarker(selectedLongitude.value, selectedLatitude.value)
  } catch (error) {
    mapReady.value = false
    console.warn('address map unavailable', error)
  }
}

async function ensureSearch() {
  const AMap = await loadAmap()
  if (!placeSearch) placeSearch = new AMap.PlaceSearch({ pageSize: 8, extensions: 'all' })
  return AMap
}

async function searchPlacesFromBackend(keyword) {
  const token = typeof localStorage !== 'undefined' ? localStorage.getItem('token') : ''
  const response = await fetch(`/api/ai/address/search?keyword=${encodeURIComponent(keyword)}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  if (!response.ok) throw new Error(`地址搜索失败: HTTP ${response.status}`)
  const json = await response.json()
  const payload = json && json.data ? json.data : json
  const items = payload && Array.isArray(payload.items) ? payload.items : []
  return items.map((item, index) => ({ id: item.id || `backend-${index}`, name: item.name || '', address: item.address || '', district: item.district || '', longitude: item.longitude, latitude: item.latitude }))
}

async function searchAddress() {
  const keyword = draftAddress.value.trim()
  if (!keyword || searching.value || props.disabled) return
  searching.value = true
  errorMessage.value = ''
  searchUnavailable.value = false
  candidates.value = []
  let browserError = null
  try {
    await ensureSearch()
    const result = await new Promise((resolve, reject) => {
      placeSearch.search(keyword, (status, response) => {
        if (status === 'complete') resolve(response)
        else reject(new Error(response && response.info ? response.info : '地址搜索失败'))
      })
    })
    const pois = result && result.poiList && Array.isArray(result.poiList.pois) ? result.poiList.pois : []
    candidates.value = pois.map((poi, index) => ({ id: poi.id || `${poi.name || 'poi'}-${index}`, name: poi.name || '', address: poi.address || '', district: poi.adname || poi.cityname || '', location: poi.location || null }))
  } catch (error) { browserError = error }
  if (!candidates.value.length) {
    try { candidates.value = await searchPlacesFromBackend(keyword) }
    catch (backendError) { searchUnavailable.value = true; console.warn('address search unavailable', browserError || backendError) }
  }
  if (!candidates.value.length && !searchUnavailable.value) errorMessage.value = '没有找到匹配地址，请换一个更具体的地名。'
  searching.value = false
}

function isSelected(candidate) { return Boolean(selectedAddress.value) && selectedAddress.value === normalizeAddressSelection(candidate).address }

function setMarker(longitude, latitude) {
  if (!map || !window.AMap) return
  if (marker) map.remove(marker)
  marker = new window.AMap.Marker({ position: [longitude, latitude], map })
  map.setFitView([marker])
}

function selectCandidate(candidate) {
  const normalized = normalizeAddressSelection(candidate)
  if (!normalized.address || normalized.longitude === null || normalized.latitude === null) {
    selectedAddress.value = ''
    selectedLongitude.value = null
    selectedLatitude.value = null
    selectedDistrict.value = ''
    selectionSource.value = 'none'
    errorMessage.value = '该搜索结果缺少可定位坐标，请选择其他地址。'
    return
  }
  selectedAddress.value = normalized.address
  selectedLongitude.value = normalized.longitude
  selectedLatitude.value = normalized.latitude
  selectedDistrict.value = normalized.district
  selectionSource.value = 'candidate'
  draftAddress.value = normalized.address
  errorMessage.value = ''
  setMarker(normalized.longitude, normalized.latitude)
}

function confirmSelection() {
  if (!canUseSelection.value) return
  emit('update:modelValue', selectedAddress.value)
  emit('select', { address: selectedAddress.value, longitude: selectedLongitude.value, latitude: selectedLatitude.value, district: selectedDistrict.value })
  emit('close')
}

function close() { emit('close') }

watch(() => props.open, async (isOpen) => {
  if (!isOpen) return
  draftAddress.value = props.modelValue || ''
  selectedAddress.value = props.modelValue || ''
  selectedLongitude.value = typeof props.longitude === 'number' ? props.longitude : null
  selectedLatitude.value = typeof props.latitude === 'number' ? props.latitude : null
  selectedDistrict.value = props.district || ''
  selectionSource.value = canSubmitTask({ address: props.modelValue, longitude: props.longitude, latitude: props.latitude }) ? 'model' : 'none'
  candidates.value = []
  errorMessage.value = ''
  await nextTick()
  await initMap()
}, { immediate: true })

watch(() => props.modelValue, (value) => { if (props.open) draftAddress.value = value == null ? '' : String(value) })

onBeforeUnmount(() => {
  if (map) map.destroy()
  map = null
  marker = null
  amapLoader = null
  placeSearch = null
})
</script>

<style scoped>
.address-picker-backdrop { position: fixed; inset: 0; z-index: 1000; display: flex; align-items: center; justify-content: center; padding: 24px; background: rgba(15, 23, 42, 0.34); }
.address-picker-modal { width: min(960px, 100%); max-height: min(760px, calc(100vh - 48px)); display: flex; flex-direction: column; gap: 16px; padding: 24px; overflow: hidden; border: 1px solid rgba(255,255,255,.8); border-radius: 24px; background: rgba(255,255,255,.98); box-shadow: 0 28px 80px rgba(15,23,42,.24); }
.address-picker-header, .address-picker-footer, .address-search-row, .address-results-heading, .address-picker-actions, .address-result-copy { display: flex; align-items: center; }
.address-picker-header, .address-picker-footer, .address-results-heading { justify-content: space-between; }
.address-picker-kicker { color: #2563eb; font-size: 11px; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; }
.address-picker-header h3 { margin: 4px 0; color: #0f172a; font-size: 20px; font-weight: 800; }
.address-picker-header p { margin: 0; color: #64748b; font-size: 12px; }
.address-picker-close { width: 34px; height: 34px; border: 1px solid #e2e8f0; border-radius: 50%; background: #fff; color: #64748b; cursor: pointer; font-size: 22px; line-height: 1; }
.address-search-row { gap: 10px; }
.address-search-input { flex: 1; min-width: 0; height: 44px; padding: 0 14px; border: 1px solid #dbe3ef; border-radius: 12px; color: #0f172a; outline: none; transition: border-color .2s, box-shadow .2s; }
.address-search-input:focus { border-color: #60a5fa; box-shadow: 0 0 0 4px rgba(59,130,246,.12); }
.address-search-button, .address-action-confirm { border: 0; border-radius: 12px; background: #1a73e8; box-shadow: 0 8px 18px rgba(37,99,235,.22); color: #fff; cursor: pointer; font-weight: 700; transition: transform .2s, box-shadow .2s, opacity .2s; }
.address-search-button { height: 44px; padding: 0 18px; }
.address-search-button:hover, .address-action-confirm:hover:not(:disabled) { box-shadow: 0 10px 22px rgba(37,99,235,.3); transform: translateY(-1px); }
.address-search-button:disabled, .address-action-confirm:disabled { cursor: not-allowed; opacity: .5; }
.address-picker-hint, .address-picker-error { margin: -6px 0 0; font-size: 12px; }
.address-picker-hint { color: #64748b; }
.address-picker-error { color: #b45309; }
.address-picker-body { min-height: 280px; display: grid; grid-template-columns: minmax(0,1.25fr) minmax(260px,.75fr); gap: 14px; }
.address-map-panel, .address-results-panel { min-height: 280px; overflow: hidden; border: 1px solid #e2e8f0; border-radius: 16px; background: #f8fafc; }
.address-map-panel { position: relative; }
.address-map { width: 100%; height: 100%; min-height: 280px; }
.address-map-state { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; background: #eff6ff; color: #64748b; font-size: 13px; text-align: center; }
.address-map-state small { color: #94a3b8; }
.address-results-panel { display: flex; flex-direction: column; padding: 10px; }
.address-results-heading { padding: 2px 4px 10px; color: #0f172a; font-size: 12px; font-weight: 800; }
.address-results-heading span:last-child { color: #94a3b8; }
.address-picker-results { overflow-y: auto; }
.address-picker-result { display: flex; gap: 9px; width: 100%; padding: 10px; border: 1px solid transparent; border-radius: 10px; background: transparent; color: #0f172a; text-align: left; cursor: pointer; }
.address-picker-result:hover, .address-picker-result.selected { border-color: #bfdbfe; background: #eff6ff; }
.address-result-icon { flex: 0 0 auto; }
.address-result-copy { align-items: flex-start; flex-direction: column; gap: 2px; min-width: 0; }
.address-result-copy strong, .address-result-copy small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; width: 100%; }
.address-result-copy strong { font-size: 13px; }
.address-result-copy small { color: #64748b; font-size: 11px; }
.address-results-empty { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; color: #94a3b8; font-size: 12px; }
.address-results-empty small { color: #cbd5e1; }
.address-picker-footer { gap: 16px; padding-top: 14px; border-top: 1px solid #eef2f7; }
.address-selected-summary { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.address-selected-summary span { color: #94a3b8; font-size: 11px; }
.address-selected-summary strong, .address-selected-summary small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.address-selected-summary strong { color: #0f172a; font-size: 13px; }
.address-selected-summary small { color: #64748b; font-size: 11px; }
.address-picker-actions { gap: 8px; flex: 0 0 auto; }
.address-action-cancel { height: 38px; padding: 0 14px; border: 1px solid #e2e8f0; border-radius: 11px; background: #fff; color: #475569; cursor: pointer; font-weight: 600; }
.address-action-confirm { height: 38px; padding: 0 16px; }
@media (max-width: 720px) { .address-picker-backdrop { padding: 12px; } .address-picker-modal { max-height: calc(100vh - 24px); padding: 18px; } .address-picker-body { grid-template-columns: 1fr; overflow-y: auto; } .address-map-panel, .address-map { min-height: 220px; } .address-picker-footer { align-items: flex-start; flex-direction: column; } .address-picker-actions { width: 100%; } .address-action-cancel, .address-action-confirm { flex: 1; } }
</style>
