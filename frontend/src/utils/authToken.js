/**
 * 登录态与过期判断工具。
 * 只在客户端解码 JWT payload 读取 exp，不校验签名，也不记录 token 内容。
 */

/** 过期检查轮询间隔：30 秒 */
export const AUTH_EXPIRY_CHECK_INTERVAL_MS = 30 * 1000

/**
 * 解码 JWT payload 中的 exp（秒），返回毫秒时间戳。
 * 无 exp、格式错误或非字符串时返回 null，不抛异常。
 */
export function decodeTokenExpMs(token) {
  if (typeof token !== 'string' || !token) return null
  const parts = token.split('.')
  if (parts.length < 2 || !parts[1]) return null
  try {
    const json = atob(parts[1].replace(/-/g, '+').replace(/_/g, '/'))
    const payload = JSON.parse(json)
    const exp = payload && payload.exp
    if (typeof exp !== 'number' || !Number.isFinite(exp)) return null
    return exp * 1000
  } catch (e) {
    return null
  }
}

/**
 * 判断 token 是否已过期。
 * 空 token、非 JWT、无 exp 都返回 false，避免把未登录态误判为过期。
 */
export function isTokenExpired(token, nowMs = Date.now()) {
  const expMs = decodeTokenExpMs(token)
  if (expMs === null) return false
  return expMs <= nowMs
}

/** 读取本地存储的 token；不可用时返回空字符串。 */
export function getStoredToken() {
  try {
    return localStorage.getItem('token') || ''
  } catch (e) {
    return ''
  }
}

/** 本地 token 是否已过期。 */
export function isStoredTokenExpired(nowMs = Date.now()) {
  return isTokenExpired(getStoredToken(), nowMs)
}

const listeners = new Set()

/** 订阅“登录已过期”事件，返回取消订阅函数。 */
export function onAuthExpired(listener) {
  if (typeof listener !== 'function') return () => {}
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/** 通知所有订阅者：登录已过期，需要重新登录。 */
export function notifyAuthExpired() {
  listeners.forEach((listener) => {
    try {
      listener()
    } catch (e) {
      console.error('authExpired listener failed', e)
    }
  })
}