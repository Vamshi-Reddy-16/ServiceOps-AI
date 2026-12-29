import { test, expect } from '@playwright/test'
import fs from 'node:fs'

test('secure mode registers and protects the operations workspace', async ({ page }) => {
  test.skip(!process.env.SECURITY_E2E, 'Run with SECURITY_E2E=1 against secure-mode services')
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Sign in to command center' })).toBeVisible()
  await page.getByRole('button', { name: 'Create a new account' }).click()
  await page.getByPlaceholder('Full name').fill('Secure Demo Analyst')
  await page.getByPlaceholder('Email').fill(`secure-${Date.now()}@example.com`)
  await page.getByPlaceholder('Password (12+ characters)').fill('A-strong-passphrase-123')
  await page.getByRole('button', { name: 'Register' }).click()
  await expect(page.getByRole('heading', { name: 'ServiceOps command center' })).toBeVisible({ timeout: 15000 })
  fs.mkdirSync('../docs/evidence', { recursive: true })
  await page.screenshot({ path: '../docs/evidence/milestone6-secure-dashboard.png', fullPage: true })
  await expect(page.getByText(/read.?only analyst/).first()).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in to command center' })).toBeVisible()
})
