import assert from 'node:assert/strict'
import test from 'node:test'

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
