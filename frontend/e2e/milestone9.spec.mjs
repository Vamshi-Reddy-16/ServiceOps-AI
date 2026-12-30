import { test, expect } from '@playwright/test'

test('scheduling intelligence creates and approves a real proposal', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Optimization proposals' })).toBeVisible()
  await page.getByRole('button', { name: 'Generate proposal' }).click()
  await expect(page.getByText('proposed', { exact: true }).first()).toBeVisible({ timeout: 15000 })
  await expect(page.getByText(/constraint violations/)).toBeVisible()
  await page.getByRole('button', { name: 'Approve and apply transactionally' }).click()
  await expect(page.getByText('approved', { exact: true }).first()).toBeVisible({ timeout: 15000 })
  await page.screenshot({ path: '../docs/evidence/dashboard-scheduling-intelligence.png', fullPage: true })
})
