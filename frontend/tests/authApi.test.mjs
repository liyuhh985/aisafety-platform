import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))

test('注册发码 API 获取挑战并提交一次性验证字段', async () => {
  const origFetch = globalThis.fetch
  let captured = null
  globalThis.fetch = async (url, init) => {
    captured = { url, init }
    return {
      ok: true,
      status: 200,
      headers: { get: () => 'application/json' },
      json: async () => ({ code: 200, message: 'success', data: null }),
    }
  }

  try {
    const { getCaptcha, sendEmailCode } = await import('../src/api/auth.js')

    await getCaptcha()
    assert.equal(captured.url, '/api/auth/captcha')
    assert.equal(captured.init.method, 'GET')

    await sendEmailCode('person@example.com', 'challenge-id', 'AB12')
    assert.equal(captured.url, '/api/auth/code')
    assert.equal(captured.init.method, 'POST')
    assert.deepEqual(JSON.parse(captured.init.body), {
      email: 'person@example.com',
      captchaId: 'challenge-id',
      captchaCode: 'AB12',
    })
  } finally {
    globalThis.fetch = origFetch
  }
})

test('注册页人机验证输入不会阻断后续注册提交', () => {
  const source = fs.readFileSync(
    path.resolve(testDir, '../src/views/LoginView.vue'),
    'utf8',
  )
  const captchaInput = source
    .split(/\r?\n/)
    .find((line) => line.includes('class="form-input captcha-input"'))

  assert.ok(captchaInput, '应存在人机验证输入框')
  assert.ok(!/\brequired\b/.test(captchaInput), '人机验证只在发码时校验，不应给注册表单加 required')
})
