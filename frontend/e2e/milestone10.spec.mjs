import { test, expect } from '@playwright/test'

test('agent operations center enqueues a durable job and shows its ledger state', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Jobs, workers and checkpoints' })).toBeVisible()
  await page.getByRole('button', { name: 'Queue AI evaluation' }).click()
  await expect(page.getByText(/ai_evaluation/).first()).toBeVisible({ timeout: 10000 })
  await expect(page.getByText(/Redis \+ PostgreSQL ledger/)).toBeVisible()
  await page.screenshot({ path: '../docs/evidence/dashboard-agent-operations.png', fullPage: true })
})
