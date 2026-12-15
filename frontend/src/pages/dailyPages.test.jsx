import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ViewModeProvider } from '../context/ViewModeContext'
import Overview from './Overview'
import PaymentFailureIntelligence from './PaymentFailureIntelligence'
import TransactionExplorer from './TransactionExplorer'

vi.mock('../hooks/usePermissions', () => ({
  usePermissions: () => ({
    can: () => true,
  }),
}))

vi.mock('../context/FilterContext', () => ({
  useFilters: () => ({
    range: '30d',
    rangeQuery: { range: '30d' },
    meta: { merchants: [], states: ['Karnataka'], risk_bands: { medium_min: 40, high_min: 70, critical_min: 90 } },
    refreshMeta: vi.fn(),
  }),
}))

vi.mock('../context/ToastContext', () => ({
  useToast: () => ({ push: vi.fn() }),
}))

const mockOverviewData = {
  refreshed_at: '2026-12-14T10:00:00Z',
  scope: { label: 'Synthetic demo', sources: ['synthetic_demo'] },
  kpi_targets: { success_rate_pct: 94 },
  kpis: {
    total_transaction_value: { value: 1200000, previous: 1100000, delta_pct: 9.1, value_success: 1100000, value_failed: 80000 },
    success_rate: { value: 94.5, previous: 93.8, delta_pct: 0.7 },
    failure_rate: { value: 5.5 },
    total_transactions: { value: 500, delta_pct: 4.2 },
    successful_payments: { value: 472, delta_pct: 4.5 },
    failed_payments: { value: 28, delta_pct: -2.0 },
    pending_payments: 0,
    flagged_payments: 5,
    potential_fraud_alerts: { value: 5, delta_pct: 0 },
  },
  volume_over_time: [{ bucket: '2026-12-14', successful: 100, failed: 5 }],
  status_distribution: [
    { status: 'SUCCESS', count: 472 },
    { status: 'FAILED', count: 28 },
  ],
  failure_reasons: [
    { reason: 'NETWORK_ERROR', count: 12, pct: 42.8 },
    { reason: 'TIMEOUT', count: 8, pct: 28.5 },
  ],
  fraud_risk_distribution: {
    scored_count: 500,
    unscored_count: 0,
    bands: [
      { level: 'LOW', pct: 95 },
      { level: 'MEDIUM', pct: 3 },
      { level: 'HIGH', pct: 1 },
      { level: 'CRITICAL', pct: 1 },
    ],
  },
  failed_hotspots: [{ label: 'Demo UPI · Karnataka', failure_rate: 8.2 }],
  payment_method_performance: [{ payment_method: 'UPI', count: 300, success_rate: 95.1 }],
  recent_transactions: [
    { transaction_id: 'TXN-984001', merchant_name: 'UrbanCart', payment_method: 'UPI', transaction_amount: 1200, transaction_status: 'SUCCESS' },
  ],
  latest_alerts: [
    { alert_id: 'ALT-50001', transaction_id: 'TXN-984001', case_id: 'CASE-4001', model_name: 'XGBoost', model_version: '1.0.0', risk_score: 88, severity: 'HIGH' },
  ],
  top_merchants: [{ merchant_id: 'MRC-101', merchant_name: 'UrbanCart', value: 500000, success_rate: 96.2 }],
}

const mockTransactionsData = {
  page: 1,
  page_size: 25,
  total: 2,
  total_pages: 1,
  status_counts: { total: 2, SUCCESS: 1, FAILED: 1, PENDING: 0, FLAGGED: 0 },
  items: [
    {
      transaction_id: 'TXN-984001',
      transaction_time: '2026-12-14T10:00:00Z',
      customer_id: 'CUST-1001',
      merchant_name: 'UrbanCart',
      transaction_amount: 1250,
      payment_method: 'UPI',
      transaction_status: 'SUCCESS',
      latest_prediction: { risk_score: 12, risk_level: 'LOW' },
    },
  ],
}

const mockFailuresData = {
  scope: { label: 'Synthetic demo' },
  kpis: {
    total_failed: { value: 28, delta_pct: -2.0 },
    failure_rate: { value: 5.5, delta_pp: -0.4 },
    estimated_failed_value: { value: 80000, avg_per_failed_txn: 2857 },
    top_failure_reason: { reason: 'NETWORK_ERROR', pct: 42.8 },
    avg_daily_failures: 4,
    peak_day: { failed: 7, date: '2026-12-12' },
  },
  trend: [{ date: '2026-12-14', failure_rate: 5.5, is_spike: false }],
  reason_breakdown: [
    { reason: 'NETWORK_ERROR', count: 12 },
    { reason: 'TIMEOUT', count: 8 },
  ],
  insights: [
    { rule_id: 'R1', title: 'Network spike', severity: 'HIGH', statement: 'Coincided with evening peak.', drill_down: { route: '/transactions', query: { status: 'FAILED' } } },
  ],
  heatmap: {
    min_cell_volume: 20,
    hourly: [{ bucket: '00:00', total: 50, eligible: 50, failed: 3, rate: 6.0, insufficient: false }],
    cells: [],
  },
  provider_performance: [{ provider_name: 'Demo UPI Switch', total: 300, failure_rate: 4.5, avg_latency_ms: 190 }],
  by_method: [{ payment_method: 'UPI', failure_rate: 4.5 }],
}

vi.mock('../services/analyticsService', () => ({
  getOverview: vi.fn(() => Promise.resolve(mockOverviewData)),
  getFailures: vi.fn(() => Promise.resolve(mockFailuresData)),
}))

vi.mock('../services/transactionService', () => ({
  listTransactions: vi.fn(() => Promise.resolve(mockTransactionsData)),
  getTransactionDetail: vi.fn(),
  exportTransactionsCsv: vi.fn(),
  uploadTransactionsCsv: vi.fn(),
  getImportBatch: vi.fn(),
  downloadImportErrorsCsv: vi.fn(),
}))

vi.mock('../services/reportService', () => ({
  generateReport: vi.fn(),
  downloadReport: vi.fn(),
}))

vi.mock('../services/investigationService', () => ({
  createCase: vi.fn(),
}))

afterEach(() => {
  cleanup()
  try {
    localStorage.clear()
  } catch {
    // ignore
  }
})

describe('S3 Daily-Use Pages (Simple vs Detailed)', () => {
  it('Overview stays within Simple budgets (<=4 KPIs, 1 chart) and expands in Detailed view', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/overview']}>
        <ViewModeProvider>
          <Overview />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Top 5 reasons payments fail')).toBeTruthy()
    expect(screen.getByTestId('plain-summary')).toBeTruthy()
    expect(screen.getByTestId('next-step')).toBeTruthy()
    expect(container.querySelectorAll('[data-kpi="true"]').length).toBeLessThanOrEqual(4)
    expect(container.querySelectorAll('[data-chart="true"]').length).toBeLessThanOrEqual(1)
    expect(screen.queryByText('Payment Status Distribution')).toBeNull()

    cleanup()
    const detailed = render(
      <MemoryRouter initialEntries={['/overview?view=detailed']}>
        <ViewModeProvider>
          <Overview />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Payment Status Distribution')).toBeTruthy()
    expect(detailed.container.querySelectorAll('[data-chart="true"]').length).toBeGreaterThan(1)
  })

  it('Payments shows <=7 table columns and <=4 filters in Simple view', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/transactions']}>
        <ViewModeProvider>
          <TransactionExplorer />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('TXN-984001')).toBeTruthy()
    expect(container.querySelectorAll('table thead th').length).toBeLessThanOrEqual(7)
    expect(screen.getByRole('button', { name: /More filters/i })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Columns/i })).toBeNull()

    cleanup()
    const detailed = render(
      <MemoryRouter initialEntries={['/transactions?view=detailed']}>
        <ViewModeProvider>
          <TransactionExplorer />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('TXN-984001')).toBeTruthy()
    expect(detailed.container.querySelectorAll('table thead th').length).toBeGreaterThan(7)
    expect(screen.getByRole('button', { name: /Columns/i })).toBeTruthy()
  })

  it('Why Payments Fail shows <=3 KPIs and <=2 charts in Simple view, expands in Detailed', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/payment-analytics']}>
        <ViewModeProvider>
          <PaymentFailureIntelligence />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('What we noticed')).toBeTruthy()
    expect(container.querySelectorAll('[data-kpi="true"]').length).toBeLessThanOrEqual(3)
    expect(container.querySelectorAll('[data-chart="true"]').length).toBeLessThanOrEqual(2)
    expect(screen.queryByText('When payments fail')).toBeNull()

    cleanup()
    const detailed = render(
      <MemoryRouter initialEntries={['/payment-analytics?view=detailed']}>
        <ViewModeProvider>
          <PaymentFailureIntelligence />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('When payments fail')).toBeTruthy()
    expect(detailed.container.querySelectorAll('[data-chart="true"]').length).toBeGreaterThan(2)
  })
})
