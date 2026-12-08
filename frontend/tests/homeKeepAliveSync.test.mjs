import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const srcDir = path.resolve(testDir, '../src')
const read = (rel) => fs.readFileSync(path.join(srcDir, rel), 'utf8')

test('HomeView 在 keep-alive 激活与 storage 变更时同步登录态', () => {
  const homeSource = read('views/HomeView.vue')
  assert.match(homeSource, /\bonActivated\b/, 'HomeView 应监听 onActivated 以修复 keep-alive 登录态不刷新')
  assert.match(homeSource, /window\.addEventListener\(\s*['"]storage['"]/, 'HomeView 应监听 storage 事件以同步跨标签登录态')
  assert.match(homeSource, /syncAuthState/, 'HomeView 应抽离统一的 syncAuthState 同步函数')
})

test('业务页面不应在 401 时各自清除 token 或硬跳登录页', () => {
  const viewsToCheck = [
    'views/HistoryView.vue',
    'views/ReportDetailView.vue',
    'views/AnalysisView.vue',
    'views/HazardListView.vue',
    'views/HazardDetailView.vue',
  ]
  for (const rel of viewsToCheck) {
    const src = read(rel)
    assert.doesNotMatch(
      src,
      /res(?:ponse)?\.status\s*===\s*401[\s\S]{0,120}(router\.(replace|push)|redirectToLogin)/,
      `${rel} 不应各自硬跳登录页，应交给 request.js 统一触发过期对话框`
    )
    assert.doesNotMatch(
      src,
      /json\.code\s*===\s*401[\s\S]{0,120}localStorage\.removeItem\(\s*['"]token['"]\s*\)/,
      `${rel} 不应各自移除 token，应统一交给过期对话框处理`
    )
  }
})
