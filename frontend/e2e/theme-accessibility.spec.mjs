import { expect, test } from '@playwright/test'

function contrast(foreground, background) {
  const rgb = (value) => value.match(/\d+(?:\.\d+)?/g)?.slice(0, 3).map(Number) ?? [0, 0, 0]
  const luminance = (value) => rgb(value).map((channel) => channel / 255).map((channel) => channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4).reduce((sum, channel, index) => sum + channel * [0.2126, 0.7152, 0.0722][index], 0)
  const a = luminance(foreground)
  const b = luminance(background)
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
}

async function assertThemeContrast(page, theme) {
  const values = await page.evaluate(() => {
    const transparent = new Set(['transparent', 'rgba(0, 0, 0, 0)'])
    const backgroundFor = (element) => {
      let current = element
      while (current) {
        const background = getComputedStyle(current).backgroundColor
        if (!transparent.has(background)) return background
        current = current.parentElement
      }
      return getComputedStyle(document.documentElement).backgroundColor
    }
    return [...document.querySelectorAll('h1, h2, .tech-column p, .slot-card span, .data-table td, .list-row p, .status-tag, .text-input, button:not(:disabled)')]
      .filter((element) => element.getClientRects().length > 0)
      .map((element) => ({ text: element.textContent?.trim().slice(0, 60), color: getComputedStyle(element).color, background: backgroundFor(element) }))
  })
  expect(values.length).toBeGreaterThan(10)
  for (const value of values) {
    expect(contrast(value.color, value.background), `${theme}: ${value.text}`).toBeGreaterThanOrEqual(4.5)
  }
}

test('operations dashboard meets contrast requirements in light and dark themes', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'ServiceOps command center' })).toBeVisible()
  await expect(page.getByText('Technician schedule')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Waiting list' })).toBeVisible()
  for (const heading of ['Conversation simulator', 'Decision activity', 'Human escalations', 'Conversation evidence', 'Full-day simulation', 'Real-time multilingual voice intelligence', 'Knowledge intelligence', 'Optimization proposals', 'Jobs, workers and checkpoints', 'Empirical quality and reliability', 'Escalation workspace']) {
    await expect(page.getByRole('heading', { name: heading })).toBeVisible()
  }
  for (const label of ['Overview', 'Scheduling', 'Voice', 'Knowledge', 'Agent Operations', 'Evaluation', 'Escalations', 'Security']) {
    await expect(page.getByRole('button', { name: label, exact: true })).toBeVisible()
  }
  await assertThemeContrast(page, 'light')
  await page.screenshot({ path: '../docs/evidence/dashboard-theme-light.png', fullPage: true })
  await page.getByRole('button', { name: /Dark theme/ }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.waitForTimeout(250)
  await assertThemeContrast(page, 'dark')
  await page.screenshot({ path: '../docs/evidence/dashboard-theme-dark.png', fullPage: true })
})
