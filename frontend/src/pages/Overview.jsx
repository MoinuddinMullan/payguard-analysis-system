import { useMemo } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import ChartCard from '../components/ChartCard'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import ExportButton from '../components/ExportButton'
import KpiCard from '../components/KpiCard'
import LoadingState from '../components/LoadingState'
import Money from '../components/Money'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import PageHeader from '../components/PageHeader'
import PlainSummary from '../components/PlainSummary'
import ScopeNote from '../components/ScopeNote'
import StatusBadge from '../components/StatusBadge'
import Term from '../components/Term'
import WelcomeTour from '../components/WelcomeTour'
import { useFilters } from '../context/FilterContext'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { useApi } from '../hooks/useApi'
import { usePermissions } from '../hooks/usePermissions'
import { useAuth } from '../context/AuthContext'
import { getOverview } from '../services/analyticsService'
import { downloadReport, generateReport } from '../services/reportService'
import { CHART_COLORS } from '../utils/chartColors'
import { PAYMENT_METHOD_LABELS } from '../utils/constants'
import {
  formatDelta,
  formatFriendlyRef,
  formatINRCompact,
  formatISTTimeOnly,
  formatNumber,
  formatPercent,
} from '../utils/format'
import { ICONS } from '../utils/icons'
import { friendlyReason, friendlyStatus } from '../utils/labels'
import { summarizeOverview } from '../utils/summaries'

const STATUS_DONUT_COLOR = {
  SUCCESS: CHART_COLORS.success,
  FAILED: CHART_COLORS.failed,
  PENDING: CHART_COLORS.pending,
  FLAGGED: CHART_COLORS.flagged,
}

export default function Overview() {
  const auth = useAuth()
  const filters = useFilters()
  const navigate = useNavigate()
  const toast = useToast()
  const { can } = usePermissions()
  const { isSimple, isDetailed } = useViewMode()

  const { data, loading, error, reload } = useApi(
    (signal) => getOverview(filters?.rangeQuery || { range: '30d' }, signal),
    [JSON.stringify(filters?.rangeQuery || {})],
  )

  async function handleExportDashboard() {
    try {
      const rep = await generateReport({
        report_type: 'MONTHLY_PAYMENT_PERFORMANCE',
        title: 'Overview Dashboard Export',
        date_range: {
          range: filters?.range || '30d',
          from: filters?.dateFrom || undefined,
          to: filters?.dateTo || undefined,
        },
      })
      await downloadReport(rep.report_id, 'csv')
      toast?.push(`Dashboard exported (${rep.report_id}).`, { tone: 'success' })
    } catch (err) {
      toast?.push(err?.message || 'Unable to export dashboard.', { tone: 'danger' })
    }
  }

  const kpis = data?.kpis
  const totalTxns = kpis?.total_transactions?.value || 0
  const targetSla = data?.kpi_targets?.success_rate_pct
  const srDelta = formatDelta(kpis?.success_rate?.delta_pct)
  const valDelta = formatDelta(kpis?.total_transaction_value?.delta_pct)

  const quickActions = useMemo(
    () => [
      {
        key: 'find',
        title: 'Find a payment',
        desc: 'Look up a payment, customer, or merchant.',
        to: '/transactions',
        icon: ICONS.transactions,
        permitted: can('transactions:read'),
        lockedReason: 'Only analysts and admins can look up individual payments.',
      },
      {
        key: 'failures',
        title: 'See why payments fail',
        desc: 'Spot top error reasons and failure spikes.',
        to: '/payment-analytics',
        icon: ICONS.paymentAnalytics,
        permitted: can('analytics:read'),
        lockedReason: 'Not available for your account.',
      },
      {
        key: 'fraud',
        title: 'Review suspicious payments',
        desc: 'See payments held for a double-check.',
        to: '/fraud-detection',
        icon: ICONS.fraud,
        permitted: can('fraud:read'),
        lockedReason: 'Only fraud analysts, finance analysts, and admins can check suspicious payments.',
      },
      {
        key: 'reports',
        title: 'Download a report',
        desc: 'Get a clean summary file in three steps.',
        to: '/reports',
        icon: ICONS.reports,
        permitted: can('reports:read'),
        lockedReason: 'Not available for your account.',
      },
    ],
    [can],
  )

  const attentionItems = useMemo(() => {
    if (!data) return []
    const items = []
    const firstCase = (data.latest_alerts || []).find((a) => a.case_id)
    if (can('cases:read') && (firstCase || (kpis?.potential_fraud_alerts?.value || 0) > 0)) {
      items.push({
        key: 'cases',
        label: firstCase
          ? `${isDetailed ? firstCase.case_id : formatFriendlyRef(firstCase.case_id)} waiting for review`
          : 'Flagged payments need review',
        detail: `${formatNumber(kpis?.potential_fraud_alerts?.value || 0)} payments need a double-check`,
        to: firstCase ? `/investigations?case=${encodeURIComponent(firstCase.case_id)}` : '/investigations',
        cta: 'Review case',
        tone: 'warning',
      })
    } else if (can('fraud:read') && (kpis?.potential_fraud_alerts?.value || 0) > 0) {
      items.push({
        key: 'fraud',
        label: 'Flagged payments to double-check',
        detail: `${formatNumber(kpis?.potential_fraud_alerts?.value || 0)} payments held for a check`,
        to: '/fraud-detection',
        cta: 'View alerts',
        tone: 'warning',
      })
    }

    const topReason = data.failure_reasons?.[0]
    if (can('analytics:read') && topReason) {
      items.push({
        key: 'failure',
        label: `Most failures: ${friendlyReason(topReason.reason)}`,
        detail: `${formatNumber(topReason.count)} failed (${formatPercent(topReason.pct, 1)} of failures)`,
        to: `/payment-analytics?failure_reason=${encodeURIComponent(topReason.reason)}`,
        cta: 'See why',
        tone: 'danger',
      })
    }

    const topHotspot = data.failed_hotspots?.[0]
    if (can('analytics:read') && topHotspot) {
      items.push({
        key: 'hotspot',
        label: `Hotspot: ${topHotspot.label}`,
        detail: `${formatPercent(topHotspot.failure_rate, 1)} failure rate`,
        to: '/payment-analytics',
        cta: 'Inspect',
        tone: 'neutral',
      })
    } else if (can('reports:read') && items.length < 3) {
      items.push({
        key: 'report',
        label: 'Share summary with your team',
        detail: 'Download current metrics as CSV or PDF.',
        to: '/reports',
        cta: 'Open reports',
        tone: 'neutral',
      })
    }
    return items.slice(0, 3)
  }, [data, kpis, can])

  const topFiveReasons = useMemo(() => (data?.failure_reasons || []).slice(0, 5), [data])
  const attentionCount = attentionItems.length
  const isHealthy = Boolean(data) && attentionCount === 0 && (kpis?.success_rate?.value ?? 100) >= 95

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Home"
        helpKey="overview"
        subtitle="Are payments healthy? Check overall status, top problems, and what to do next."
        actions={
          <>
            {isDetailed && (
              <button
                type="button"
                onClick={reload}
                disabled={loading}
                className="inline-flex items-center gap-2 px-3.5 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated disabled:opacity-50"
              >
                <ICONS.refresh size={16} aria-hidden="true" />
                <span>{loading ? 'Refreshing…' : 'Refresh'}</span>
                {data?.refreshed_at && (
                  <span className="text-text-secondary font-normal hidden sm:inline">
                    ({formatISTTimeOnly(data.refreshed_at)})
                  </span>
                )}
              </button>
            )}
            {isDetailed && can('reports:generate') && (
              <ExportButton
                label="Download report"
                onExport={handleExportDashboard}
                disabled={!data}
              />
            )}
            {can('transactions:read') ? (
              <Link
                to="/transactions"
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 min-h-[44px]"
              >
                Find a payment
              </Link>
            ) : can('reports:read') ? (
              <Link
                to="/reports"
                className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 min-h-[44px]"
              >
                Download a report
              </Link>
            ) : null}
          </>
        }
      />

      {auth?.user?.role === 'company' && (
        <p className="text-body-sm text-text-secondary">
          Risk checks come from PayGuard's general model, which was trained on demo data. They are warning signs, not proof.
        </p>
      )}

      {data?.scope && <ScopeNote scope={data.scope} />}

      {loading && !data ? (
        <LoadingState lines={8} />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data || totalTxns === 0 ? (
        <EmptyState
          title="No payments in this time period"
          message="Try picking a longer period to see payment volume and risk alerts."
          showJumpToDataRange
        />
      ) : (
        <>
          <div
            data-testid="home-health-banner"
            className={`flex flex-wrap items-center justify-between gap-3 px-4 py-3 rounded-md border text-body-md font-medium ${
              isHealthy
                ? 'bg-teal-tint/45 border-primary/40 text-on-teal-tint'
                : 'bg-warning-tint/60 border-warning/40 text-on-warning-tint'
            }`}
          >
            <div className="flex items-center gap-2.5">
              {isHealthy ? (
                <ICONS.check size={20} aria-hidden="true" />
              ) : (
                <ICONS.warning size={20} aria-hidden="true" />
              )}
              <span>
                {isHealthy
                  ? 'Everything looks healthy right now.'
                  : `${attentionCount} ${attentionCount === 1 ? 'thing needs' : 'things need'} your attention.`}
              </span>
            </div>
            {isSimple && (
              <button
                type="button"
                onClick={reload}
                disabled={loading}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-card border border-border-subtle text-label-sm font-label text-text-primary hover:bg-card-elevated disabled:opacity-50"
              >
                <ICONS.refresh size={13} aria-hidden="true" />
                <span>{loading ? 'Updating…' : 'Refresh'}</span>
              </button>
            )}
          </div>

          <PlainSummary
            text={summarizeOverview(data)}
            note="Risk scores are warning signs, not proof of fraud. Only a person can confirm fraud."
          />

          {isSimple && <WelcomeTour inlineOnly />}

          <section aria-label="What do you want to do?" className="flex flex-col gap-2.5">
            <h2 className="font-headline text-headline-md text-text-primary">What do you want to do?</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
              {quickActions.map((qa) => {
                const Icon = qa.icon
                if (qa.permitted) {
                  return (
                    <Link
                      key={qa.key}
                      to={qa.to}
                      className="group bg-card border border-border-subtle rounded-md p-4 shadow-[0_1px_2px_rgba(36,59,58,0.04)] hover:border-border-active hover:bg-card-elevated transition-colors flex items-start gap-3 min-h-[44px]"
                    >
                      <span className="w-9 h-9 rounded bg-teal-tint text-on-teal-tint flex items-center justify-center shrink-0">
                        <Icon size={18} aria-hidden="true" />
                      </span>
                      <div className="min-w-0">
                        <span className="font-label text-label-md text-text-primary block group-hover:text-on-teal-tint">
                          {qa.title}
                        </span>
                        <span className="text-body-sm text-text-secondary block mt-0.5">{qa.desc}</span>
                      </div>
                    </Link>
                  )
                }
                return (
                  <button
                    key={qa.key}
                    type="button"
                    disabled
                    title={qa.lockedReason}
                    className="text-left bg-surface border border-border-subtle rounded-md p-4 opacity-70 cursor-not-allowed flex items-start gap-3 min-h-[44px]"
                  >
                    <span className="w-9 h-9 rounded bg-card-elevated text-text-secondary flex items-center justify-center shrink-0">
                      <ICONS.lock size={18} aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <span className="font-label text-label-md text-text-secondary block">{qa.title}</span>
                      <span className="text-label-sm text-text-secondary block mt-0.5">{qa.lockedReason}</span>
                    </div>
                  </button>
                )
              })}
            </div>
          </section>

          {/* KPI Section: 3 numbers in Simple view */}
          {isSimple ? (
            <section className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-md" aria-label="Key numbers">
              <KpiCard
                label="Money processed"
                value={formatINRCompact(kpis.total_transaction_value.value)}
                deltaPct={kpis.total_transaction_value.delta_pct}
                subtitle={`${formatNumber(totalTxns)} total payments`}
              />
              <KpiCard
                label="Payments that went through"
                termKey="successRate"
                value={`${Math.round(kpis.success_rate.value || 0)} of 100`}
                deltaPct={kpis.success_rate.delta_pct}
                tone="success"
                subtitle={`${formatNumber(kpis.failed_payments.value)} failed · exact ${formatPercent(kpis.success_rate.value, 1)}`}
                onClick={can('transactions:read') ? () => navigate('/transactions?status=SUCCESS') : undefined}
              />
              <KpiCard
                label="Payments to double-check"
                termKey="potentialFraudAlerts"
                value={formatNumber(kpis.potential_fraud_alerts.value)}
                deltaPct={kpis.potential_fraud_alerts.delta_pct}
                invertDelta
                tone="warning"
                subtitle="Warning sign, not confirmed fraud"
                onClick={can('fraud:read') ? () => navigate('/fraud-detection') : undefined}
              />
            </section>
          ) : (
            <section className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md" aria-label="Key performance indicators">
              <article className="lg:col-span-4 bg-card border border-border-subtle rounded-md p-5 shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col justify-between gap-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className="font-label text-label-md text-text-secondary block">
                      Total Transaction Value (all statuses)
                    </span>
                    <span className="font-metric text-display-lg text-text-primary tabular-nums mt-1 block">
                      {formatINRCompact(kpis.total_transaction_value.value)}
                    </span>
                  </div>
                  {kpis.total_transaction_value.delta_pct !== null && (
                    <span className="px-2.5 py-1 rounded-sm bg-teal-tint text-on-teal-tint font-label text-label-sm tabular-nums">
                      {valDelta.text}
                    </span>
                  )}
                </div>
                <div className="grid grid-cols-2 gap-2 text-body-sm">
                  <div>
                    <span className="text-text-secondary block">Settled value</span>
                    <strong className="tabular-nums text-on-teal-tint">
                      {formatINRCompact(kpis.total_transaction_value.value_success)}
                    </strong>
                  </div>
                  <div>
                    <span className="text-text-secondary block">Failed value</span>
                    <strong className="tabular-nums text-on-danger-tint">
                      {formatINRCompact(kpis.total_transaction_value.value_failed)}
                    </strong>
                  </div>
                </div>
                <div className="flex items-center justify-between text-body-sm text-text-secondary pt-2 border-t border-border-subtle">
                  <span>Previous period: {formatINRCompact(kpis.total_transaction_value.previous)}</span>
                  <span className="tabular-nums">{formatNumber(totalTxns)} txns</span>
                </div>
              </article>

              <article className="lg:col-span-4 bg-card border border-border-subtle rounded-md p-5 shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col justify-between gap-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className="font-label text-label-md text-text-secondary block">
                      <Term termKey="successRate" label="Payment Success Rate" />
                    </span>
                    <span className="font-metric text-display-lg text-on-teal-tint tabular-nums mt-1 block">
                      {formatPercent(kpis.success_rate.value, 2)}
                    </span>
                  </div>
                  {kpis.success_rate.delta_pct !== null && (
                    <span className="px-2.5 py-1 rounded-sm bg-teal-tint text-on-teal-tint font-label text-label-sm tabular-nums">
                      {srDelta.text}
                    </span>
                  )}
                </div>
                <div className="flex flex-col gap-1.5">
                  <div className="h-2.5 rounded-full bg-surface overflow-hidden flex">
                    <div
                      className="bg-primary"
                      style={{ width: `${Math.min(100, (kpis.successful_payments.value / Math.max(1, totalTxns)) * 100)}%` }}
                    />
                    <div
                      className="bg-danger"
                      style={{ width: `${Math.min(100, (kpis.failed_payments.value / Math.max(1, totalTxns)) * 100)}%` }}
                    />
                    <div
                      className="bg-warning"
                      style={{ width: `${Math.min(100, ((kpis.pending_payments + kpis.flagged_payments) / Math.max(1, totalTxns)) * 100)}%` }}
                    />
                  </div>
                  <div className="flex justify-between text-label-sm font-label text-text-secondary tabular-nums">
                    <span>{formatNumber(kpis.successful_payments.value)} went through</span>
                    <span>{formatNumber(kpis.failed_payments.value)} failed</span>
                  </div>
                </div>
                <div className="flex items-center justify-between text-body-sm text-text-secondary pt-2 border-t border-border-subtle">
                  <span>Pending and on-hold not counted</span>
                  {targetSla ? (
                    <span className="font-medium text-on-teal-tint">
                      Target {targetSla}% ({(kpis.success_rate.value || 0) >= targetSla ? 'Above' : 'Below'})
                    </span>
                  ) : (
                    <span>Failure {formatPercent(kpis.failure_rate.value, 2)}</span>
                  )}
                </div>
              </article>

              <div className="lg:col-span-4 grid grid-cols-2 gap-gutter-md">
                <KpiCard
                  label="Total Transactions"
                  value={formatNumber(kpis.total_transactions.value)}
                  deltaPct={kpis.total_transactions.delta_pct}
                  onClick={can('transactions:read') ? () => navigate('/transactions') : undefined}
                />
                <KpiCard
                  label="Payments that went through"
                  termKey="successRate"
                  value={formatNumber(kpis.successful_payments.value)}
                  deltaPct={kpis.successful_payments.delta_pct}
                  tone="success"
                  onClick={can('transactions:read') ? () => navigate('/transactions?status=SUCCESS') : undefined}
                />
                <KpiCard
                  label="Failed Payments"
                  termKey="failureRate"
                  value={formatNumber(kpis.failed_payments.value)}
                  deltaPct={kpis.failed_payments.delta_pct}
                  invertDelta
                  tone="danger"
                  onClick={can('transactions:read') ? () => navigate('/transactions?status=FAILED') : undefined}
                />
                <KpiCard
                  label="Payments to double-check"
                  termKey="potentialFraudAlerts"
                  value={formatNumber(kpis.potential_fraud_alerts.value)}
                  deltaPct={kpis.potential_fraud_alerts.delta_pct}
                  invertDelta
                  tone="warning"
                  onClick={can('fraud:read') ? () => navigate('/fraud-detection') : undefined}
                />
              </div>
            </section>
          )}

          {/* Core Row: 1 Trend Chart + Top 5 Failure Reasons Ranked List + Needs Attention */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
            <ChartCard
              className="lg:col-span-7"
              title="Did payments go through?"
              subtitle={
                isDetailed
                  ? 'Daily payments that succeeded vs. failed (IST)'
                  : 'Daily payments that went through vs. failed'
              }
              howToRead="The green line shows payments that went through each day; the red line shows failed payments."
              empty={!data.volume_over_time?.length}
              ariaSummary={`Volume series over ${data.volume_over_time?.length || 0} time buckets.`}
            >
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.volume_over_time}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} />
                    <XAxis dataKey="bucket" tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <YAxis tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <Tooltip formatter={(val) => formatNumber(val)} />
                    <Legend />
                    <Line
                      type="monotone"
                      dataKey="successful"
                      name="Went through"
                      stroke={CHART_COLORS.success}
                      strokeWidth={2.2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="failed"
                      name="Failed"
                      stroke={CHART_COLORS.failed}
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <div className="lg:col-span-5 flex flex-col gap-gutter-md">
              <section
                aria-label="Top 5 reasons payments fail"
                className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <h2 className="font-headline text-headline-md text-text-primary">Top 5 reasons payments fail</h2>
                    <p className="text-body-sm text-text-secondary">Out of failed payments in this period</p>
                  </div>
                  {can('analytics:read') && (
                    <Link to="/payment-analytics" className="font-label text-label-sm text-on-teal-tint hover:underline shrink-0">
                      See details
                    </Link>
                  )}
                </div>
                {topFiveReasons.length ? (
                  <div className="flex flex-col gap-3 text-body-sm">
                    {topFiveReasons.map((r) => (
                      <div key={r.reason}>
                        <div className="flex justify-between mb-1 gap-2">
                          <span className="text-text-primary font-medium">{friendlyReason(r.reason)}</span>
                          <span className="tabular-nums text-text-secondary shrink-0">
                            {formatNumber(r.count)} ({formatPercent(r.pct, 1)})
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-surface">
                          <div className="h-full bg-danger rounded-full" style={{ width: `${Math.min(100, r.pct)}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-body-sm text-text-secondary">No failed payments recorded in this period.</p>
                )}
              </section>

              {attentionItems.length > 0 && (
                <section
                  aria-label="Needs your attention"
                  data-testid="needs-attention"
                  className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-2.5"
                >
                  <h2 className="font-headline text-headline-md text-text-primary">Needs your attention</h2>
                  <div className="flex flex-col gap-2">
                    {attentionItems.map((item) => (
                      <Link
                        key={item.key}
                        to={item.to}
                        className="p-3 rounded bg-card-elevated border border-border-subtle hover:border-border-active flex items-center justify-between gap-3 text-body-sm"
                      >
                        <div className="min-w-0">
                          <span className="font-medium text-text-primary block truncate">{item.label}</span>
                          <span className="text-label-sm text-text-secondary block">{item.detail}</span>
                        </div>
                        <span className="font-label text-label-sm text-on-teal-tint shrink-0">{item.cta} →</span>
                      </Link>
                    ))}
                  </div>
                </section>
              )}
            </div>
          </section>

          <MoreDetails count={6} label="Show more details">
            <section className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-md">
              <ChartCard
                title="Payment Status Distribution"
                subtitle={`${formatNumber(totalTxns)} total payments`}
                empty={!totalTxns}
              >
                <div className="h-48 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={data.status_distribution}
                        dataKey="count"
                        nameKey="status"
                        innerRadius={48}
                        outerRadius={72}
                        paddingAngle={2}
                      >
                        {data.status_distribution.map((entry) => (
                          <Cell key={entry.status} fill={STATUS_DONUT_COLOR[entry.status] || CHART_COLORS.pending} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(val) => formatNumber(val)} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div className="grid grid-cols-2 gap-2 pt-3 border-t border-border-subtle text-body-sm">
                  {data.status_distribution.map((s) => (
                    <div key={s.status} className="flex items-center justify-between gap-2">
                      <span className="text-text-secondary flex items-center gap-1.5 truncate">
                        <span
                          className="w-2.5 h-2.5 rounded-full shrink-0"
                          style={{ backgroundColor: STATUS_DONUT_COLOR[s.status] || CHART_COLORS.pending }}
                        />
                        {friendlyStatus(s.status)}
                      </span>
                      <span className="tabular-nums font-medium">{formatNumber(s.count)}</span>
                    </div>
                  ))}
                </div>
              </ChartCard>

              <ChartCard
                title="Risk Level Breakdown"
                termKey="riskScore"
                subtitle={`${formatNumber(data.fraud_risk_distribution.scored_count)} scored · ${formatNumber(
                  data.fraud_risk_distribution.unscored_count,
                )} unscored`}
              >
                <div className="flex flex-col gap-4">
                  <div className="h-3.5 rounded-full overflow-hidden flex bg-surface">
                    {data.fraud_risk_distribution.bands.map((b) => (
                      <div
                        key={b.level}
                        className={
                          b.level === 'LOW'
                            ? 'bg-primary'
                            : b.level === 'MEDIUM'
                              ? 'bg-warning'
                              : 'bg-danger'
                        }
                        style={{ width: `${b.pct}%` }}
                      />
                    ))}
                  </div>
                  <div className="grid grid-cols-4 gap-2 text-body-sm">
                    {data.fraud_risk_distribution.bands.map((b) => (
                      <div key={b.level}>
                        <span className="font-semibold block tabular-nums text-text-primary">{formatPercent(b.pct, 1)}</span>
                        <span className="text-text-secondary text-label-sm">{b.level}</span>
                      </div>
                    ))}
                  </div>
                  <div className="pt-3 border-t border-border-subtle">
                    <h3 className="font-headline text-headline-sm text-text-primary mb-2">Failed Payment Hotspots</h3>
                    {data.failed_hotspots?.length ? (
                      <div className="flex flex-col gap-2 text-body-sm">
                        {data.failed_hotspots.map((h) => (
                          <div key={h.label} className="flex justify-between gap-2">
                            <span className="text-text-secondary truncate">{h.label}</span>
                            <span className="text-on-danger-tint tabular-nums font-medium shrink-0">
                              {formatPercent(h.failure_rate, 1)} fail
                            </span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-body-sm text-text-secondary">No hotspots above minimum volume.</p>
                    )}
                  </div>
                </div>
              </ChartCard>

              <ChartCard title="Payment Method Performance" empty={!data.payment_method_performance?.length}>
                <div className="flex flex-col gap-2.5 text-body-sm">
                  {data.payment_method_performance.map((m) => (
                    <div
                      key={m.payment_method}
                      className="flex items-center justify-between py-2 border-b border-border-subtle last:border-b-0"
                    >
                      <span className="text-text-primary font-medium">
                        {PAYMENT_METHOD_LABELS[m.payment_method] || m.payment_method}
                      </span>
                      <span className="text-text-secondary tabular-nums">{formatNumber(m.count)} payments</span>
                      <span className="text-on-teal-tint tabular-nums font-semibold">
                        {formatPercent(m.success_rate, 1)}
                      </span>
                    </div>
                  ))}
                </div>
              </ChartCard>
            </section>

            <section className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-md">
              {data.recent_transactions && (
                <div className="xl:col-span-7 bg-card border border-border-subtle rounded-md shadow-[0_1px_2px_rgba(36,59,58,0.04)] overflow-hidden flex flex-col">
                  <div className="px-gutter-lg py-4 border-b border-border-subtle flex items-center justify-between">
                    <h2 className="font-headline text-headline-md text-text-primary">Recent Payments</h2>
                    <Link to="/transactions" className="font-label text-label-md text-on-teal-tint hover:underline">
                      View All
                    </Link>
                  </div>
                  <div tabIndex={0} className="overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep">
                    <table className="w-full text-left border-collapse">
                      <thead className="bg-card-elevated border-b border-border-subtle">
                        <tr>
                          <th className="px-4 py-3 font-label text-label-sm text-text-secondary uppercase">Payment ID</th>
                          <th className="px-4 py-3 font-label text-label-sm text-text-secondary uppercase">Merchant</th>
                          <th className="px-4 py-3 font-label text-label-sm text-text-secondary uppercase">Method</th>
                          <th className="px-4 py-3 font-label text-label-sm text-text-secondary uppercase">Amount</th>
                          <th className="px-4 py-3 font-label text-label-sm text-text-secondary uppercase">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border-subtle text-body-sm">
                        {data.recent_transactions.map((t) => (
                          <tr
                            key={t.transaction_id}
                            onClick={() => navigate(`/transactions?txn=${encodeURIComponent(t.transaction_id)}`)}
                            className="hover:bg-card-elevated cursor-pointer"
                          >
                            <td className="px-4 py-3 font-mono text-mono-sm">{t.transaction_id}</td>
                            <td className="px-4 py-3 font-medium">{t.merchant_name}</td>
                            <td className="px-4 py-3 text-text-secondary">
                              {PAYMENT_METHOD_LABELS[t.payment_method] || t.payment_method}
                            </td>
                            <td className="px-4 py-3 font-medium">
                              <Money value={t.transaction_amount} />
                            </td>
                            <td className="px-4 py-3">
                              <StatusBadge status={t.transaction_status} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              <div className={`${data.recent_transactions ? 'xl:col-span-5' : 'xl:col-span-12'} flex flex-col gap-gutter-md`}>
                {data.latest_alerts && (
                  <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
                    <div className="flex items-center justify-between">
                      <h2 className="font-headline text-headline-md text-text-primary">Latest Alerts</h2>
                      <Link to="/fraud-detection" className="font-label text-label-md text-on-teal-tint hover:underline">
                        View All Alerts
                      </Link>
                    </div>
                    {data.latest_alerts.length ? (
                      <div className="flex flex-col gap-2.5 text-body-sm">
                        {data.latest_alerts.map((a) => (
                          <Link
                            key={a.alert_id}
                            to={a.case_id ? `/investigations?case=${encodeURIComponent(a.case_id)}` : `/fraud-detection`}
                            className="p-3.5 rounded bg-card-elevated border border-border-subtle flex items-center justify-between gap-2 hover:border-border-active"
                          >
                            <div>
                              <span className="font-mono text-mono-sm text-text-primary font-medium">
                                {a.transaction_id} · {a.alert_id}
                              </span>
                              <span className="text-text-secondary block mt-0.5">
                                {a.model_name} v{a.model_version}
                                {a.risk_score !== null && a.risk_score !== undefined ? ` · Score ${a.risk_score}` : ''}
                              </span>
                            </div>
                            <StatusBadge status={a.severity} />
                          </Link>
                        ))}
                      </div>
                    ) : (
                      <p className="text-body-sm text-text-secondary">No alerts in this window.</p>
                    )}
                  </div>
                )}

                <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
                  <h2 className="font-headline text-headline-md text-text-primary">Top Merchants</h2>
                  {data.top_merchants?.length ? (
                    <div className="flex flex-col gap-2.5 text-body-sm">
                      {data.top_merchants.map((m) => (
                        <Link
                          key={m.merchant_id}
                          to={`/merchants?merchant=${encodeURIComponent(m.merchant_id)}`}
                          className="flex items-center justify-between hover:underline"
                        >
                          <span className="text-text-primary font-medium">{m.merchant_name}</span>
                          <span className="text-text-secondary tabular-nums">{formatINRCompact(m.value)}</span>
                          <span className="text-on-teal-tint tabular-nums font-semibold">
                            {formatPercent(m.success_rate, 1)}
                          </span>
                        </Link>
                      ))}
                    </div>
                  ) : (
                    <p className="text-body-sm text-text-secondary">Insufficient merchant volume in window.</p>
                  )}
                </div>
              </div>
            </section>
          </MoreDetails>

          {kpis.potential_fraud_alerts?.value > 0 && can('fraud:read') ? (
            <NextStep
              text="Check the payments flagged as unusual in this period."
              actionLabel="Review suspicious payments"
              to="/fraud-detection"
            />
          ) : can('transactions:read') ? (
            <NextStep
              text="Look up any individual payment by ID, customer, or merchant."
              actionLabel="Find a payment"
              to="/transactions"
            />
          ) : null}
        </>
      )}
    </div>
  )
}
