/**
 * 登录过期检查：页面加载、路由切换、按间隔轮询三种时机。
 * 发现本地 token 已过期就通知订阅者，由对话框提示重新登录。
 */
import {
  AUTH_EXPIRY_CHECK_INTERVAL_MS,
  isStoredTokenExpired,
  notifyAuthExpired,
} from './authToken.js'

let timer = null

/**
 * 立即检查一次；已过期时触发通知。
 * pathname 传目标路由，避免导航提交前用旧地址误判。
 */
export function checkAuthExpiry(pathname) {
  if (typeof window === 'undefined') return
  const path = pathname || window.location.pathname
  if (path.startsWith('/login')) return
  if (isStoredTokenExpired()) {
    notifyAuthExpired()
  }
}

/** 启动定时检查，返回停止函数。 */
export function startAuthExpiryWatcher() {
  checkAuthExpiry()
  if (timer !== null) clearInterval(timer)
  timer = setInterval(checkAuthExpiry, AUTH_EXPIRY_CHECK_INTERVAL_MS)
  return stopAuthExpiryWatcher
}

/** 停止定时检查。 */
export function stopAuthExpiryWatcher() {
  if (timer !== null) {
    clearInterval(timer)
    timer = null
  }
}