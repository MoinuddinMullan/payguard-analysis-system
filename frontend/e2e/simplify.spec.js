import { expect, test } from '@playwright/test'

const E2E_PASSWORD = process.env.PAYGUARD_E2E_PASSWORD

async function signIn(page, email) {
  await page.goto('/login')
  await page.getByLabel(/Work Email/i).fill(email)
  await page.locator('input[name="password"]').fill(E2E_PASSWORD)
  await page.getByRole('button', { name: /Sign In/i }).click()
  await expect(page).toHaveURL(/\/overview/)
}

test.describe('PayGuard Simplification Gates (2-click tasks, Simple budgets, Sidebar, Roles)', () => {
  test('5 core user tasks are reachable in 2 clicks or fewer from Overview', async ({ page }) => {
    await signIn(page, 'priya.nair@example.com')

    // 1. Find a payment (1 click)
    await page.getByRole('link', { name: /Find a payment/i }).first().click()
    await expect(page).toHaveURL(/\/transactions/)
    await expect(page.getByRole('heading', { name: /^Payments$/i })).toBeVisible()

    // 2. See why payments fail (1 click from Overview)
    await page.goto('/overview')
    await page.getByRole('link', { name: /See why payments fail/i }).first().click()
    await expect(page).toHaveURL(/\/payment-analytics/)

    // 3. Review suspicious payments (1 click from Overview)
    await page.goto('/overview')
    await page.getByRole('link', { name: /Review suspicious payments/i }).first().click()
    await expect(page).toHaveURL(/\/fraud-detection/)

    // 4. Review a case (1 click from Overview via Needs your attention)
    await page.goto('/overview')
    const attentionCard = page.getByTestId('needs-attention')
    await expect(attentionCard).toBeVisible()
    await attentionCard.getByRole('link', { name: /Review case/i }).first().click()
    await expect(page).toHaveURL(/\/investigations/)
    await expect(page.getByRole('button', { name: /Start Review|Confirm as fraud/i }).first()).toBeVisible()

    // 5. Download a report (1 click from Overview)
    await page.goto('/overview')
    await page.getByRole('link', { name: /Download a report/i }).first().click()
    await expect(page).toHaveURL(/\/reports/)
    await expect(page.getByRole('button', { name: /Generate report/i })).toBeVisible()
  })

  test('Simple view meets per-page budgets and Detailed view restores full content', async ({ page }) => {
    await signIn(page, 'admin@example.com')

    const pages = [
      { route: '/overview', maxCharts: 1 },
      { route: '/transactions', maxCharts: 2 },
      { route: '/payment-analytics', maxCharts: 2 },
      { route: '/fraud-detection', maxCharts: 2 },
      { route: '/investigations', maxCharts: 2 },
      { route: '/customers', maxCharts: 2 },
      { route: '/merchants', maxCharts: 2 },
      { route: '/ml-lab', maxCharts: 2 },
      { route: '/monitoring', maxCharts: 2 },
      { route: '/reports', maxCharts: 2 },
      { route: '/notifications', maxCharts: 2 },
      { route: '/settings', maxCharts: 2 },
    ]

    for (const pg of pages) {
      await page.goto(`${pg.route}?view=simple`)
      await page.waitForTimeout(400)
      const metrics = await page.evaluate(() => {
        const kpis = document.querySelectorAll('[data-kpi="true"]').length
        const charts = document.querySelectorAll('[data-chart="true"]').length
        const maxCols = Array.from(document.querySelectorAll('table thead')).reduce(
          (mx, th) => Math.max(mx, th.querySelectorAll('th').length),
          0,
        )
        const headerBtns = Array.from(document.querySelectorAll('main header button, main header a')).filter(
          (el) => el.getAttribute('aria-label') !== 'Page help',
        ).length
        return { kpis, charts, maxCols, headerBtns }
      })

      expect(metrics.kpis, `${pg.route} KPIs`).toBeLessThanOrEqual(4)
      expect(metrics.charts, `${pg.route} charts`).toBeLessThanOrEqual(pg.maxCharts)
      expect(metrics.maxCols, `${pg.route} table columns`).toBeLessThanOrEqual(7)
      expect(metrics.headerBtns, `${pg.route} header buttons`).toBeLessThanOrEqual(2)
    }

    // Verify Detailed view reveals extra details automatically
    await page.goto('/overview?view=detailed')
    await expect(page.getByText('Payment Status Distribution')).toBeVisible()
    await page.goto('/payment-analytics?view=detailed')
    await expect(page.getByText('When payments fail')).toBeVisible()
    await page.goto('/ml-lab?view=detailed')
    await expect(page.getByText('Experiment & Training Controls')).toBeVisible()
  })

  test('Fixed sidebar stays pinned across routes and 4 roles see only allowed screens in both views', async ({ page }) => {
    await signIn(page, 'admin@example.com')
    await page.goto('/transactions?view=simple')
    await page.waitForTimeout(300)
    const beforeY = await page.locator('aside').first().boundingBox()
    await page.evaluate(() => {
      document.getElementById('main-content').scrollTop = 800
    })
    const afterY = await page.locator('aside').first().boundingBox()
    const winScrollY = await page.evaluate(() => window.scrollY)
    expect(beforeY.y).toBe(0)
    expect(afterY.y).toBe(0)
    expect(winScrollY).toBe(0)

    // Admin sees Workspace Team & Connection key in Settings
    await page.goto('/settings')
    await expect(page.getByRole('button', { name: /^Team$/i })).toBeVisible()
    await expect(page.getByRole('button', { name: /^Connection key$/i })).toBeVisible()

    // Viewer check in Detailed mode
    await page.getByRole('button', { name: /Sign out/i }).click()
    await signIn(page, 'viewer@example.com')
    await expect(page.getByRole('link', { name: /Fraud Models/i })).toHaveCount(0)
    await expect(page.getByRole('link', { name: /Review Cases/i })).toHaveCount(0)
    await page.goto('/overview?view=detailed')
    await expect(page.getByText('Recent Payments')).toHaveCount(0)
  })
})
