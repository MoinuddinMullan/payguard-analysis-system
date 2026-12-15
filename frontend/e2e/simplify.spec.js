import { expect, test } from '@playwright/test'
import { findJargonHits } from '../src/utils/jargon.js'

const E2E_PASSWORD = process.env.PAYGUARD_E2E_PASSWORD

async function signIn(page, email) {
  await page.goto('/login')
  await page.getByLabel(/Work Email/i).fill(email)
  await page.locator('input[name="password"]').fill(E2E_PASSWORD)
  await page.getByRole('button', { name: /Sign In/i }).click()
  await expect(page).toHaveURL(/\/overview/)
}

async function signOut(page) {
  const logoutBtn = page.getByRole('button', { name: /Sign out/i })
  if (await logoutBtn.count()) {
    await logoutBtn.first().click()
  } else {
    await page.evaluate(() => {
      sessionStorage.clear()
      localStorage.clear()
    })
    await page.goto('/login')
  }
  await expect(page).toHaveURL(/\/login/)
}

test.describe('PayGuard Simplification Pass 2 Gates (Budgets, Jargon Lint, Sidebar, Welcome, Beginner Tasks)', () => {
  test('5 core user tasks are reachable in 2 clicks or fewer from Home', async ({ page }) => {
    await signIn(page, 'priya.nair@example.com')

    // 1. Find a payment (1 click)
    await page.getByRole('link', { name: /Find a payment/i }).first().click()
    await expect(page).toHaveURL(/\/transactions/)
    await expect(page.getByRole('heading', { name: /^Payments$/i })).toBeVisible()

    // 2. See why payments fail (1 click from Home)
    await page.goto('/overview')
    await page.getByRole('link', { name: /See why payments fail/i }).first().click()
    await expect(page).toHaveURL(/\/payment-analytics/)

    // 3. Review suspicious payments (1 click from Home)
    await page.goto('/overview')
    await page.getByRole('link', { name: /Review suspicious payments/i }).first().click()
    await expect(page).toHaveURL(/\/fraud-detection/)

    // 4. Review a case (1 click from Home via Needs your attention)
    await page.goto('/overview')
    const attentionCard = page.getByTestId('needs-attention')
    await expect(attentionCard).toBeVisible()
    await attentionCard.getByRole('link', { name: /Review case/i }).first().click()
    await expect(page).toHaveURL(/\/investigations/)
    await expect(page.getByText(/1\. What happened/i)).toBeVisible()
    await expect(page.getByRole('button', { name: /Start Review|Confirm as fraud|Close Case|Reopen Case/i }).first()).toBeVisible()

    // 5. Download a report (1 click from Home)
    await page.goto('/overview')
    await page.getByRole('link', { name: /Download a report/i }).first().click()
    await expect(page).toHaveURL(/\/reports/)
    await expect(page.getByRole('button', { name: /Generate report/i })).toBeVisible()
  })

  test('Simple view meets Pass 2 section 7 budgets and Full details restores all panels', async ({ page }) => {
    await signIn(page, 'admin@example.com')

    const pages = [
      { route: '/overview', maxKpis: 3, maxCharts: 1, maxCols: 0, maxBtns: 1 },
      { route: '/transactions', maxKpis: 0, maxCharts: 0, maxCols: 5, maxBtns: 1 },
      { route: '/payment-analytics', maxKpis: 2, maxCharts: 1, maxCols: 0, maxBtns: 1 },
      { route: '/fraud-detection', maxKpis: 3, maxCharts: 0, maxCols: 5, maxBtns: 1 },
      { route: '/investigations', maxKpis: 0, maxCharts: 0, maxCols: 3, maxBtns: 0 },
      { route: '/customers', maxKpis: 2, maxCharts: 0, maxCols: 4, maxBtns: 0 },
      { route: '/merchants', maxKpis: 2, maxCharts: 1, maxCols: 4, maxBtns: 0 },
      { route: '/ml-lab', maxKpis: 0, maxCharts: 0, maxCols: 0, maxBtns: 0 },
      { route: '/monitoring', maxKpis: 0, maxCharts: 0, maxCols: 5, maxBtns: 1 },
      { route: '/reports', maxKpis: 0, maxCharts: 0, maxCols: 0, maxBtns: 1 },
      { route: '/notifications', maxKpis: 0, maxCharts: 0, maxCols: 0, maxBtns: 1 },
      { route: '/settings', maxKpis: 0, maxCharts: 0, maxCols: 0, maxBtns: 0 },
    ]

    for (const pg of pages) {
      await page.goto(`${pg.route}?view=simple`)
      await page.waitForSelector('#main-content')
      await page.waitForTimeout(350)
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

      expect(metrics.kpis, `${pg.route} KPIs`).toBeLessThanOrEqual(pg.maxKpis)
      expect(metrics.charts, `${pg.route} charts`).toBeLessThanOrEqual(pg.maxCharts)
      expect(metrics.maxCols, `${pg.route} table columns`).toBeLessThanOrEqual(pg.maxCols)
      expect(metrics.headerBtns, `${pg.route} header buttons`).toBeLessThanOrEqual(pg.maxBtns)
    }

    // Verify Full details restores extra technical content
    await page.goto('/overview?view=detailed')
    await expect(page.getByText('Payment Status Distribution')).toBeVisible()
    await page.goto('/payment-analytics?view=detailed')
    await expect(page.getByText('When payments fail')).toBeVisible()
    await page.goto('/ml-lab?view=detailed')
    await expect(page.getByText('Experiment & Training Controls')).toBeVisible()
    await expect(page.getByText('For data experts')).toBeVisible()
  })

  test('Fixed sidebar, More tools collapse, welcome tour, and 0-hit jargon lint across 13 routes x 4 roles', async ({ page }) => {
    test.setTimeout(120000)
    await page.goto('/login')
    await expect(page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).resolves.toBe(true)

    const roles = [
      { key: 'admin', email: 'admin@example.com' },
      { key: 'fraud_analyst', email: 'priya.nair@example.com' },
      { key: 'financial_analyst', email: 'alex.morgan@example.com' },
      { key: 'viewer', email: 'viewer@example.com' },
    ]

    const authRoutes = [
      '/overview',
      '/transactions',
      '/payment-analytics',
      '/fraud-detection',
      '/investigations',
      '/customers',
      '/merchants',
      '/ml-lab',
      '/monitoring',
      '/reports',
      '/notifications',
      '/settings',
    ]

    for (const r of roles) {
      await signIn(page, r.email)

      // Welcome tour shows once per user, can be skipped, and re-opens via ?
      await expect(page.getByTestId('welcome-tour')).toBeVisible()
      await page.getByRole('button', { name: /Skip guide/i }).click()
      await expect(page.getByTestId('welcome-tour')).toHaveCount(0)
      await page.getByRole('button', { name: /Page help/i }).click()
      await page.getByRole('button', { name: /Open welcome guide/i }).click()
      await expect(page.getByTestId('welcome-tour')).toBeVisible()
      await page.getByRole('button', { name: /^Close$/i }).click()

      for (const route of authRoutes) {
        await page.goto(`${route}?view=simple`)
        await page.waitForSelector('#main-content')
        await page.waitForTimeout(180)
        const scan = await page.evaluate(() => {
          const footerNote = document.querySelector('[data-testid="footer-tz-note"]')?.innerText || ''
          const raw = document.body.innerText || ''
          const text = footerNote ? raw.replace(footerNote, '') : raw
          return { text }
        })
        const hits = findJargonHits(scan.text)
        expect(hits, `Jargon hits on ${route} for ${r.key}`).toEqual([])
      }

      if (r.key === 'admin') {
        // Check sidebar fixed across all 12 auth routes in both modes
        for (const mode of ['simple', 'detailed']) {
          for (const route of authRoutes) {
            await page.goto(`${route}?view=${mode}`)
            await page.waitForSelector('#main-content')
            const check = await page.evaluate(() => {
              const aside = document.querySelector('[data-testid="desktop-sidebar"]')
              const main = document.getElementById('main-content')
              const beforeY = aside ? aside.getBoundingClientRect().y : -1
              if (main) main.scrollTop = 800
              const afterY = aside ? aside.getBoundingClientRect().y : -1
              return {
                beforeY,
                afterY,
                winY: window.scrollY,
                noOverflowX: document.documentElement.scrollWidth <= window.innerWidth,
              }
            })
            expect(check.beforeY, `${mode} ${route} beforeY`).toBe(0)
            expect(check.afterY, `${mode} ${route} afterY`).toBe(0)
            expect(check.winY, `${mode} ${route} winY`).toBe(0)
            expect(check.noOverflowX, `${mode} ${route} horizontal overflow`).toBe(true)
          }
        }

        // More tools starts collapsed and expands on click
        const moreBtn = page.getByTestId('more-tools-toggle')
        await expect(moreBtn).toHaveAttribute('aria-expanded', 'false')
        await moreBtn.click()
        await expect(moreBtn).toHaveAttribute('aria-expanded', 'true')
        await expect(page.getByRole('link', { name: /Settings/i })).toBeVisible()
        await moreBtn.click()
      }

      await signOut(page)
    }
  })

  test('Beginner 6-task flow per role in Simple view (<= 3 clicks each, no hints)', async ({ page }) => {
    // Tasks 1, 2, 3, 5 as Financial Analyst
    await signIn(page, 'alex.morgan@example.com')
    // 3. Health banner right away
    await expect(page.getByTestId('home-health-banner')).toBeVisible()

    // 1. Find failed payment (2 clicks from Home: Find a payment -> Failed)
    await page.getByRole('link', { name: /Find a payment/i }).first().click()
    await expect(page).toHaveURL(/\/transactions/)
    await page.getByRole('button', { name: /^Failed/i }).click()
    await expect(page.locator('tbody tr').first()).toBeVisible()

    // 2. Top failure reason (1 click via sidebar Everyday -> Why payments fail)
    await page.getByRole('link', { name: /Why payments fail/i }).click()
    await expect(page).toHaveURL(/\/payment-analytics/)
    await expect(page.getByText(/Top reasons payments fail/i)).toBeVisible()

    // 5. Download a report (1 click via sidebar Everyday -> Reports, then Download)
    await page.getByRole('link', { name: /^Reports$/i }).click()
    await expect(page).toHaveURL(/\/reports/)
    await page.getByRole('button', { name: /Generate report/i }).click()
    await expect(page.getByRole('button', { name: /^Download$/i })).toBeEnabled({ timeout: 15000 })
    await signOut(page)

    // Task 4: Fraud analyst opens urgent case and marks "Not fraud (false alarm)"
    await signIn(page, 'priya.nair@example.com')
    await page.getByRole('link', { name: /Review cases/i }).click()
    await expect(page).toHaveURL(/\/investigations/)
    await page.locator('tbody tr').first().click()
    await expect(page.getByText(/1\. What happened/i)).toBeVisible()
    const startRev = page.getByRole('button', { name: /Start Review/i })
    if (await startRev.count()) {
      await startRev.first().click()
    }
    await expect(page.getByRole('button', { name: /Not fraud \(false alarm\)/i })).toBeVisible({ timeout: 10000 })
    await page.getByRole('button', { name: /Not fraud \(false alarm\)/i }).click()
    const dlg = page.getByRole('dialog')
    await expect(dlg).toBeVisible()
    await dlg.getByRole('textbox').fill('Customer confirmed the order from their regular home device.')
    await dlg.getByRole('button', { name: /Not fraud \(false alarm\)/i }).click()
    await expect(page.getByText(/Not fraud \(false alarm\)/i).first()).toBeVisible({ timeout: 10000 })
    await signOut(page)

    // Task 6: Viewer finds Home & Reports and sees clear explanations for locked actions
    await signIn(page, 'viewer@example.com')
    await expect(page.getByTestId('home-health-banner')).toBeVisible()
    const lockedFind = page.getByRole('button', { name: /Find a payment/i })
    await expect(lockedFind).toBeDisabled()
    await expect(lockedFind).toContainText(/Only analysts and admins/i)
    await page.getByRole('link', { name: /Download a report/i }).first().click()
    await expect(page).toHaveURL(/\/reports/)
    await signOut(page)
  })
})
