import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts'
import ChartCard from '../components/ChartCard'
import CopyRef from '../components/CopyRef'
import DataTable from '../components/DataTable'
import DetailDrawer from '../components/DetailDrawer'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import ExportButton from '../components/ExportButton'
import KpiCard from '../components/KpiCard'
import LoadingState from '../components/LoadingState'
import Money from '../components/Money'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import PageHeader from '../components/PageHeader'
import Pagination from '../components/Pagination'
import PlainSummary from '../components/PlainSummary'
import RiskBadge from '../components/RiskBadge'
import ScopeNote from '../components/ScopeNote'
import StatusBadge from '../components/StatusBadge'
import Term from '../components/Term'
import { useFilters } from '../context/FilterContext'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { useAuth } from '../context/AuthContext'
import { useDebounce } from '../hooks/useDebounce'
import { usePermissions } from '../hooks/usePermissions'
import { fraudService } from '../services/fraudService'
import { investigationService } from '../services/investigationService'
import { CHART_COLORS, RISK_COLOR_MAP } from '../utils/chartColors'
import { ALERT_STATUS_VALUES, SEVERITY_VALUES } from '../utils/constants'
import { formatFriendlyRef, formatFriendlyTime, formatIST, formatNumber } from '../utils/format'
import { ICONS } from '../utils/icons'
import { friendlyAnomalyBand, friendlyRisk, getEnumLabel } from '../utils/labels'
import { summarizeFraud } from '../utils/summaries'

function AlertStatusLabel({ status }) {
  if (status === 'OPEN') {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-sm bg-warning-tint text-on-warning-tint font-label text-label-sm">
        Pending Review
      </span>
    )
  }
  return <StatusBadge status={status} />
}

const SIMPLE_ALERT_COLS = ['transaction_id', 'amount', 'severity', 'status', 'actions']

export default function FraudDetection() {
  const auth = useAuth()
  const { filters, toQueryParams, setFilter } = useFilters()
  const { can } = usePermissions()
  const { addToast } = useToast()
  const { isSimple, isDetailed } = useViewMode()
  const navigate = useNavigate()

  const [analytics, setAnalytics] = useState(null)
  const [alertsData, setAlertsData] = useState({ items: [], page: 1, total: 0, total_pages: 1 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [severityFilter, setSeverityFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sourceFilter, setSourceFilter] = useState('')
  const [showMoreFilters, setShowMoreFilters] = useState(false)
  const [searchInput, setSearchInput] = useState('')
  const debouncedSearch = useDebounce(searchInput, 300)
  const [page, setPage] = useState(1)

  const [predictTxnId, setPredictTxnId] = useState('')
  const [predictBusy, setPredictBusy] = useState(false)

  const [selectedAlert, setSelectedAlert] = useState(null)
  const [alertDetail, setAlertDetail] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [investigateBusy, setInvestigateBusy] = useState(false)

  const queryParams = useMemo(() => toQueryParams(), [toQueryParams])

  const loadData = useCallback(
    async (signal) => {
      setLoading(true)
      setError(null)
      try {
        const alertParams = {
          date_from: queryParams.date_from,
          date_to: queryParams.date_to,
          page,
          page_size: isSimple ? 10 : 15,
          ...(severityFilter ? { severity: severityFilter } : {}),
          ...(statusFilter ? { status: statusFilter } : {}),
          ...(sourceFilter ? { alert_source: sourceFilter } : {}),
          ...(debouncedSearch ? { search: debouncedSearch } : {}),
        }
        const [anRes, alRes] = await Promise.all([
          fraudService.getFraudAnalytics(queryParams, signal),
          fraudService.listAlerts(alertParams, signal),
        ])
        setAnalytics(anRes)
        setAlertsData(alRes)
      } catch (err) {
        if (err.name === 'CanceledError' || err.name === 'AbortError') return
        setError(err)
      } finally {
        setLoading(false)
      }
    },
    [queryParams, page, severityFilter, statusFilter, sourceFilter, debouncedSearch],
  )

  useEffect(() => {
    const controller = new AbortController()
    loadData(controller.signal)
    return () => controller.abort()
  }, [loadData])

  async function openAlertDrawer(row) {
    setSelectedAlert(row)
    setDetailLoading(true)
    try {
      const detail = await fraudService.getAlertDetail(row.alert_id)
      setAlertDetail(detail)
    } catch (err) {
      addToast(err.message || 'Failed to load alert details', 'error')
    } finally {
      setDetailLoading(false)
    }
  }

  async function handleQuickPredict(e) {
    e.preventDefault()
    const txnId = predictTxnId.trim()
    if (!txnId) return
    setPredictBusy(true)
    try {
      const res = await fraudService.predictFraud({
        transaction_id: txnId,
        model_id: 'active',
        force: true,
        create_alert: true,
      })
      const score = res?.supervised_prediction?.risk_score
      addToast(
        `Checked ${txnId}: Risk ${score ?? '—'}${res?.alert ? ` (Alert ${res.alert.alert_id})` : ''}`,
        'success',
      )
      setPredictTxnId('')
      loadData()
    } catch (err) {
      addToast(err.message || 'Risk check failed', 'error')
    } finally {
      setPredictBusy(false)
    }
  }

  async function handleInvestigate(alertRow) {
    if (alertRow.case_id) {
      navigate(`/investigations?case=${encodeURIComponent(alertRow.case_id)}`)
      return
    }
    setInvestigateBusy(true)
    try {
      const created = await investigationService.createCase({ alert_id: alertRow.alert_id })
      const cid = created?.case_id || created?.case?.case_id
      addToast(`Opened case ${cid || ''}`, 'success')
      navigate(cid ? `/investigations?case=${encodeURIComponent(cid)}` : '/investigations')
    } catch (err) {
      addToast(err.message || 'Could not open review case', 'error')
    } finally {
      setInvestigateBusy(false)
    }
  }

  const riskBands = analytics?.risk_bands || { medium_min: 40, high_min: 70, critical_min: 90 }
  const scatterGroups = useMemo(() => {
    const pts = analytics?.scatter?.points || []
    return {
      LOW: pts.filter((p) => p.risk_level === 'LOW'),
      MEDIUM: pts.filter((p) => p.risk_level === 'MEDIUM'),
      HIGH: pts.filter((p) => p.risk_level === 'HIGH'),
      CRITICAL: pts.filter((p) => p.risk_level === 'CRITICAL'),
    }
  }, [analytics])

  const kpis = analytics?.kpis
  const splitCounts = analytics?.split_disclosure || {}
  const totalMethodAlerts = (analytics?.risk_breakdown?.by_payment_method || []).reduce((s, r) => s + r.count, 0)
  const totalCatAlerts = (analytics?.risk_breakdown?.by_merchant_category || []).reduce((s, r) => s + r.count, 0)

  const columns = [
    {
      key: 'transaction_id',
      label: isDetailed ? 'Payment ID' : 'Reference',
      render: (r) => <CopyRef id={r.transaction_id} />,
    },
    {
      key: 'customer_id',
      label: 'Customer',
      render: (r) => <CopyRef id={r.customer_id} />,
    },
    {
      key: 'amount',
      label: 'Amount',
      render: (r) => <Money value={r.transaction_amount} />,
    },
    {
      key: 'score',
      label: 'Risk / Score',
      render: (r) =>
        r.alert_source === 'anomaly' && r.risk_score == null ? (
          <span
            className="font-label text-label-sm text-on-info-tint tabular-nums"
            title="Unusualness check (not a fraud probability)"
          >
            {isDetailed
              ? `Unusual ${r.anomaly_score !== null && r.anomaly_score !== undefined ? Number(r.anomaly_score).toFixed(2) : '—'}`
              : `Unusual: ${friendlyAnomalyBand(r.anomaly_score)}`}
          </span>
        ) : (
          <span className="font-mono text-mono-sm font-semibold tabular-nums text-text-primary">
            {isDetailed ? r.risk_score ?? '—' : friendlyRisk(r.severity)}
          </span>
        ),
    },
    {
      key: 'model',
      label: 'Model',
      render: (r) => (
        <span className="text-body-sm text-on-purple-tint font-medium">
          {r.model_name || '—'} {r.model_version ? `v${r.model_version}` : ''}
        </span>
      ),
    },
    {
      key: 'severity',
      label: 'Risk Level',
      render: (r) => <RiskBadge level={r.severity} />,
    },
    {
      key: 'status',
      label: 'Status',
      render: (r) => <AlertStatusLabel status={r.status} />,
    },
    {
      key: 'actions',
      label: 'Action',
      render: (r) => (
        <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
          {r.case_id ? (
            <button
              type="button"
              onClick={() => navigate(`/investigations?case=${encodeURIComponent(r.case_id)}`)}
              className="text-on-teal-tint font-label text-label-md hover:underline"
            >
              Review
            </button>
          ) : can('cases:write') ? (
            <button
              type="button"
              disabled={investigateBusy}
              onClick={() => handleInvestigate(r)}
              className="text-on-teal-tint font-label text-label-md hover:underline disabled:opacity-50"
            >
              Review
            </button>
          ) : (
            <button
              type="button"
              disabled
              title="Only fraud analysts or admins can open a review case"
              className="text-text-secondary/70 font-label text-label-md cursor-not-allowed mr-2"
            >
              Review
            </button>
          )}
          <button
            type="button"
            onClick={() => openAlertDrawer(r)}
            className="text-text-secondary font-label text-label-md hover:underline"
          >
            Inspect
          </button>
        </div>
      ),
    },
  ]

  const visibleColumns = isSimple ? SIMPLE_ALERT_COLS : columns.map((c) => c.key)

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Suspicious payments"
        helpKey="fraud"
        subtitle="What should I check first? See payments held for review."
        actions={
          <>
            {can('cases:read') && (
              <button
                type="button"
                onClick={() => navigate('/investigations')}
                className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 min-h-[44px]"
              >
                Review now
              </button>
            )}
            {isDetailed && (
              <ExportButton
                label="Download Alerts CSV"
                onExport={async () => {
                  await fraudService.exportAlertsCsv({
                    date_from: queryParams.date_from,
                    date_to: queryParams.date_to,
                    ...(severityFilter ? { severity: severityFilter } : {}),
                    ...(statusFilter ? { status: statusFilter } : {}),
                    ...(sourceFilter ? { alert_source: sourceFilter } : {}),
                    ...(debouncedSearch ? { search: debouncedSearch } : {}),
                  })
                  addToast('Alerts CSV downloaded', 'success')
                }}
              />
              {auth?.user?.role === 'company' && (
                <p className="text-body-sm text-text-secondary">
                  Risk checks come from PayGuard's general model, which was trained on demo data. They are warning signs, not proof.
                </p>
              )}
            )}
          </>
        }
      />

      <ScopeNote scope={analytics?.scope} />

      {loading && !analytics ? (
        <LoadingState lines={6} />
      ) : error ? (
        <ErrorState error={error} onRetry={() => loadData()} />
      ) : (
        <>
          <PlainSummary
            text={summarizeFraud(analytics)}
            note="Risk scores are warning signs only — never proof of fraud. Unusualness scores (0–1) are not probabilities."
          />

          {/* KPI Section: 3 in Simple view, all 5 when Detailed */}
          <section
            className={`grid grid-cols-1 sm:grid-cols-2 ${isSimple ? 'lg:grid-cols-3' : 'lg:grid-cols-5'} gap-gutter-md`}
            aria-label="Suspicious payment summary numbers"
          >
            <KpiCard
              label="To review"
              termKey="potentialFraudAlerts"
              value={formatNumber(kpis?.flagged_transactions?.value)}
              subtitle={`${formatNumber(kpis?.flagged_transactions?.pct_of_volume)}% of payments in period`}
              tone="warning"
            />
            <KpiCard
              label="High risk"
              termKey="riskScore"
              value={formatNumber(kpis?.high_risk_transactions?.value)}
              subtitle={
                isDetailed
                  ? kpis?.high_risk_transactions?.caption || `Risk level >= ${riskBands.high_min}`
                  : 'Payments marked review soon or now'
              }
              tone="danger"
            />
            <KpiCard
              label="Waiting for review"
              value={formatNumber(kpis?.pending_investigations?.value)}
              subtitle={`${kpis?.pending_investigations?.breaching_sla ?? 0} overdue · open cases`}
              onClick={can('cases:read') ? () => navigate('/investigations') : undefined}
            />
            {isDetailed && (
              <>
                <KpiCard
                  label="Avg Supervised Risk Score"
                  value={
                    kpis?.avg_risk_score !== null && kpis?.avg_risk_score !== undefined
                      ? Number(kpis.avg_risk_score).toFixed(1)
                      : '—'
                  }
                  subtitle="Scored payments mean (0–100)"
                />
                <KpiCard
                  label="Fraud confirmed by an analyst"
                  termKey="confirmedFraudCases"
                  value={formatNumber(kpis?.confirmed_fraud_cases)}
                  subtitle="Human dispositions only"
                />
              </>
            )}
          </section>

          {/* Small Risk Legend */}
          <section
            aria-label="Risk level guide"
            className="bg-card border border-border-subtle rounded-md px-4 py-2.5 flex flex-wrap items-center gap-3 text-label-sm font-label text-text-secondary"
          >
            <span className="text-text-primary font-semibold">Risk guide:</span>
            <span className="px-2 py-0.5 rounded-sm bg-teal-tint text-on-teal-tint">
              {friendlyRisk('LOW')}
              {isDetailed ? ` (0–${riskBands.medium_min - 1})` : ''}
            </span>
            <span className="px-2 py-0.5 rounded-sm bg-info-tint text-on-info-tint">
              {friendlyRisk('MEDIUM')}
              {isDetailed ? ` (${riskBands.medium_min}–${riskBands.high_min - 1})` : ''}
            </span>
            <span className="px-2 py-0.5 rounded-sm bg-warning-tint text-on-warning-tint">
              {friendlyRisk('HIGH')}
              {isDetailed ? ` (${riskBands.high_min}–${riskBands.critical_min - 1})` : ''}
            </span>
            <span className="px-2 py-0.5 rounded-sm bg-danger-tint text-on-danger-tint">
              {friendlyRisk('CRITICAL')}
              {isDetailed ? ` (${riskBands.critical_min}–100)` : ''}
            </span>
          </section>

          {/* Main Queue */}
          <section className="flex flex-col gap-3">
            <div className="bg-card border border-border-subtle rounded-md p-4 flex flex-col gap-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="font-headline text-headline-md text-text-primary">Flagged Payments Queue</h2>
                  <p className="text-body-sm text-text-secondary">
                    Flagged as a warning sign — an analyst decides whether it is fraud or a false alarm.
                  </p>
                </div>
                {can('fraud:predict') && (
                  <form onSubmit={handleQuickPredict} className="flex items-center gap-1.5">
                    <input
                      type="text"
                      value={predictTxnId}
                      onChange={(e) => setPredictTxnId(e.target.value)}
                      placeholder="Payment reference…"
                      aria-label="Payment reference to check"
                      className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle font-mono text-mono-sm text-text-primary w-36"
                    />
                    <button
                      type="submit"
                      disabled={predictBusy || !predictTxnId.trim()}
                      className="px-3 py-1.5 rounded bg-primary-deep text-on-primary-deep font-label text-label-md disabled:opacity-50"
                    >
                      {predictBusy ? 'Checking…' : 'Check risk'}
                    </button>
                  </form>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-border-subtle">
                <input
                  type="search"
                  value={searchInput}
                  onChange={(e) => {
                    setSearchInput(e.target.value)
                    setPage(1)
                  }}
                  placeholder="Search alert or payment…"
                  aria-label="Search alerts"
                  className="px-3 py-1.5 rounded bg-surface border border-border-subtle text-body-sm text-text-primary w-48"
                />
                <select
                  aria-label="Date range"
                  value={filters.range}
                  onChange={(e) => setFilter('range', e.target.value)}
                  className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
                >
                  <option value="today">Today</option>
                  <option value="7d">Last 7 days</option>
                  <option value="30d">Last 30 days</option>
                  <option value="90d">Last 90 days</option>
                </select>
                <select
                  aria-label="Filter by severity"
                  value={severityFilter}
                  onChange={(e) => {
                    setSeverityFilter(e.target.value)
                    setPage(1)
                  }}
                  className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
                >
                  <option value="">All risk levels</option>
                  {SEVERITY_VALUES.filter((s) => s !== 'INFO').map((s) => (
                    <option key={s} value={s}>{friendlyRisk(s)}</option>
                  ))}
                </select>
                <select
                  aria-label="Filter by status"
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value)
                    setPage(1)
                  }}
                  className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
                >
                  <option value="">All statuses</option>
                  {ALERT_STATUS_VALUES.map((s) => (
                    <option key={s} value={s}>
                      {isDetailed ? (s === 'OPEN' ? 'Pending Review' : s) : getEnumLabel('CASE_STATUSES', s)}
                    </option>
                  ))}
                </select>

                {(isDetailed || showMoreFilters) && (
                  <select
                    aria-label="Filter by alert source"
                    value={sourceFilter}
                    onChange={(e) => {
                      setSourceFilter(e.target.value)
                      setPage(1)
                    }}
                    className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
                  >
                    <option value="">All alert sources</option>
                    <option value="supervised">{getEnumLabel('ALERT_SOURCES', 'supervised')}</option>
                    <option value="anomaly">{getEnumLabel('ALERT_SOURCES', 'anomaly')}</option>
                    <option value="manual">{getEnumLabel('ALERT_SOURCES', 'manual')}</option>
                  </select>
                )}

                {isSimple && (
                  <button
                    type="button"
                    aria-expanded={showMoreFilters}
                    onClick={() => setShowMoreFilters((v) => !v)}
                    className="ml-auto inline-flex items-center gap-1 px-2.5 py-1 rounded border border-border-subtle bg-surface text-label-sm font-label text-text-secondary hover:text-text-primary"
                  >
                    <span>{showMoreFilters ? 'Fewer filters' : 'More filters'}</span>
                  </button>
                )}
              </div>
            </div>

            <DataTable
              columns={columns}
              visibleColumns={visibleColumns}
              rows={alertsData.items || []}
              rowKey={(r) => r.alert_id}
              onRowClick={openAlertDrawer}
              emptyTitle="No suspicious payment alerts match these filters"
              emptyMessage="Try picking a longer period or clearing risk level and status filters."
            />
            <Pagination
              page={alertsData.page || page}
              totalPages={alertsData.total_pages || 1}
              total={alertsData.total || 0}
              onPageChange={setPage}
            />
          </section>

          <MoreDetails count={3} label="Show more details">
            {Object.keys(splitCounts).length > 0 && (
              <div className="flex items-start gap-2.5 px-4 py-2.5 rounded-md bg-info-tint/60 border border-border-subtle text-body-sm text-text-primary">
                <ICONS.info size={18} className="text-on-info-tint shrink-0 mt-0.5" aria-hidden="true" />
                <p>
                  <strong>Scoring provenance:</strong> Predictions include{' '}
                  {Object.entries(splitCounts)
                    .map(([k, v]) => `${k}: ${formatNumber(v)}`)
                    .join(' · ')}
                  . Historical rows before the training cutoff are in-sample; model metrics in Fraud Models come only from the held-out test split.
                </p>
              </div>
            )}

            <section className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
              <ChartCard
                className="lg:col-span-6"
                title="Payment amount vs risk level"
                badge="ML SCORING"
                subtitle={
                  analytics?.scatter?.sampled
                    ? `Showing ${formatNumber(analytics.scatter.shown)} of ${formatNumber(analytics.scatter.total)} scored payments`
                    : `${formatNumber(analytics?.scatter?.shown)} scored payments`
                }
                empty={(analytics?.scatter?.points?.length || 0) === 0}
                ariaSummary="Scatter chart comparing supervised risk score from 0 to 100 against payment amount in INR."
              >
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <ScatterChart margin={{ top: 10, right: 16, bottom: 8, left: 8 }}>
                      <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
                      <XAxis
                        type="number"
                        dataKey="risk_score"
                        name="Risk Score"
                        domain={[0, 100]}
                        tick={{ fontSize: 11, fill: '#5B6762' }}
                      />
                      <YAxis
                        type="number"
                        dataKey="amount"
                        name="Amount"
                        tickFormatter={(v) => `₹${Math.round(v / 1000)}k`}
                        tick={{ fontSize: 11, fill: '#5B6762' }}
                      />
                      <ZAxis range={[36, 64]} />
                      <ReferenceLine x={riskBands.medium_min} stroke={CHART_COLORS.warning} strokeDasharray="3 3" />
                      <ReferenceLine x={riskBands.high_min} stroke={CHART_COLORS.danger} strokeDasharray="4 2" />
                      <ReferenceLine x={riskBands.critical_min} stroke="#7A2E2A" strokeDasharray="2 2" />
                      <Tooltip
                        cursor={{ strokeDasharray: '3 3' }}
                        formatter={(value, name) =>
                          name === 'Amount' ? `₹${Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 })}` : value
                        }
                      />
                      <Scatter name="Looks normal" data={scatterGroups.LOW} fill={RISK_COLOR_MAP.LOW} shape="circle" />
                      <Scatter name="Worth a glance" data={scatterGroups.MEDIUM} fill={RISK_COLOR_MAP.MEDIUM} shape="triangle" />
                      <Scatter name="Review soon" data={scatterGroups.HIGH} fill={RISK_COLOR_MAP.HIGH} shape="diamond" />
                      <Scatter name="Review now" data={scatterGroups.CRITICAL} fill={RISK_COLOR_MAP.CRITICAL} shape="star" />
                    </ScatterChart>
                  </ResponsiveContainer>
                </div>
                <div className="flex flex-wrap gap-4 text-label-sm font-label text-text-secondary">
                  <span>Cut-offs: Worth a glance ≥ {riskBands.medium_min}</span>
                  <span>Review soon ≥ {riskBands.high_min}</span>
                  <span>Review now ≥ {riskBands.critical_min}</span>
                </div>
              </ChartCard>

              <ChartCard
                className="lg:col-span-6"
                title="Where alerts come from & unusualness spread"
                termKey="anomalyScore"
                subtitle="Alert counts by method/category vs unusual-behaviour score (0–1, not a probability)"
              >
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-body-sm">
                  <div className="p-3.5 rounded bg-card-elevated border border-border-subtle">
                    <span className="text-text-secondary block font-medium mb-2">Alerts by payment method</span>
                    {(analytics?.risk_breakdown?.by_payment_method || []).length === 0 ? (
                      <span className="text-text-secondary">No alerts in window</span>
                    ) : (
                      <div className="flex flex-col gap-1.5">
                        {analytics.risk_breakdown.by_payment_method.slice(0, 4).map((row) => (
                          <div key={row.label} className="flex justify-between">
                            <span>{row.label}</span>
                            <span className="tabular-nums font-semibold text-text-primary">
                              {row.count} ({totalMethodAlerts ? Math.round((row.count / totalMethodAlerts) * 100) : 0}%)
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="p-3.5 rounded bg-card-elevated border border-border-subtle">
                    <span className="text-text-secondary block font-medium mb-2">Alerts by category</span>
                    {(analytics?.risk_breakdown?.by_merchant_category || []).length === 0 ? (
                      <span className="text-text-secondary">No alerts in window</span>
                    ) : (
                      <div className="flex flex-col gap-1.5">
                        {analytics.risk_breakdown.by_merchant_category.slice(0, 4).map((row) => (
                          <div key={row.label} className="flex justify-between">
                            <span>{row.label}</span>
                            <span className="tabular-nums font-semibold text-text-primary">
                              {row.count} ({totalCatAlerts ? Math.round((row.count / totalCatAlerts) * 100) : 0}%)
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
                <div className="h-36 w-full mt-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics?.anomaly_histogram || []} margin={{ top: 4, right: 8, left: -12, bottom: 0 }}>
                      <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="bin" tick={{ fontSize: 10, fill: '#5B6762' }} />
                      <YAxis tick={{ fontSize: 10, fill: '#5B6762' }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Unusualness Score Count" fill={CHART_COLORS.info} radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </section>
          </MoreDetails>

          {can('cases:read') && (
            <NextStep
              text="Open the Review Cases queue to check evidence and record an analyst decision."
              actionLabel="Open Review Cases"
              to="/investigations"
            />
          )}
        </>
      )}

      <DetailDrawer
        open={Boolean(selectedAlert)}
        title={
          selectedAlert
            ? isDetailed
              ? `${selectedAlert.alert_id} · ${selectedAlert.transaction_id}`
              : `${formatFriendlyRef(selectedAlert.alert_id)} · ${formatFriendlyRef(selectedAlert.transaction_id)}`
            : 'Alert Details'
        }
        subtitle={
          selectedAlert
            ? isDetailed
              ? `Source: ${selectedAlert.alert_source} · Created ${formatIST(selectedAlert.created_at)}`
              : `${getEnumLabel('ALERT_SOURCES', selectedAlert.alert_source)} · ${formatFriendlyTime(selectedAlert.created_at)}`
            : ''
        }
        onClose={() => {
          setSelectedAlert(null)
          setAlertDetail(null)
        }}
        footer={
          selectedAlert &&
          (selectedAlert.case_id ? (
            <button
              type="button"
              onClick={() => navigate(`/investigations?case=${encodeURIComponent(selectedAlert.case_id)}`)}
              className="w-full py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md"
            >
              Review {isDetailed ? selectedAlert.case_id : formatFriendlyRef(selectedAlert.case_id)}
            </button>
          ) : can('cases:write') ? (
            <button
              type="button"
              disabled={investigateBusy}
              onClick={() => handleInvestigate(selectedAlert)}
              className="w-full py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md disabled:opacity-50"
            >
              {investigateBusy ? 'Opening Case…' : 'Open Review Case'}
            </button>
          ) : null)
        }
      >
        {detailLoading ? (
          <LoadingState lines={4} />
        ) : alertDetail ? (
          <div className="flex flex-col gap-4 text-body-sm">
            <div className="grid grid-cols-2 gap-3">
              <div className="p-3 rounded bg-card-elevated border border-border-subtle">
                <span className="text-text-secondary block">Amount & Merchant</span>
                <div className="font-semibold text-text-primary mt-1">
                  <Money value={alertDetail.transaction?.transaction_amount} /> · {alertDetail.transaction?.merchant_name || '—'}
                </div>
              </div>
              <div className="p-3 rounded bg-card-elevated border border-border-subtle">
                <span className="text-text-secondary block">Risk / Unusualness (not proof)</span>
                <div className="font-mono text-mono-sm font-semibold text-text-primary mt-1">
                  Risk: {alertDetail.alert?.risk_score ?? '—'} · Unusual:{' '}
                  {alertDetail.alert?.anomaly_score !== null && alertDetail.alert?.anomaly_score !== undefined
                    ? Number(alertDetail.alert.anomaly_score).toFixed(3)
                    : '—'}
                </div>
              </div>
            </div>
            <div className="p-3.5 rounded bg-purple-tint border border-border-subtle">
              <div className="font-label text-label-md text-on-purple-tint mb-2">
                <Term termKey="topFactors" label="What stood out (patterns, not proven causes)" />
              </div>
              {Array.isArray(alertDetail.top_factors) && alertDetail.top_factors.length > 0 ? (
                <ul className="flex flex-col gap-1.5">
                  {alertDetail.top_factors.map((f, i) => (
                    <li key={i} className="flex justify-between font-mono text-mono-sm">
                      <span>{f.feature}</span>
                      <span className={f.contribution >= 0 ? 'text-on-danger-tint' : 'text-on-teal-tint'}>
                        {f.contribution >= 0 ? `+${Number(f.contribution).toFixed(3)}` : Number(f.contribution).toFixed(3)}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-text-secondary">
                  Overall feature importance applies (no per-payment breakdown was recorded for this model).
                </p>
              )}
            </div>
          </div>
        ) : (
          <EmptyState title="Alert details unavailable" />
        )}
      </DetailDrawer>
    </div>
  )
}
