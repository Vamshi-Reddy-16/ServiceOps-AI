import { test, expect } from '@playwright/test'

function silentWav() {
  const data = Buffer.alloc(16000 * 2)
  const header = Buffer.alloc(44)
  header.write('RIFF', 0); header.writeUInt32LE(36 + data.length, 4); header.write('WAVE', 8)
  header.write('fmt ', 12); header.writeUInt32LE(16, 16); header.writeUInt16LE(1, 20); header.writeUInt16LE(1, 22)
  header.writeUInt32LE(16000, 24); header.writeUInt32LE(32000, 28); header.writeUInt16LE(2, 32); header.writeUInt16LE(16, 34)
  header.write('data', 36); header.writeUInt32LE(data.length, 40)
  return Buffer.concat([header, data])
}

test('voice studio accepts an audio fixture and labels deterministic inference honestly', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'ServiceOps command center' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Real-time multilingual voice intelligence' })).toBeVisible()
  await page.getByLabel('Voice audio file').setInputFiles({ name: 'silence.wav', mimeType: 'audio/wav', buffer: silentWav() })
  await expect(page.getByText('No speech recognized.')).toBeVisible()
  await expect(page.getByText(/deterministic_text_fallback/)).toBeVisible()
  await page.screenshot({ path: '../docs/evidence/dashboard-voice.png', fullPage: true })
})
