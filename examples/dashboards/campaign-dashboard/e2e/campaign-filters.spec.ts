import { expect, test } from '@playwright/test'

test('filters campaigns by status', async ({ page, request }) => {
  await request.post('/api/test/campaigns', { data: { name: 'Spring sale', status: 'paused' } })
  await page.goto('/campaigns')
  await page.getByLabel('Status').selectOption('paused')
  await expect(page.getByRole('row', { name: /Spring sale/ })).toBeVisible()
})
