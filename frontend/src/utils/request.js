/**
 * 统一网络请求工具封装 (基于原生 Fetch)
 * 具备自动 Token 鉴权注入、Query 参数序列化、401 拦截与响应结果解析能力
 */

import { notifyAuthExpired } from './authToken.js'

class ApiError extends Error {
  constructor(message, status, code, data) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.data = data
  }
}

function readStoredToken() {
  try {
    return typeof localStorage !== 'undefined' ? localStorage.getItem('token') || '' : ''
  } catch (e) {
    return ''
  }
}

/**
 * 带统一鉴权与 401 过期通知的底层 Fetch（供 SSE 流、Blob 等非 JSON 接口使用）
 */
export async function authorizedFetch(url, options = {}) {
  const {
    headers = {},
    skipAuth = false,
    ...fetchOptions
  } = options

  const finalHeaders = { ...headers }
  if (!skipAuth && !finalHeaders['Authorization']) {
    const token = readStoredToken()
    if (token) {
      finalHeaders['Authorization'] = `Bearer ${token}`
    }
  }

  const resp = await fetch(url, {
    ...fetchOptions,
    headers: finalHeaders,
  })

  if (resp.status === 401) {
    notifyAuthExpired()
  }

  return resp
}

/**
 * 基础请求函数
 */
async function request(url, options = {}) {
  const {
    method = 'GET',
    params,
    data,
    headers = {},
    skipAuth = false,
    ...customOptions
  } = options

  // 1. 处理 URL 查询参数
  let finalUrl = url
  if (params && Object.keys(params).length > 0) {
    const query = new URLSearchParams()
    Object.entries(params).forEach(([key, val]) => {
      if (val !== undefined && val !== null && val !== '') {
        query.append(key, String(val))
      }
    })
    const queryString = query.toString()
    if (queryString) {
      finalUrl += (finalUrl.includes('?') ? '&' : '?') + queryString
    }
  }

  // 2. 组装请求头与请求体
  const finalHeaders = {
    ...headers
  }

  let body = undefined
  if (data !== undefined && data !== null) {
    if (data instanceof FormData) {
      body = data
      // FormData 不需要手动设置 Content-Type，浏览器会自动设置 boundary
    } else {
      finalHeaders['Content-Type'] = 'application/json'
      body = JSON.stringify(data)
    }
  }

  // 3. 发起网络请求（统一经过 authorizedFetch 处理 Token 注入与 HTTP 401）
  try {
    const resp = await authorizedFetch(finalUrl, {
      method,
      headers: finalHeaders,
      body,
      skipAuth,
      ...customOptions
    })

    // 401 未授权：authorizedFetch 已触发过期提示，这里直接抛出统一 ApiError
    if (resp.status === 401) {
      throw new ApiError('登录状态已失效，请重新登录', 401, 401, null)
    }

    // 尝试解析 JSON
    let result = null
    const contentType = resp.headers.get('content-type') || ''
    if (contentType.includes('application/json')) {
      result = await resp.json()
    } else {
      result = await resp.text()
    }

    if (result && typeof result === 'object' && result.code === 401) {
      notifyAuthExpired()
      throw new ApiError(result.message || '登录状态已失效，请重新登录', 401, 401, result)
    }

    if (!resp.ok) {
      const errMsg = (result && result.message) || `HTTP 请求错误: ${resp.status}`
      throw new ApiError(errMsg, resp.status, result?.code || resp.status, result)
    }

    return result
  } catch (err) {
    if (err instanceof ApiError) {
      throw err
    }
    throw new ApiError(err.message || '网络连接异常，请检查网络设置', 0, 0, null)
  }
}

export default {
  get(url, params, options = {}) {
    return request(url, { ...options, method: 'GET', params })
  },
  post(url, data, options = {}) {
    return request(url, { ...options, method: 'POST', data })
  },
  put(url, data, options = {}) {
    return request(url, { ...options, method: 'PUT', data })
  },
  delete(url, options = {}) {
    return request(url, { ...options, method: 'DELETE' })
  },
  request
}
