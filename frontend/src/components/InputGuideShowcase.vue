<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'

// 输入引导：只展示“图文输入”这一种能力的两种起手方式。
// 内容全部是本系统的业务示例，动态演示只是展示形式，不是内容照搬。
const emit = defineEmits(['pick'])

const SAMPLES = [
  {
    key: 'text',
    label: '文字描述',
    step: '01',
    headline: '用一两句话说清位置和情况',
    text: '某路段井盖缺失，位于人行道靠近路口，夜间行人容易踏空，需要尽快处置。',
    image: null,
    result: {
      major: '市政设施',
      sub: '井盖缺失/破损',
      severity: '一般',
      address: '待补充：请写出具体路段或地标',
    },
    fill: '某路段井盖缺失，位于人行道靠近路口，夜间行人容易踏空，需要尽快处置。',
  },
  {
    key: 'photo',
    label: '图文上报',
    step: '02',
    headline: '拍照后补充文字，研判更准确',
    text: '消防通道被杂物堆放占用，宽度不足，车辆无法通过。',
    image: '/demo/fire-lane.jpg',
    result: {
      major: '消防安全',
      sub: '消防通道占用',
      severity: '较重',
      address: '已从照片定位推断，请确认具体地址',
    },
    fill: '我拍了一张现场照片，消防通道被杂物堆放占用，请帮我判断隐患类型并给出依据。',
  },
]

const reduceMotion = ref(false)
const active = ref(0)
const phase = ref(0) // 0 空 1 打字中 2 图片 3 研判结果 4 完成
const typed = ref('')
let timers = []
let mq = null

const current = computed(() => SAMPLES[active.value])

function clearTimers() {
  timers.forEach(clearTimeout)
  timers = []
}

function later(fn, ms) {
  timers.push(setTimeout(fn, ms))
}

function play() {
  clearTimers()
  const s = current.value
  if (reduceMotion.value) {
    typed.value = s.text
    phase.value = 4
    return
  }
  phase.value = 1
  typed.value = ''
  let i = 0
  const step = () => {
    if (i < s.text.length) {
      typed.value += s.text[i]
      i += 1
      later(step, 42)
    } else if (s.image) {
      later(() => { phase.value = 2 }, 350)
      later(() => { phase.value = 3 }, 1100)
      later(() => { phase.value = 4 }, 1700)
    } else {
      later(() => { phase.value = 3 }, 350)
      later(() => { phase.value = 4 }, 950)
    }
  }
  step()
}

function choose(i) {
  active.value = i
  play()
}

function useSample() {
  emit('pick', { text: current.value.fill, image: current.value.image })
}

onMounted(() => {
  if (typeof window !== 'undefined' && window.matchMedia) {
    mq = window.matchMedia('(prefers-reduced-motion: reduce)')
    reduceMotion.value = mq.matches
  }
  play()
})

onBeforeUnmount(clearTimers)
</script>

<template>
  <section class="guide-showcase" aria-label="输入方式引导">
    <div class="guide-steps">
      <h2 class="guide-heading">选择一种方式开始上报</h2>
      <p class="guide-sub">描述现场情况，系统会追问缺失信息，确认后再建单。</p>

      <button
        v-for="(s, i) in SAMPLES"
        :key="s.key"
        type="button"
        class="guide-step"
        :class="{ 'is-active': i === active }"
        :aria-pressed="i === active"
        @click="choose(i)"
      >
        <span class="step-no">{{ s.step }}</span>
        <span class="step-label">{{ s.label }}</span>
        <span class="step-headline">{{ s.headline }}</span>
      </button>
    </div>

    <div class="guide-panel">
      <div class="panel-head">
        <span class="panel-title">上报预览</span>
        <span class="panel-tag">{{ current.label }}</span>
      </div>

      <div class="panel-body">
        <div class="input-mock">
          <p class="input-text" :class="{ 'is-empty': !typed }">
            {{ typed || '正在输入…' }}<span v-if="phase === 1 && !reduceMotion" class="caret" aria-hidden="true"></span>
          </p>
          <div v-if="current.image" class="photo-mock" :class="{ 'is-shown': phase >= 2 }">
            <img :src="current.image" :alt="current.label + '示例现场照片'" class="photo-img" loading="lazy" decoding="async" width="600" height="400" />
            <span class="photo-tag">现场照片</span>
          </div>
        </div>

        <div class="result" :class="{ 'is-shown': phase >= 3 }" aria-live="polite">
          <div class="result-row">
            <span class="result-key">隐患类别</span>
            <span class="result-val">{{ current.result.major }} / {{ current.result.sub }}</span>
          </div>
          <div class="result-row">
            <span class="result-key">初判等级</span>
            <span class="result-val">{{ current.result.severity }}</span>
          </div>
          <div class="result-row">
            <span class="result-key">地址</span>
            <span class="result-val">{{ current.result.address }}</span>
          </div>
        </div>
      </div>

      <div class="panel-foot">
        <span class="foot-hint">示例仅填入输入框，不会自动发送</span>
        <button type="button" class="use-btn" :disabled="phase < 4" @click="useSample">
          用这个示例
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.guide-showcase {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
  gap: 24px;
  width: 100%;
  max-width: 920px;
  margin: 0 auto 20px;
  text-align: left;
  box-sizing: border-box;
  min-width: 0;
  flex: 0 1 auto;
  align-self: stretch;
}

.guide-heading {
  font-size: 20px;
  font-weight: 600;
  color: #0f172a;
  letter-spacing: -0.01em;
}

.guide-sub {
  margin: 6px 0 16px;
  font-size: 13px;
  line-height: 1.6;
  color: #64748b;
}

.guide-step {
  display: grid;
  grid-template-columns: auto 1fr;
  column-gap: 10px;
  row-gap: 4px;
  width: 100%;
  margin-bottom: 10px;
  padding: 14px 16px;
  text-align: left;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease;
}

.guide-step:hover {
  border-color: #cbd5e1;
}

.guide-step.is-active {
  border-color: #1a73e8;
  background: #f8fbff;
}

.guide-step:focus-visible,
.use-btn:focus-visible {
  outline: 2px solid #93c5fd;
  outline-offset: 2px;
}

.step-no {
  grid-row: span 2;
  font-family: "Geist Mono", "JetBrains Mono", Consolas, Menlo, monospace;
  font-size: 12px;
  color: #94a3b8;
  font-variant-numeric: tabular-nums;
  padding-top: 2px;
}

.guide-step.is-active .step-no {
  color: #1a73e8;
}

.step-label {
  font-size: 14px;
  font-weight: 600;
  color: #0f172a;
}

.step-headline {
  font-size: 13px;
  color: #64748b;
}

.guide-panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  overflow: hidden;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid #f1f5f9;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.panel-tag {
  font-size: 12px;
  color: #1a73e8;
  background: #eff6ff;
  padding: 2px 8px;
  border-radius: 6px;
}

.panel-body {
  flex: 1;
  padding: 16px;
  min-height: 220px;
}

.input-mock {
  min-height: 84px;
}

.input-text {
  margin: 0;
  font-size: 14px;
  line-height: 1.7;
  color: #0f172a;
  word-break: break-all;
}

.input-text.is-empty {
  color: #94a3b8;
}

.caret {
  display: inline-block;
  width: 2px;
  height: 1em;
  margin-left: 2px;
  vertical-align: -2px;
  background: #1a73e8;
  animation: caret-blink 1s steps(1) infinite;
}

@keyframes caret-blink {
  50% { opacity: 0; }
}

.photo-mock {
  position: relative;
  margin-top: 10px;
  max-width: 132px;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid #e2e8f0;
  background: #f1f5f9;
  opacity: 0;
  transform: translateY(4px);
  transition: opacity 0.3s ease, transform 0.3s ease;
}

.photo-mock.is-shown {
  opacity: 1;
  transform: none;
}

.photo-img {
  display: block;
  width: 100%;
  height: auto;
  aspect-ratio: 3 / 2;
  object-fit: cover;
}

.photo-tag {
  position: absolute;
  left: 6px;
  bottom: 6px;
  font-size: 11px;
  color: #475569;
  background: rgba(255, 255, 255, 0.95);
  padding: 1px 6px;
  border-radius: 4px;
}
.result {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid #f1f5f9;
  opacity: 0;
  transform: translateY(4px);
  transition: opacity 0.3s ease, transform 0.3s ease;
}

.result.is-shown {
  opacity: 1;
  transform: none;
}

.result-row {
  display: flex;
  gap: 12px;
  padding: 4px 0;
  font-size: 13px;
}

.result-key {
  flex: 0 0 72px;
  color: #94a3b8;
}

.result-val {
  color: #0f172a;
}

.panel-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-top: 1px solid #f1f5f9;
}

.foot-hint {
  font-size: 12px;
  color: #94a3b8;
}

.use-btn {
  padding: 7px 14px;
  font-size: 13px;
  font-weight: 600;
  color: #ffffff;
  background: #1a73e8;
  border: 1px solid #1a73e8;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.16s ease;
}

.use-btn:hover:not(:disabled) {
  background: #1557b0;
}

.use-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

@media (max-width: 760px) {
  .guide-showcase {
    grid-template-columns: minmax(0, 1fr);
    max-width: 100%;
    padding: 0 4px;
    box-sizing: border-box;
  }
  .guide-steps,
  .guide-panel {
    min-width: 0;
    width: 100%;
  }
  .panel-foot {
    flex-wrap: wrap;
  }
}

@media (prefers-reduced-motion: reduce) {
  .caret,
  .photo-mock,
  .result {
    animation: none;
    transition: none;
  }
}
</style>