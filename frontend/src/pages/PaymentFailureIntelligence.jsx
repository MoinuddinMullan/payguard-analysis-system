import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import ChartCard from '../components/ChartCard'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import ExportButton from '../components/ExportButton'
import FilterBar from '../components/FilterBar'
import KpiCard from '../components/KpiCard'
import LoadingState from '../components/LoadingState'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import PageHeader from '../components/PageHeader'
import PlainSummary from '../components/PlainSummary'
import ScopeNote from '../components/ScopeNote'
import StatusBadge from '../components/StatusBadge'
import { useFilters } from '../context/FilterContext'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { useApi } from '../hooks/useApi'
import { usePermissions } from '../hooks/usePermissions'
import { getFailures } from '../services/analyticsService'
import { downloadReport, generateReport } from '../services/reportService'
import { CHART_COLORS } from '../utils/chartColors'
import { FAILURE_REASONS, MERCHANT_CATEGORIES, PAYMENT_METHOD_LABELS, PAYMENT_METHODS } from '../utils/constants'
import { formatINRCompact, formatNumber, formatPercent } from '../utils/format'
import { friendlyReason, plainTextCleanup } from '../utils/labels'
import { summarizeFailures } from '../utils/summaries'

export default function PaymentFailureIntelligence() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filtersCtx = useFilters()
  const toast = useToast()
  const { can } = usePermissions()
  const { isDetailed } = useViewMode()

  const paymentMethod = searchParams.get('payment_method') || ''
  const category = searchParams.get('merchant_category') || ''
  const failureReason = searchParams.get('failure_reason') || ''
  const stateFilter = searchParams.get('state') || ''
  const [heatmapBy, setHeatmapBy] = useState('hour')

  const params = useMemo(() => {
    const p = { ...(filtersCtx?.rangeQuery || { range: '30d' }), heatmap_by: heatmapBy }
    if (paymentMethod) p.payment_method = paymentMethod
    if (category) p.merchant_category = category
    if (failureReason) p.failure_reason = failureReason
    if (stateFilter) p.state = stateFilter
    return p
  }, [filtersCtx?.rangeQuery, heatmapBy, paymentMethod, category, failureReason, stateFilter])

  const { data, loading, error, reload } = useApi(
    (signal) => getFailures(params, signal),
    [JSON.stringify(params)],
  )

  function setFilterParam(k, v) {
    const next = new URLSearchParams(searchParams)
    if (v) next.set(k, v)
    else next.delete(k)
    setSearchParams(next, { replace: true })
  }

  async function handleExportFailureReport() {
    try {
      const rep = await generateReport({
        report_type: 'PAYMENT_FAILURE_ANALYSIS',
        title: 'Payment Failure Analysis Report',
        date_range: {
          range: filtersCtx?.range || '30d',
          from: filtersCtx?.dateFrom || undefined,
          to: filtersCtx?.dateTo || undefined,
        },
        filters: {
          payment_method: paymentMethod || undefined,
          merchant_category: category || undefined,
          state: stateFilter || undefined,
        },
      })
      await downloadReport(rep.report_id, 'csv')
      toast?.push(`Failure report downloaded (${rep.report_id}).`, { tone: 'success' })
    } catch (err) {
      toast?.push(err?.message || 'Unable to export failure report.', { tone: 'danger' })
    }
  }

  const drillDownSearch = useMemo(() => {
    const p = new URLSearchParams({ status: 'FAILED', range: filtersCtx?.range || '30d' })
    if (paymentMethod) p.set('payment_method', paymentMethod)
    if (stateFilter) p.set('state', stateFilter)
    return `/transactions?${p.toString()}`
  }, [filtersCtx?.range, paymentMethod, stateFilter])

  const kpis = data?.kpis
  const peakBucket = useMemo(() => {
    const cells = (data?.heatmap?.hourly || []).filter((c) => !c.insufficient && c.rate !== null)
    if (!cells.length) return null
    return cells.reduce((a, b) => (b.rate > a.rate ? b : a), cells[0])
  }, [data])

  const topReasonBars = useMemo(() => {
    const raw = (data?.reason_breakdown || []).map((r) => ({
      reason: r.reason,
      label: friendlyReason(r.reason === 'Unspecified' ? null : r.reason),
      count: r.count || 0,
    }))
    raw.sort((a, b) => b.count - a.count)
    if (raw.length <= 6) return raw
    const topFive = raw.slice(0, 5)
    const restCount = raw.slice(5).reduce((sum, item) => sum + item.count, 0)
    if (restCount > 0) {
      topFive.push({ reason: 'OTHER', label: 'Other', count: restCount })
    }
    return topFive
  }, [data])

  const methodBars = useMemo(
    () =>
      [...(data?.by_method || [])]
        .map((m) => ({
          ...m,
          label: PAYMENT_METHOD_LABELS[m.payment_method] || m.payment_method,
        }))
        .sort((a, b) => (b.failure_rate || 0) - (a.failure_rate || 0))
        .slice(0, 6),
    [data],
  )

  const insightsList = useMemo(() => (data?.insights || []).slice(0, 3), [data])

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Why payments fail"
        helpKey="failures"
        subtitle="What is going wrong? Spot the biggest causes of failed payments."
        actions={
          <>
            {isDetailed && can('transactions:read') && (
              <Link
                to={drillDownSearch}
                className="px-3.5 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated"
              >
                See failed payments
              </Link>
            )}
            <ExportButton
              label="Download report"
              variant="primary"
              disabled={!data || !can('reports:generate')}
              title={!can('reports:generate') ? 'View-only accounts cannot generate new reports' : undefined}
              onExport={handleExportFailureReport}
            />
          </>
        }
      />

      <FilterBar
        onReset={() => {
          setSearchParams({ range: filtersCtx?.range || '30d' }, { replace: true })
        }}
      >
        <select
          aria-label="Payment method filter"
          value={paymentMethod}
          onChange={(e) => setFilterParam('payment_method', e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm"
        >
          <option value="">All payment methods</option>
          {PAYMENT_METHODS.map((pm) => (
            <option key={pm} value={pm}>
              {PAYMENT_METHOD_LABELS[pm]}
            </option>
          ))}
        </select>
        <select
          aria-label="Merchant category filter"
          value={category}
          onChange={(e) => setFilterParam('merchant_category', e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm"
        >
          <option value="">All merchant categories</option>
          {MERCHANT_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <select
          aria-label="Failure reason filter"
          value={failureReason}
          onChange={(e) => setFilterParam('failure_reason', e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm"
        >
          <option value="">All failure reasons</option>
          {FAILURE_REASONS.map((r) => (
            <option key={r} value={r}>
              {friendlyReason(r)}
            </option>
          ))}
          <option value="Unspecified">Reason not provided</option>
        </select>
        <select
          aria-label="Region filter"
          value={stateFilter}
          onChange={(e) => setFilterParam('state', e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm"
        >
          <option value="">All regions (India)</option>
          {(filtersCtx?.meta?.states || []).map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>
      </FilterBar>

      {data?.scope && <ScopeNote scope={data.scope} />}

      {loading && !data ? (
        <LoadingState lines={6} />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <EmptyState showJumpToDataRange />
      ) : (
        <>
          <PlainSummary
            text={summarizeFailures(data)}
            note="Failure rate counts only completed outcomes (pending and on-hold payments are excluded)."
          />

          <section className={`grid grid-cols-1 ${isDetailed ? 'sm:grid-cols-3' : 'sm:grid-cols-2'} gap-gutter-md`} aria-label="Failure summary numbers">
            <KpiCard
              label="Failed payments"
              value={formatNumber(kpis.total_failed.value)}
              deltaPct={kpis.total_failed.delta_pct}
              invertDelta
              tone="danger"
            />
            <KpiCard
              label="Payments that failed"
              termKey="failureRate"
              value={`${Math.round(kpis.failure_rate.value || 0)} of 100`}
              subtitle={
                isDetailed && kpis.failure_rate.delta_pp !== null
                  ? `${kpis.failure_rate.delta_pp > 0 ? '+' : ''}${kpis.failure_rate.delta_pp} points vs previous period`
                  : `Exact ${formatPercent(kpis.failure_rate.value, 1)} · in-progress and on-hold left out`
              }
              tone="warning"
            />
            {isDetailed && (
              <KpiCard
                label="Money lost to failures"
                value={formatINRCompact(kpis.estimated_failed_value.value)}
                subtitle={`Avg ${formatINRCompact(kpis.estimated_failed_value.avg_per_failed_txn)} per failed payment`}
              />
            )}
          </section>

          <ChartCard
            title="Top reasons payments fail"
            subtitle="Sorted by count of failed payments in this period"
            howToRead="Longer red bars show the biggest causes of failed payments; rare causes are grouped into Other."
            empty={!topReasonBars.length}
          >
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topReasonBars} layout="vertical" margin={{ left: 10, right: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} />
                  <XAxis type="number" tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                  <YAxis
                    type="category"
                    dataKey="label"
                    width={145}
                    tick={{ fontSize: 11, fill: CHART_COLORS.axisText }}
                  />
                  <Tooltip formatter={(val) => `${formatNumber(val)} failed payments`} />
                  <Bar dataKey="count" name="Failed payments" fill={CHART_COLORS.failed} radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          {/* What we noticed — capped at 3 insights */}
          <section
            aria-label="What we noticed"
            className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3"
          >
            <div>
              <h2 className="font-headline text-headline-md text-text-primary">What we noticed</h2>
              <p className="text-body-sm text-text-secondary">
                Automatic checks against recent averages (patterns noticed, not proven root causes)
              </p>
            </div>
            {insightsList.length ? (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-body-sm">
                {insightsList.map((ins) => (
                  <div key={ins.rule_id} className="p-3.5 rounded bg-card-elevated border border-border-subtle flex flex-col justify-between gap-2">
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="font-label text-label-md text-text-primary">
                          {isDetailed ? ins.title : plainTextCleanup(ins.title)}
                        </span>
                        <StatusBadge status={ins.severity} />
                      </div>
                      <p className="text-text-secondary">
                        {isDetailed ? ins.statement : plainTextCleanup(ins.statement)}
                      </p>
                    </div>
                    {ins.drill_down?.route && (
                      <Link
                        to={`${ins.drill_down.route}?${new URLSearchParams(ins.drill_down.query || {}).toString()}`}
                        className="text-on-teal-tint font-label text-label-sm hover:underline"
                      >
                        See matching payments →
                      </Link>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                compact
                title="No unusual failure patterns"
                message="All monitored failure rules stayed within expected ranges."
              />
            )}
          </section>

          <MoreDetails count={5} label="Show more">
            <ChartCard
              title="Are failures spiking over time?"
              subtitle="Daily share of failed payments (IST); red dots highlight unusual spikes"
              howToRead="Higher points show days with more failed payments."
              empty={!data.trend?.length}
            >
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <YAxis unit="%" tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <Tooltip formatter={(val) => `${val}%`} />
                    <Line
                      type="monotone"
                      dataKey="failure_rate"
                      name="Failed (%)"
                      stroke={CHART_COLORS.failed}
                      strokeWidth={2.3}
                      dot={(props) => {
                        const { cx, cy, payload } = props
                        if (!payload?.is_spike) return null
                        return <circle key={payload.date} cx={cx} cy={cy} r={5} fill="#8C3B36" stroke="#fff" strokeWidth={1.5} />
                      }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
            {isDetailed && (
              <section className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
                <KpiCard
                  label="Most common failure reason"
                  value={kpis.top_failure_reason ? friendlyReason(kpis.top_failure_reason.reason) : '—'}
                  subtitle={
                    kpis.top_failure_reason
                      ? `${formatPercent(kpis.top_failure_reason.pct, 1)} of all failures`
                      : 'No failures in window'
                  }
                />
                <KpiCard
                  label="Average failed payments per day"
                  value={formatNumber(Math.round(kpis.avg_daily_failures || 0))}
                  subtitle={
                    kpis.peak_day
                      ? `Highest day: ${formatNumber(kpis.peak_day.failed)} (${kpis.peak_day.date})`
                      : 'No daily trend'
                  }
                />
              </section>
            )}

            <section className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
              <ChartCard
                className="lg:col-span-6"
                title="When payments fail"
                termKey="failureHeatmap"
                subtitle={peakBucket ? `Highest window: ${peakBucket.bucket} IST (${peakBucket.rate}% fail)` : `Minimum sample: ${data.heatmap?.min_cell_volume}`}
                actions={
                  <div className="inline-flex rounded border border-border-subtle overflow-hidden text-label-sm">
                    <button
                      type="button"
                      onClick={() => setHeatmapBy('hour')}
                      className={`px-2.5 py-1 ${heatmapBy === 'hour' ? 'bg-primary-deep text-on-primary-deep' : 'bg-card text-text-secondary'}`}
                    >
                      2h IST
                    </button>
                    <button
                      type="button"
                      onClick={() => setHeatmapBy('day_hour')}
                      className={`px-2.5 py-1 ${heatmapBy === 'day_hour' ? 'bg-primary-deep text-on-primary-deep' : 'bg-card text-text-secondary'}`}
                    >
                      Day × 2h
                    </button>
                  </div>
                }
              >
                {heatmapBy === 'hour' ? (
                  <div className="grid grid-cols-4 sm:grid-cols-6 lg:grid-cols-12 gap-1.5 text-center text-label-sm font-label">
                    {(data.heatmap?.hourly || []).map((c) => {
                      const cls = c.insufficient
                        ? 'bg-surface text-text-secondary border border-dashed border-border-subtle'
                        : (c.rate || 0) >= 8
                          ? 'bg-danger-tint text-on-danger-tint font-bold'
                          : (c.rate || 0) >= 5
                            ? 'bg-warning-tint text-on-warning-tint'
                            : 'bg-teal-tint text-on-teal-tint'
                      return (
                        <div
                          key={c.bucket}
                          title={
                            c.insufficient
                              ? `${c.bucket} IST: not enough data (${c.total} payments)`
                              : `${c.bucket} IST: ${c.failed}/${c.eligible} failed (${c.rate}%)`
                          }
                          className={`p-2 rounded-sm flex flex-col items-center justify-center ${cls}`}
                        >
                          <span>{c.bucket.slice(0, 2)}</span>
                          <span className="text-[11px] tabular-nums">
                            {c.insufficient ? 'N/A' : `${c.rate}%`}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                ) : (
                  <div tabIndex={0} className="overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep">
                    <table className="w-full text-center text-label-sm border-collapse">
                      <thead>
                        <tr>
                          <th className="p-1 text-left text-text-secondary">Day</th>
                          {['00', '02', '04', '06', '08', '10', '12', '14', '16', '18', '20', '22'].map((h) => (
                            <th key={h} className="p-1 text-text-secondary">{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day) => (
                          <tr key={day}>
                            <td className="p-1 text-left font-medium text-text-primary">{day}</td>
                            {(data.heatmap?.cells || [])
                              .filter((c) => c.day === day)
                              .map((c) => (
                                <td
                                  key={`${day}-${c.bucket}`}
                                  title={`${day} ${c.bucket}: ${c.failed}/${c.eligible} (${c.insufficient ? 'not enough data' : `${c.rate}%`})`}
                                  className={`p-1 border border-card text-[11px] tabular-nums ${
                                    c.insufficient
                                      ? 'bg-surface text-text-secondary'
                                      : (c.rate || 0) >= 8
                                        ? 'bg-danger-tint text-on-danger-tint font-bold'
                                        : (c.rate || 0) >= 5
                                          ? 'bg-warning-tint text-on-warning-tint'
                                          : 'bg-teal-tint text-on-teal-tint'
                                  }`}
                                >
                                  {c.insufficient ? '—' : `${c.rate}`}
                                </td>
                              ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </ChartCard>

              <ChartCard
                className="lg:col-span-6"
                title="Which payment partner fails most"
                termKey="providerPerformance"
                subtitle="Fictional demo payment partners"
                empty={!data.provider_performance?.length}
              >
                <div className="flex flex-col gap-2.5 text-body-sm">
                  {data.provider_performance.map((p) => (
                    <div key={p.provider_name} className="flex items-center justify-between py-2 border-b border-border-subtle last:border-b-0">
                      <div>
                        <span className="text-text-primary font-medium block">{p.provider_name}</span>
                        <span className="text-label-sm text-text-secondary tabular-nums">{formatNumber(p.total)} payments</span>
                      </div>
                      <div className="text-right">
                        <span className={`tabular-nums font-semibold block ${(p.failure_rate || 0) >= 7 ? 'text-on-danger-tint' : 'text-on-teal-tint'}`}>
                          {formatPercent(p.failure_rate, 2)} failed
                        </span>
                        {p.avg_latency_ms !== null && p.avg_latency_ms !== undefined && (
                          <span className="text-label-sm text-text-secondary tabular-nums">
                            Avg response {p.avg_latency_ms} ms
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </ChartCard>
            </section>

            <ChartCard
              title="Which payment method fails most often?"
              subtitle="Share of failed payments by payment type"
              empty={!methodBars.length}
            >
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={methodBars}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <YAxis unit="%" tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <Tooltip formatter={(val) => `${val}%`} />
                    <Bar dataKey="failure_rate" name="Failed (%)" fill={CHART_COLORS.mlPurple} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </MoreDetails>

          {can('transactions:read') && (
            <NextStep
              text="Open the failed payments list to inspect individual errors and partner details."
              actionLabel="See failed payments"
              to={drillDownSearch}
            />
          )}
        </>
      )}
    </div>
  )
}
