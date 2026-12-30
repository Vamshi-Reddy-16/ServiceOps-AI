import { test, expect } from '@playwright/test'
import fs from 'node:fs'

const evidenceDir = '../docs/evidence'
fs.mkdirSync(evidenceDir, { recursive: true })

test('desktop dashboard renders live data and runs an interaction', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1100 })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'ServiceOps command center' })).toBeVisible()
  await expect(page.getByText('Technician schedule')).toBeVisible()
  await expect(page.getByText('Customer visits')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Waiting list' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Human escalations' })).toBeVisible()
  await page.screenshot({ path: `${evidenceDir}/dashboard-desktop.png`, fullPage: true })

  await page.locator('tbody tr').first().click()
  await page.getByRole('button', { name: 'Start call' }).click()
  await expect(page.getByText("Press 1 to confirm tomorrow's visit")).toBeVisible()
  await page.getByRole('button', { name: '1', exact: true }).click()
  await expect(page.getByText('Please provide appliance problem')).toBeVisible()
  await page.screenshot({ path: `${evidenceDir}/dashboard-conversation.png`, fullPage: true })

  await page.getByRole('button', { name: 'Run full day' }).click()
  await expect(page.getByText('Run the seeded full-day simulation')).not.toBeVisible()
})

test('mobile dashboard remains usable', async ({ browser }) => {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? 'http://127.0.0.1:5173',
  })
  const page = await context.newPage()
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'ServiceOps command center' })).toBeVisible()
  await expect(page.getByLabel('Service date')).toBeVisible()
  await expect(page.getByText('Technician schedule')).toBeVisible()
  await page.screenshot({ path: `${evidenceDir}/dashboard-mobile.png`, fullPage: true })
  await context.close()
})
