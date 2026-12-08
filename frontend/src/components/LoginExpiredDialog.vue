<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { onAuthExpired } from '../utils/authToken.js'

const router = useRouter()
const route = useRoute()
const visible = ref(false)
let unsubscribe = null

function isLoginPath(path) {
  return typeof path === 'string' && path.startsWith('/login')
}

function show() {
  // 登录页本身不需要再提示；导航提交前浏览器地址可能还是旧值，两处都要看
  if (isLoginPath(route.path) || isLoginPath(window.location.pathname)) return
  visible.value = true
}

// 进入登录页时自动收起，避免遮挡登录表单
watch(() => route.path, (path) => {
  if (isLoginPath(path)) visible.value = false
})

function stay() {
  visible.value = false
}

function goLogin() {
  visible.value = false
  const redirect = route.fullPath && route.fullPath !== '/login' ? route.fullPath : '/'
  router.push('/login?redirect=' + encodeURIComponent(redirect))
}

onMounted(() => {
  unsubscribe = onAuthExpired(show)
})

onBeforeUnmount(() => {
  if (unsubscribe) unsubscribe()
})
</script>

<template>
  <div v-if="visible" class="expired-backdrop" role="dialog" aria-modal="true" aria-labelledby="expired-title">
    <div class="expired-dialog">
      <h2 id="expired-title" class="expired-title">登录已过期</h2>
      <p class="expired-desc">当前登录状态已失效，重新登录后即可继续操作。</p>
      <div class="expired-actions">
        <button type="button" class="expired-btn secondary" @click="stay">留在当前页</button>
        <button type="button" class="expired-btn primary" @click="goLogin">重新登录</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.expired-backdrop {
  position: fixed;
  inset: 0;
  z-index: 10050;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(15, 23, 42, 0.45);
}

.expired-dialog {
  width: 100%;
  max-width: 360px;
  padding: 22px 22px 18px;
  background: #ffffff;
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.18);
}

.expired-title {
  margin: 0 0 8px;
  font-size: 17px;
  font-weight: 600;
  color: #0f172a;
}

.expired-desc {
  margin: 0 0 18px;
  font-size: 14px;
  line-height: 1.6;
  color: #475569;
}

.expired-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.expired-btn {
  padding: 8px 16px;
  font-size: 14px;
  font-weight: 600;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

.expired-btn:focus-visible {
  outline: 2px solid #93c5fd;
  outline-offset: 2px;
}

.expired-btn.primary {
  color: #ffffff;
  background: #1a73e8;
  border: 1px solid #1a73e8;
}

.expired-btn.primary:hover {
  background: #1557b0;
  border-color: #1557b0;
}

.expired-btn.secondary {
  color: #334155;
  background: #ffffff;
  border: 1px solid #cbd5e1;
}

.expired-btn.secondary:hover {
  background: #f8fafc;
  border-color: #94a3b8;
}
</style>