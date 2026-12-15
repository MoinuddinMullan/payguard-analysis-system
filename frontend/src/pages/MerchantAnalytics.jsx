import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import ChartCard from '../components/ChartCard'
import DataTable from '../components/DataTable'
import DetailDrawer from '../components/DetailDrawer'
import ErrorState from '../components/ErrorState'
import FilterBar from '../components/FilterBar'
import KpiCard from '../components/KpiCard'
import LoadingState from '../components/LoadingState'
import Money from '../components/Money'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import PageHeader from '../components/PageHeader'
import Pagination from '../components/Pagination'
import PlainSummary from '../components/PlainSummary'
import ScopeNote from '../components/ScopeNote'
import StatusBadge from '../components/StatusBadge'
import Term from '../components/Term'
import { useFilters } from '../context/FilterContext'
import { useViewMode } from '../context/ViewModeContext'
import { useApi } from '../hooks/useApi'
import { useDebounce } from '../hooks/useDebounce'
import { usePermissions } from '../hooks/usePermissions'
import { getMerchantDetail, getMerchants } from '../services/analyticsService'
import { CHART_COLORS } from '../utils/chartColors'
import { MERCHANT_CATEGORIES } from '../utils/constants'
import { formatINRCompact, formatNumber, formatPercent } from '../utils/format'
import { friendlyReason } from '../utils/labels'
import { summarizeMerchants } from '../utils/summaries'

const SIMPLE_MERCHANT_COLS = ['merchant_name', 'merchant_category', 'volume', 'success_rate']

export default function MerchantAnalytics() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filtersCtx = useFilters()
  const { can } = usePermissions()
  const { isSimple, isDetailed } = useViewMode()

  const [searchInput, setSearchInput] = useState(searchParams.get('search') || '')
  const debouncedSearch = useDebounce(searchInput, 300)

  const category = searchParams.get('category') || ''
  const elevatedOnly = searchParams.get('elevated_only') === 'true'
  const sort = searchParams.get('sort') || 'volume:desc'
  const page = Number(searchParams.get('page') || 1)
  const pageSize = Number(searchParams.get('page_size') || (isSimple ? 10 : 25))
  const selectedMerchantId = searchParams.get('merchant') || ''

  const [detail, setDetail] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)

  useEffect(() => {
    const next = new URLSearchParams(searchParams)
    if (debouncedSearch.trim()) next.set('search', debouncedSearch.trim())
    else next.delete('search')
    if (next.toString() !== searchParams.toString()) {
      next.set('page', '1')
      setSearchParams(next, { replace: true })
    }
  }, [debouncedSearch])

  const params = useMemo(() => {
    const p = { ...(filtersCtx?.rangeQuery || { range: '30d' }), sort, page, page_size: pageSize }
    if (debouncedSearch.trim()) p.search = debouncedSearch.trim()
    if (category) p.category = category
    if (elevatedOnly) p.elevated_only = true
    return p
  }, [filtersCtx?.rangeQuery, sort, page, pageSize, debouncedSearch, category, elevatedOnly])

  const { data, loading, error, reload } = useApi(
    (signal) => getMerchants(params, signal),
    [JSON.stringify(params)],
  )

  useEffect(() => {
    if (!selectedMerchantId) {
      setDetail(null)
      return undefined
    }
    const ctrl = new AbortController()
    setDetailLoading(true)
    getMerchantDetail(selectedMerchantId, filtersCtx?.rangeQuery || { range: '30d' }, ctrl.signal)
      .then((res) => setDetail(res))
      .catch(() => {})
      .finally(() => setDetailLoading(false))
    return () => ctrl.abort()
  }, [selectedMerchantId, filtersCtx?.rangeQuery])

  function updateParam(k, v, resetPage = true) {
    const next = new URLSearchParams(searchParams)
    if (v === '' || v === false || v === null || v === undefined) next.delete(k)
    else next.set(k, String(v))
    if (resetPage && k !== 'page' && k !== 'merchant') next.set('page', '1')
    setSearchParams(next, { replace: true })
  }

  const [sortField, sortDir] = sort.split(':')
  function handleSort(field) {
    const nextDir = sortField === field && sortDir === 'desc' ? 'asc' : 'desc'
    updateParam('sort', `${field}:${nextDir}`)
  }

  const columns = [
    {
      key: 'merchant_id',
      label: 'Merchant ID',
      render: (r) => <span className="font-mono text-mono-sm text-text-secondary">{r.merchant_id}</span>,
    },
    {
      key: 'merchant_name',
      label: 'Merchant',
      render: (r) => (
        <div className="flex items-center gap-2">
          <span className="font-medium text-text-primary">{r.merchant_name}</span>
          {r.elevated_failure && <StatusBadge status="HIGH" labelOverride="Failing more than usual" />}
        </div>
      ),
    },
    { key: 'merchant_category', label: 'Category' },
    {
      key: 'volume',
      label: 'Payments',
      align: 'right',
      sortable: true,
      sortKey: 'volume',
      render: (r) => <span className="tabular-nums">{formatNumber(r.volume)}</span>,
    },
    {
      key: 'success_rate',
      label: 'Went through %',
      align: 'right',
      sortable: true,
      sortKey: 'success_rate',
      render: (r) => <span className="tabular-nums text-on-teal-tint font-semibold">{formatPercent(r.success_rate, 1)}</span>,
    },
    {
      key: 'failure_rate',
      label: 'Failure Rate',
      align: 'right',
      sortable: true,
      sortKey: 'failure_rate',
      render: (r) => <span className="tabular-nums text-on-danger-tint">{formatPercent(r.failure_rate, 1)}</span>,
    },
    {
      key: 'fraud_alert_rate',
      label: 'Share double-checked',
      align: 'right',
      sortable: true,
      sortKey: 'fraud_alert_rate',
      render: (r) => (
        <span
          title={`Alerted (${r.alerted_count}) / Scored (${r.scored_count}) — flagged for review, not confirmed fraud`}
          className="tabular-nums text-on-warning-tint font-medium"
        >
          {r.fraud_alert_rate !== null ? formatPercent(r.fraud_alert_rate, 2) : '—'}
        </span>
      ),
    },
    {
      key: 'avg_ticket',
      label: 'Avg Ticket',
      align: 'right',
      sortable: true,
      sortKey: 'avg_ticket',
      render: (r) => <Money value={r.avg_ticket} />,
    },
  ]

  const visibleCols = isSimple ? SIMPLE_MERCHANT_COLS : columns.map((c) => c.key)
  const kpis = data?.kpis
  const elevatedMerchants = useMemo(
    () => (data?.directory?.items || []).filter((m) => m.elevated_failure).slice(0, 5),
    [data],
  )
  const comparisonChartData = useMemo(
    () => (isSimple ? (data?.comparison_series || []).slice(0, 6) : data?.comparison_series || []),
    [data, isSimple],
  )

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Merchants"
        helpKey="merchants"
        subtitle="Compare merchant payment volume, went-through rates, and share double-checked."
      />

      <FilterBar
        onReset={() => {
          setSearchInput('')
          setSearchParams({}, { replace: true })
        }}
        footerLeft={
          <label className="inline-flex items-center gap-2 text-body-sm cursor-pointer">
            <input
              type="checkbox"
              checked={elevatedOnly}
              onChange={(e) => updateParam('elevated_only', e.target.checked)}
              className="rounded-sm border-border-subtle text-primary-deep"
            />
            <span>
              Show only merchants <Term termKey="elevatedFailureRate" label="failing more than usual" />
            </span>
          </label>
        }
      >
        <input
          type="search"
          aria-label="Search merchant"
          placeholder="Search merchant name…"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm"
        />
        <select
          aria-label="Category"
          value={category}
          onChange={(e) => updateParam('category', e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm"
        >
          <option value="">All categories</option>
          {MERCHANT_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </FilterBar>

      {data?.scope && <ScopeNote scope={data.scope} />}

      {loading && !data ? (
        <LoadingState lines={6} />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? null : (
        <>
          <PlainSummary
            text={summarizeMerchants(data)}
            note="Payments double-checked are flagged for review — not confirmed fraud."
          />

          <section
            className={`grid grid-cols-1 ${isSimple ? 'sm:grid-cols-2' : 'sm:grid-cols-2 lg:grid-cols-5'} gap-gutter-md`}
            aria-label="Merchant summary numbers"
          >
            <KpiCard label="Active" value={formatNumber(kpis.active_merchants)} tone="success" />
            <KpiCard
              label="Went-through rate"
              termKey="successRate"
              value={`${Math.round(kpis.pooled_success_rate || 0)} of 100`}
              subtitle={`Exact ${formatPercent(kpis.pooled_success_rate, 1)} across active merchants`}
              tone="success"
            />
            {isDetailed && (
              <>
                <KpiCard label="Merchants" value={formatNumber(kpis.total_merchants)} />
                <KpiCard label="Merchant Value" value={formatINRCompact(kpis.merchant_value)} />
                <KpiCard
                  label="Failing more than usual"
                  termKey="elevatedFailureRate"
                  value={formatNumber(kpis.elevated_failure_merchants)}
                  subtitle={kpis.elevated_rule_caption}
                  tone="warning"
                  onClick={() => updateParam('elevated_only', !elevatedOnly)}
                />
              </>
            )}
          </section>

          <section className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
            <ChartCard
              className="lg:col-span-7"
              title="How top merchants compare"
              subtitle="Share of payments that went through vs. failed (top merchants in window)"
              howToRead="Tall green bars mean high reliability; red bars show failed payments."
              empty={!comparisonChartData.length}
            >
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={comparisonChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} />
                    <XAxis dataKey="merchant_name" tick={{ fontSize: 10, fill: CHART_COLORS.axisText }} />
                    <YAxis unit="%" tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="success_rate" name="Went through %" fill={CHART_COLORS.success} />
                    <Bar dataKey="failure_rate" name="Failed %" fill={CHART_COLORS.failed} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <section
              aria-label="Failing more than usual"
              className="lg:col-span-5 bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3"
            >
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h2 className="font-headline text-headline-md text-text-primary">
                    <Term termKey="elevatedFailureRate" label="Failing more than usual" />
                  </h2>
                  <p className="text-body-sm text-text-secondary">
                    {formatNumber(kpis.elevated_failure_merchants)} merchants above their category average
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => updateParam('elevated_only', !elevatedOnly)}
                  className="text-label-sm font-label text-on-teal-tint hover:underline"
                >
                  {elevatedOnly ? 'Show all' : 'Filter table'}
                </button>
              </div>
              {elevatedMerchants.length ? (
                <div className="flex flex-col gap-2 text-body-sm">
                  {elevatedMerchants.map((m) => (
                    <button
                      key={m.merchant_id}
                      type="button"
                      onClick={() => updateParam('merchant', m.merchant_id, false)}
                      className="text-left p-2.5 rounded bg-card-elevated border border-border-subtle hover:border-border-active flex items-center justify-between gap-2"
                    >
                      <span className="font-medium text-text-primary truncate">{m.merchant_name}</span>
                      <span className="tabular-nums text-on-danger-tint font-semibold shrink-0">
                        {formatPercent(m.failure_rate, 1)} failed
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <p className="text-body-sm text-text-secondary">
                  No elevated-failure merchants in this filter view.
                </p>
              )}
            </section>
          </section>

          <MoreDetails count={1} label="Show more details">
            <ChartCard title="Volume by Category" empty={!data.category_summary?.length}>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(data.category_summary || []).slice(0, 6)}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} />
                    <XAxis dataKey="category" tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <YAxis tick={{ fontSize: 11, fill: CHART_COLORS.axisText }} />
                    <Tooltip formatter={(v) => formatNumber(v)} />
                    <Bar dataKey="volume" name="Payments" fill={CHART_COLORS.successDeep} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </MoreDetails>

          <section className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-headline text-headline-md text-text-primary">Merchant Directory</h2>
              {isDetailed && (
                <span className="text-body-sm text-text-secondary">
                  <Term termKey="fraudAlertRate" label="Share double-checked" /> = flagged / scored payments (not confirmed fraud)
                </span>
              )}
            </div>
            <DataTable
              columns={columns}
              visibleColumns={visibleCols}
              rows={data.directory?.items || []}
              sortField={sortField}
              sortDir={sortDir}
              onSort={handleSort}
              selectedRowKey={selectedMerchantId}
              onRowClick={(r) => updateParam('merchant', r.merchant_id, false)}
              loading={loading}
              showJumpToDataRange
            />
            {data.directory && (
              <Pagination
                page={data.directory.page}
                pageSize={data.directory.page_size}
                total={data.directory.total}
                totalPages={data.directory.total_pages}
                onPageChange={(p) => updateParam('page', p, false)}
                onPageSizeChange={(sz) => updateParam('page_size', sz)}
              />
            )}
          </section>

          {can('analytics:read') && (
            <NextStep
              text="Check failure reasons and partner performance across the whole network."
              actionLabel="Open Why Payments Fail"
              to="/payment-analytics"
            />
          )}
        </>
      )}

      <DetailDrawer
        open={Boolean(selectedMerchantId)}
        title={detail?.merchant?.merchant_name || selectedMerchantId}
        subtitle={`${selectedMerchantId} · ${detail?.merchant?.merchant_category || ''}`}
        onClose={() => updateParam('merchant', '', false)}
      >
        {detailLoading ? (
          <LoadingState lines={4} />
        ) : detail ? (
          <div className="flex flex-col gap-5">
            <div className="p-3 rounded bg-card-elevated border border-border-subtle flex items-center justify-between text-body-sm">
              <span>Share double-checked (alerts / scored)</span>
              <strong className="tabular-nums text-on-warning-tint">
                {detail.fraud_alert_rate !== null
                  ? `${formatPercent(detail.fraud_alert_rate, 2)} (${detail.alerted_count}/${detail.scored_count})`
                  : '—'}
              </strong>
            </div>

            <div>
              <h3 className="font-headline text-headline-sm mb-2">Daily Payment Trend</h3>
              {detail.trend?.length ? (
                <div className="h-44 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={detail.trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} />
                      <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="successful" name="Went through" stroke={CHART_COLORS.success} dot={false} />
                      <Line type="monotone" dataKey="failed" name="Failed" stroke={CHART_COLORS.failed} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-body-sm text-text-secondary">No payments in window.</p>
              )}
            </div>

            <div>
              <h3 className="font-headline text-headline-sm mb-2">Failure Reasons</h3>
              {detail.failure_reasons?.length ? (
                <ul className="flex flex-col gap-1.5 text-body-sm">
                  {detail.failure_reasons.map((r) => (
                    <li key={r.reason} className="flex justify-between">
                      <span className="text-text-secondary">{friendlyReason(r.reason)}</span>
                      <strong className="tabular-nums">{r.count}</strong>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-body-sm text-text-secondary">No failed payments.</p>
              )}
            </div>

            <div>
              <h3 className="font-headline text-headline-sm mb-2">Top Payment Methods</h3>
              <ul className="flex flex-col gap-1.5 text-body-sm">
                {(detail.top_methods || []).map((m) => (
                  <li key={m.payment_method} className="flex justify-between">
                    <span className="text-text-secondary">{m.payment_method}</span>
                    <strong className="tabular-nums">{m.count} payments ({m.failed} failed)</strong>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ) : null}
      </DetailDrawer>
    </div>
  )
}
