import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ViewModeProvider } from '../context/ViewModeContext'
import FraudDetection from './FraudDetection'
import InvestigationCenter from './InvestigationCenter'
import MLModelLab from './MLModelLab'

let mockPerms = ['fraud:read', 'fraud:predict', 'cases:read', 'cases:write', 'cases:disposition', 'models:read', 'models:train', 'models:deploy']

vi.mock('../hooks/usePermissions', () => ({
  usePermissions: () => ({
    can: (p) => mockPerms.includes(p),
  }),
}))

vi.mock('../hooks/usePolling', () => ({
  usePolling: vi.fn(),
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ user: { id: 'u-1', full_name: 'Demo Company', role: 'company' } }),
}))

vi.mock('../context/FilterContext', () => ({
  useFilters: () => ({
    filters: { range: '30d' },
    toQueryParams: () => ({ range: '30d', date_from: '2026-11-15', date_to: '2026-12-14' }),
    setFilter: vi.fn(),
  }),
}))

vi.mock('../context/ToastContext', () => ({
  useToast: () => ({ addToast: vi.fn(), push: vi.fn() }),
}))

vi.mock('../services/fraudService', () => ({
  fraudService: {
    getFraudAnalytics: vi.fn(() =>
      Promise.resolve({
        scope: { label: 'Synthetic demo' },
        risk_bands: { medium_min: 40, high_min: 70, critical_min: 90 },
        split_disclosure: { test: 300 },
        kpis: {
          flagged_transactions: { value: 42, pct_of_volume: 1.4 },
          high_risk_transactions: { value: 28 },
          avg_risk_score: 21.5,
          confirmed_fraud_cases: 5,
          pending_investigations: { value: 12, breaching_sla: 2, sla_hours: { HIGH: 4 } },
        },
        scatter: { sampled: false, shown: 1, total: 1, points: [{ risk_score: 88, amount: 12000, risk_level: 'HIGH' }] },
        risk_breakdown: { by_payment_method: [], by_merchant_category: [] },
        anomaly_histogram: [],
      }),
    ),
    listAlerts: vi.fn(() =>
      Promise.resolve({
        page: 1,
        total: 1,
        total_pages: 1,
        items: [
          {
            alert_id: 'ALT-50001',
            transaction_id: 'TXN-984001',
            transaction_amount: 12000,
            risk_score: null,
            anomaly_score: 0.91,
            alert_source: 'anomaly',
            severity: 'MEDIUM',
            status: 'OPEN',
            case_id: 'CASE-4001',
          },
        ],
      }),
    ),
    getAlertDetail: vi.fn(),
    predictFraud: vi.fn(),
    exportAlertsCsv: vi.fn(),
  },
}))

vi.mock('../services/investigationService', () => ({
  investigationService: {
    listCases: vi.fn(() =>
      Promise.resolve({
        page: 1,
        total: 1,
        total_pages: 1,
        open_count: 1,
        items: [
          {
            case_id: 'CASE-4001',
            transaction_id: 'TXN-984001',
            transaction_amount: 12000,
            priority: 'HIGH',
            status: 'UNDER_REVIEW',
            risk_score: 88,
          },
        ],
      }),
    ),
    getCaseDetail: vi.fn(() =>
      Promise.resolve({
        case: {
          case_id: 'CASE-4001',
          transaction_id: 'TXN-984001',
          status: 'UNDER_REVIEW',
          priority: 'HIGH',
          assigned_analyst_id: 'u-1',
          sla_due_at: '2026-12-20T10:00:00Z',
          updated_at: '2026-12-14T10:00:00Z',
          notes: [],
        },
        transaction: { transaction_amount: 12000, merchant_name: 'UrbanCart' },
        customer_summary: { customer_id: 'CUST-1001', txns_30d: 4, prior_failed_30d: 0 },
        device_summary: { device_id: 'DEV-1234-KA', device_type: 'ANDROID' },
        model_explanation: {
          supervised: { model_name: 'Random Forest', model_version: '1.0.0', risk_level: 'HIGH', risk_score: 88, top_factors: [] },
          anomaly: { anomaly_score: 0.91, anomaly_percentile: 99.6 },
          caution: 'Indicators only.',
        },
        analysts: [],
      }),
    ),
    updateCase: vi.fn(() => Promise.resolve({})),
    addCaseNote: vi.fn(() => Promise.resolve({})),
    createCase: vi.fn(),
  },
}))

vi.mock('../services/modelService', () => ({
  modelService: {
    listModels: vi.fn(() =>
      Promise.resolve({
        active_supervised_model_id: 'MDL-1',
        supported_supervised: ['Random Forest'],
        supported_anomaly: ['Isolation Forest'],
        supervised: [{ model_id: 'MDL-1', model_name: 'Random Forest', version: '1.0.0', status: 'DEPLOYED', is_active: true, pr_auc: 0.25 }],
        anomaly: [{ model_id: 'MDL-2', model_name: 'Isolation Forest', version: '1.0.0', status: 'READY', deployable: false }],
        metrics: [
          {
            model_id: 'MDL-1',
            model_name: 'Random Forest',
            model_family: 'supervised',
            model_version: '1.0.0',
            experiment_id: 'EXP-1',
            precision: 0.22,
            recall: 0.35,
            f1_score: 0.27,
            roc_auc: 0.72,
            pr_auc: 0.25,
            training_seconds: 1.2,
            decision_threshold: 0.5,
            confusion_matrix: { tn: 100, fp: 10, fn: 5, tp: 3 },
            curves: { roc: [[0, 0], [1, 1]], pr: [[0, 1], [1, 0.2]] },
          },
        ],
        experiments: [],
      }),
    ),
    listDatasets: vi.fn(() => Promise.resolve({ items: [{ name: 'synthetic_demo', label: 'Synthetic Demo', rows: 9000, positives: 162, trainable: true }] })),
    getExperiment: vi.fn(),
    trainModels: vi.fn(),
    deployModel: vi.fn(),
    downloadComparisonCsv: vi.fn(),
  },
}))

afterEach(() => {
  cleanup()
  mockPerms = ['fraud:read', 'fraud:predict', 'cases:read', 'cases:write', 'cases:disposition', 'models:read', 'models:train', 'models:deploy']
  try {
    localStorage.clear()
  } catch {
    // ignore
  }
})

describe('S4 Fraud Pages (Simple vs Detailed)', () => {
  it('Suspicious Payments shows <=3 KPIs, 0 charts, <=6 cols in Simple view and separates anomaly wording', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/fraud-detection']}>
        <ViewModeProvider>
          <FraudDetection />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Payment #984001')).toBeTruthy()
    expect(container.querySelectorAll('[data-kpi="true"]').length).toBeLessThanOrEqual(3)
    expect(container.querySelectorAll('[data-chart="true"]').length).toBe(0)
    expect(container.querySelectorAll('table thead th').length).toBeLessThanOrEqual(5)
    expect(screen.getByText(/Unusualness scores \(0–1\) are not probabilities/i)).toBeTruthy()

    cleanup()
    const detailed = render(
      <MemoryRouter initialEntries={['/fraud-detection?view=detailed']}>
        <ViewModeProvider>
          <FraudDetection />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Scoring provenance:')).toBeTruthy()
    expect(detailed.container.querySelectorAll('[data-chart="true"]').length).toBe(2)
  })

  it('Review Cases enforces 3 queue cols, plain decision labels, confirmation dialog, and company review controls', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/investigations?case=CASE-4001']}>
        <ViewModeProvider>
          <InvestigationCenter />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText(/1\. What happened/i)).toBeTruthy()
    expect(container.querySelectorAll('table thead th').length).toBe(3)
    expect(screen.getByLabelText('Case progress')).toBeTruthy()

    const confirmBtn = screen.getByRole('button', { name: 'Confirm as fraud' })
    expect(confirmBtn.disabled).toBe(false)
    fireEvent.click(confirmBtn)
    expect(await screen.findByText(/Tell us why, so the team can follow up/i)).toBeTruthy()

    cleanup()
    mockPerms = ['fraud:read', 'cases:read']
    render(
      <MemoryRouter initialEntries={['/investigations?case=CASE-4001']}>
        <ViewModeProvider>
          <InvestigationCenter />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    const disabledBtn = await screen.findByRole('button', { name: 'Confirm as fraud' })
    expect(disabledBtn.disabled).toBe(true)
    expect(disabledBtn.getAttribute('title')).toMatch(/Only fraud analysts or admins/i)
  })

  it('Fraud Models shows Advanced banner, active quality sentences, 0 tables/charts in Simple view, and expands technical details in Detailed view', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/ml-lab']}>
        <ViewModeProvider>
          <MLModelLab />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByTestId('advanced-banner')).toBeTruthy()
    expect(screen.getByText(/Modest results on demo data\./i)).toBeTruthy()
    expect(container.querySelectorAll('table thead th').length).toBe(0)
    expect(container.querySelectorAll('[data-chart="true"]').length).toBe(0)

    cleanup()
    const detailed = render(
      <MemoryRouter initialEntries={['/ml-lab?view=detailed']}>
        <ViewModeProvider>
          <MLModelLab />
        </ViewModeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Experiment & Training Controls')).toBeTruthy()
    expect(detailed.container.querySelectorAll('[data-chart="true"]').length).toBe(1)
  })
})
