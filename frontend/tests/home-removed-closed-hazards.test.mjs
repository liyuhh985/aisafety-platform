import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'
import assert from 'node:assert/strict'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const frontendDir = path.resolve(testDir, '..')
const homeSource = fs.readFileSync(path.join(frontendDir, 'src/views/HomeView.vue'), 'utf8')
const carouselPath = path.join(frontendDir, 'src/components/ClosedHazardsCarousel.vue')

test('home page no longer imports or renders the closed hazards carousel', () => {
  assert.doesNotMatch(homeSource, /ClosedHazardsCarousel/)
  assert.equal(fs.existsSync(carouselPath), false)
})
