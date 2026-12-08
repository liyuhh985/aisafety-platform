import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const srcDir = path.resolve(testDir, '../src')

function collectSourceFiles(dir) {
  const results = []
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      results.push(...collectSourceFiles(full))
    } else if (entry.name.endsWith('.js') || entry.name.endsWith('.vue')) {
      results.push(full)
    }
  }
  return results
}

test('utils/request.js 导出 authorizedFetch 并统一处理 HTTP 401 与业务 code 401', async () => {
  const store = new Map([['token', 'mock-jwt-token']])
  const origLocalStorage = globalThis.localStorage
  const origFetch = globalThis.fetch

  globalThis.localStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  }

  try {
    const { onAuthExpired } = await import('../src/utils/authToken.js')
    const requestModule = await import('../src/utils/request.js')
    const request = requestModule.default
    const { authorizedFetch } = requestModule

    assert.equal(typeof authorizedFetch, 'function', '应导出 authorizedFetch')

    let expiredEvents = 0
    const off = onAuthExpired(() => {
      expiredEvents += 1
    })

    // 1. authorizedFetch 自动附带 Bearer Token，并在 HTTP 401 时触发 notifyAuthExpired
    let capturedHeaders = null
    globalThis.fetch = async (_url, init) => {
      capturedHeaders = init?.headers || {}
      return {
        ok: false,
        status: 401,
        headers: { get: () => 'application/json' },
        json: async () => ({ code: 401, message: 'unauthorized' }),
      }
    }

    const rawResp = await authorizedFetch('/api/ai/assistant/stream', { method: 'POST' })
    assert.equal(rawResp.status, 401)
    assert.equal(capturedHeaders.Authorization, 'Bearer mock-jwt-token')
    assert.equal(expiredEvents, 1, 'authorizedFetch 收到 401 应触发过期事件')

    // 2. skipAuth: true 时不注入 token
    globalThis.fetch = async (_url, init) => {
      capturedHeaders = init?.headers || {}
      return {
        ok: true,
        status: 200,
        headers: { get: () => 'application/json' },
        json: async () => ({ code: 200, data: [] }),
      }
    }
    await authorizedFetch('/api/hazard/map?limit=100', { skipAuth: true })
    assert.equal(capturedHeaders.Authorization, undefined, 'skipAuth 不应注入 Authorization')

    // 3. request.get 收到 HTTP 200 但业务 code === 401 时，同样触发 notifyAuthExpired 并抛出 401 ApiError
    globalThis.fetch = async () => ({
      ok: true,
      status: 200,
      headers: { get: () => 'application/json' },
      json: async () => ({ code: 401, message: '登录凭证已失效' }),
    })

    await assert.rejects(
      () => request.get('/api/hazard/1'),
      (err) => err && err.status === 401 && err.code === 401
    )
    assert.equal(expiredEvents, 2, '业务 code 401 也应触发过期事件')

    off()
  } finally {
    globalThis.localStorage = origLocalStorage
    globalThis.fetch = origFetch
  }
})

test('frontend/src 内不应再存在绕过 request.js 的业务 API 裸 fetch', () => {
  const files = collectSourceFiles(srcDir)
  const offending = []

  for (const fullPath of files) {
    const rel = path.relative(srcDir, fullPath).replace(/\\/g, '/')
    if (rel === 'utils/request.js') continue

    const content = fs.readFileSync(fullPath, 'utf8')
    const lines = content.split(/\r?\n/)
    lines.forEach((line, idx) => {
      if (!/\bfetch\s*\(/.test(line)) return
      // HomeView 本地示例静态图片转 File: fetch(image) 允许保留
      if (rel === 'views/HomeView.vue' && /fetch\s*\(\s*image\s*\)/.test(line)) return
      offending.push(`${rel}:${idx + 1}: ${line.trim()}`)
    })
  }

  assert.deepEqual(offending, [], `仍存在绕过 request.js 的裸 fetch:\n${offending.join('\n')}`)
})
