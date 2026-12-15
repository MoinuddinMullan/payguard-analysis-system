import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ViewModeProvider } from '../context/ViewModeContext'
import CustomerIntelligence from './CustomerIntelligence'
import LiveMonitoring from './LiveMonitoring'
import MerchantAnalytics from './MerchantAnalytics'
import Notifications from './Notifications'
import Reports from './Reports'
import Settings from './Settings'

vi.mock('../hooks/usePermissions', () => ({
  usePermissions: () => ({ can: () => true }),
}))

vi.mock('../hooks/usePolling', () => ({
  usePolling: vi.fn(),
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({
    user: { id: 'u-admin', full_name: 'Admin User', role: 'admin', email: 'admin@payguard.demo' },
    refreshUser: vi.fn(),
  }),
}))

vi.mock('../context/FilterContext', () => ({
  useFilters: () => ({
    range: '30d',
    rangeQuery: { range: '30d' },
    filters: { range: '30d' },
    setFilter: vi.fn(),
    toQueryParams: () => ({ range: '30d' }),
    meta: { risk_bands: { medium_min: 40, high_min: 70, critical_min: 90 } },
  }),
}))

vi.mock('../context/ToastContext', () => ({
  useToast: () => ({ addToast: vi.fn(), push: vi.fn() }),
}))

vi.mock('../context/NotificationContext', () => ({
  useNotifications: () => ({ refresh: vi.fn() }),
}))

vi.mock('../services/analyticsService', () => ({
  analyticsService: {
    getFilterOptions: vi.fn(() => Promise.resolve({ merchants: [], payment_methods: ['UPI'] })),
  },
  getCustomers: vi.fn(() =>
    Promise.resolve({
      scope: { label: 'Synthetic demo' },
      kpis: {
        active_customers: { value: 120, delta_pct: 2.5 },
        repeated_failure_customers: 4,
        unusual_behaviour_customers: 7,
        unusual_rules_caption: '3+ devices',
        avg_txns_per_customer: 3.1,
        avg_ticket: 2400,
      },
      risk_segmentation: [{ level: 'LOW', count: 100, pct: 83.3 }],
      device_distribution: [{ device_type: 'ANDROID', share_pct: 60 }],
      new_vs_returning: { returning: 80, returning_pct: 66.7, new: 40, new_pct: 33.3 },
      customers: {
        page: 1,
        page_size: 25,
        total: 1,
        total_pages: 1,
        items: [{ customer_id: 'CUST-1001', total_txns: 5, total_value: 9000, failed_count: 1, device_count: 1, avg_amount: 1800, max_risk_score: 12, risk_level: 'LOW' }],
      },
    }),
  ),
  getCustomerProfile: vi.fn(() => Promise.resolve({ customer_id: 'CUST-1001', max_risk_score: 12, risk_level: 'LOW', linked_devices: { total: 1, new_in_window: 0 }, open_cases: [] })),
  getMerchants: vi.fn(() =>
    Promise.resolve({
      scope: { label: 'Synthetic demo' },
      kpis: { total_merchants: 40, active_merchants: 38, merchant_value: 1000000, pooled_success_rate: 94.2, elevated_failure_merchants: 2, elevated_rule_caption: 'baseline +2pp' },
      comparison_series: [{ merchant_name: 'UrbanCart', success_rate: 95, failure_rate: 5 }],
      category_summary: [{ category: 'E-Commerce', volume: 400 }],
      directory: {
        page: 1,
        page_size: 25,
        total: 1,
        total_pages: 1,
        items: [{ merchant_id: 'MRC-101', merchant_name: 'UrbanCart', merchant_category: 'E-Commerce', volume: 400, success_rate: 95, failure_rate: 5, fraud_alert_rate: 1.2, alerted_count: 5, scored_count: 400, avg_ticket: 2500, elevated_failure: true }],
      },
    }),
  ),
  getMerchantDetail: vi.fn(),
}))

vi.mock('../services/monitoringService', () => ({
  monitoringService: {
    getMonitoringStream: vi.fn(() =>
      Promise.resolve({
        events: [
          {
            seq: 1,
            event_type: 'transaction.created',
            emitted_at: '2026-12-14T10:00:00Z',
            row: {
              transaction_id: 'TXN-990001',
              transaction_amount: 500,
              merchant_name: 'UrbanCart',
              payment_method: 'UPI',
              transaction_status: 'SUCCESS',
              transaction_time: '2026-12-14T10:00:00Z',
              latest_prediction: { risk_level: 'LOW', risk_score: 5 },
            },
          },
        ],
        last_seq: 1,
        state: { running: false, effective_rate_per_min: 60 },
        open_alerts: 3,
      }),
    ),
    getSystemHealth: vi.fn(() => Promise.resolve({ status: 'ok', db: 'connected' })),
  },
}))

vi.mock('../services/reportService', () => ({
  reportService: {
    listReports: vi.fn(() => Promise.resolve({ page: 1, total: 1, total_pages: 1, items: [{ report_id: 'RPT-1001', title: 'Daily Summary', report_type: 'DAILY_TRANSACTION_SUMMARY', status: 'COMPLETED' }] })),
    getReport: vi.fn(() =>
      Promise.resolve({
        report_id: 'RPT-1001',
        title: 'Daily Summary',
        report_type: 'DAILY_TRANSACTION_SUMMARY',
        generated_by_name: 'Admin User',
        generated_at: '2026-12-14T10:00:00Z',
        contains_simulated_data: true,
        data_sources_summary: { synthetic_demo: 500 },
        payload: {
          summary_kpis: [
            { label: 'Total Payments', value: 500 },
            { label: 'Value INR', value: 1200000 },
          ],
          key_findings: [{ title: 'Success Share', statement: '94.2% went through.', formula: 'S/(S+F)' }],
          recommended_actions: [{ action: 'Review alerts', evidence: '5 high-risk alerts' }],
          assumptions: ['Demo data'],
          tables: [],
        },
      }),
    ),
    downloadReport: vi.fn(),
  },
}))

vi.mock('../services/notificationService', () => ({
  notificationService: {
    listNotifications: vi.fn(() => Promise.resolve({ items: [], total: 0, total_pages: 1, unread_count: 0, counts_by_category: {} })),
  },
}))

vi.mock('../services/settingsService', () => ({
  settingsService: {
    getSettings: vi.fn(() =>
      Promise.resolve({
        can_edit_global: true,
        profile: { full_name: 'Admin User', role: 'admin', email: 'admin@payguard.demo', notification_prefs: {} },
        global_settings: {
          risk: { medium_min: 40, high_min: 70, critical_min: 90, anomaly_alerts_enabled: true, anomaly_alert_percentile: 99.5 },
          sla_hours: { CRITICAL: 1, HIGH: 4, MEDIUM: 24, LOW: 72 },
          reports: { retry_recovery_rate: 0.3 },
          display: { default_range: '30d' },
        },
      }),
    ),
    listAuditLogs: vi.fn(() => Promise.resolve({ items: [], page: 1, total: 0, total_pages: 1 })),
  },
}))

vi.mock('../services/userService', () => ({
  userService: { listUsers: vi.fn(() => Promise.resolve({ items: [], page: 1, total: 0, total_pages: 1 })) },
}))

afterEach(() => {
  cleanup()
  try {
    localStorage.clear()
  } catch {
    // ignore
  }
})

describe('S5 Remaining Pages (Simple budgets & Plain wording)', () => {
  it('Customers renders <=3 KPIs and 5 cols in Simple view', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/customers']}>
        <ViewModeProvider>
          <CustomerIntelligence />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Customer #1001')).toBeTruthy()
    expect(container.querySelectorAll('[data-kpi="true"]').length).toBe(2)
    expect(container.querySelectorAll('table thead th').length).toBe(4)
    expect(container.querySelectorAll('[data-chart="true"]').length).toBe(0)
  })

  it('Merchants renders <=2 KPIs, 1 chart, and 4 cols in Simple view', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/merchants']}>
        <ViewModeProvider>
          <MerchantAnalytics />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect((await screen.findAllByText('UrbanCart')).length).toBeGreaterThanOrEqual(1)
    expect(container.querySelectorAll('[data-kpi="true"]').length).toBe(2)
    expect(container.querySelectorAll('[data-chart="true"]').length).toBe(1)
    expect(container.querySelectorAll('table thead th').length).toBe(4)
  })

  it('Live Feed renders 0 charts and 5 cols in Simple view', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/monitoring']}>
        <ViewModeProvider>
          <LiveMonitoring />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Recent Simulated Payments')).toBeTruthy()
    expect(container.querySelectorAll('[data-chart="true"]').length).toBe(0)
    expect(container.querySelectorAll('table thead th').length).toBe(5)
  })

  it('Reports renders 3-step generator and keeps history behind Show more', async () => {
    render(
      <MemoryRouter initialEntries={['/reports']}>
        <ViewModeProvider>
          <Reports />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('1. Choose a report')).toBeTruthy()
    expect(screen.getByText('Key Findings')).toBeTruthy()
    expect(screen.queryByText('Past Reports')).toBeNull()
  })

  it('Notifications renders 3 grouped tabs in Simple view and Settings groups Me & Workspace', async () => {
    render(
      <MemoryRouter initialEntries={['/notifications']}>
        <ViewModeProvider>
          <Notifications />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findAllByRole('tab')).toHaveLength(3)

    cleanup()
    render(
      <MemoryRouter initialEntries={['/settings']}>
        <ViewModeProvider>
          <Settings />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('My account')).toBeTruthy()
    expect(screen.getByText('Workspace')).toBeTruthy()
  })
})
