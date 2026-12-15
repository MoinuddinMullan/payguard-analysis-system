import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import CopyRef from '../components/CopyRef'
import DataTable from '../components/DataTable'
import ErrorState from '../components/ErrorState'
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
import { useFilters } from '../context/FilterContext'
import { useViewMode } from '../context/ViewModeContext'
import { useApi } from '../hooks/useApi'
import { useDebounce } from '../hooks/useDebounce'
import { usePermissions } from '../hooks/usePermissions'
import { getCustomerProfile, getCustomers } from '../services/analyticsService'
import { formatFriendlyRef, formatINRCompact, formatNumber, formatPercent } from '../utils/format'
import { friendlyRisk } from '../utils/labels'
import { summarizeCustomers } from '../utils/summaries'

const SIMPLE_CUSTOMER_COLS = ['customer_id', 'total_txns', 'total_value', 'max_risk_score']

export default function CustomerIntelligence() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filtersCtx = useFilters()
  const { can } = usePermissions()
  const { isSimple, isDetailed } = useViewMode()

  const [searchInput, setSearchInput] = useState(searchParams.get('search') || '')
  const debouncedSearch = useDebounce(searchInput, 300)
  const sort = searchParams.get('sort') || 'total_txns:desc'
  const page = Number(searchParams.get('page') || 1)
  const pageSize = Number(searchParams.get('page_size') || (isSimple ? 10 : 25))
  const selectedId = searchParams.get('customer') || ''

  const [profile, setProfile] = useState(null)
  const [profileLoading, setProfileLoading] = useState(false)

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
    return p
  }, [filtersCtx?.rangeQuery, sort, page, pageSize, debouncedSearch])

  const { data, loading, error, reload } = useApi(
    (signal) => getCustomers(params, signal),
    [JSON.stringify(params)],
  )

  useEffect(() => {
    const targetId = selectedId || data?.customers?.items?.[0]?.customer_id
    if (!targetId) {
      setProfile(null)
      return undefined
    }
    const ctrl = new AbortController()
    setProfileLoading(true)
    getCustomerProfile(targetId, filtersCtx?.rangeQuery || { range: '30d' }, ctrl.signal)
      .then((res) => setProfile(res))
      .catch(() => {})
      .finally(() => setProfileLoading(false))
    return () => ctrl.abort()
  }, [selectedId, data?.customers?.items, filtersCtx?.rangeQuery])

  function updateParam(k, v, resetPage = true) {
    const next = new URLSearchParams(searchParams)
    if (v === '' || v === null || v === undefined) next.delete(k)
    else next.set(k, String(v))
    if (resetPage && k !== 'page' && k !== 'customer') next.set('page', '1')
    setSearchParams(next, { replace: true })
  }

  const [sortField, sortDir] = sort.split(':')
  function handleSort(field) {
    const nextDir = sortField === field && sortDir === 'desc' ? 'asc' : 'desc'
    updateParam('sort', `${field}:${nextDir}`)
  }

  const riskBands = filtersCtx?.meta?.risk_bands
  const columns = [
    {
      key: 'customer_id',
      label: isDetailed ? 'Customer ID' : 'Customer',
      render: (r) => <CopyRef id={r.customer_id} />,
    },
    {
      key: 'total_txns',
      label: 'Payments',
      align: 'right',
      sortable: true,
      sortKey: 'total_txns',
      render: (r) => <span className="tabular-nums">{formatNumber(r.total_txns)}</span>,
    },
    {
      key: 'total_value',
      label: 'Value',
      align: 'right',
      sortable: true,
      sortKey: 'total_value',
      render: (r) => <Money value={r.total_value} />,
    },
    {
      key: 'failed_count',
      label: 'Failed',
      align: 'right',
      sortable: true,
      sortKey: 'failed_count',
      render: (r) => (
        <span className={`tabular-nums ${r.failed_count >= 3 ? 'text-on-danger-tint font-semibold' : ''}`}>
          {r.failed_count}
        </span>
      ),
    },
    {
      key: 'device_count',
      label: 'Devices',
      align: 'right',
      sortable: true,
      sortKey: 'device_count',
      render: (r) => <span className="tabular-nums">{r.device_count}</span>,
    },
    {
      key: 'avg_amount',
      label: 'Avg Amount',
      align: 'right',
      sortable: true,
      sortKey: 'avg_amount',
      render: (r) => <Money value={r.avg_amount} />,
    },
    {
      key: 'max_risk_score',
      label: 'Risk',
      sortable: true,
      sortKey: 'risk_score',
      render: (r) => <RiskBadge score={r.max_risk_score} level={r.risk_level} riskBands={riskBands} />,
    },
  ]

  const visibleCols = isSimple ? SIMPLE_CUSTOMER_COLS : columns.map((c) => c.key)
  const kpis = data?.kpis

  const profilePanel = (
    <aside className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
      {profileLoading && !profile ? (
        <LoadingState lines={4} />
      ) : profile ? (
        <>
          <div className="flex items-center justify-between pb-3 border-b border-border-subtle">
            <div>
              <span className="font-mono text-mono-sm text-on-teal-tint font-medium">
                {isDetailed ? profile.customer_id : formatFriendlyRef(profile.customer_id)}
              </span>
              <h3 className="font-headline text-headline-md text-text-primary">Anonymized Profile</h3>
            </div>
            <RiskBadge score={profile.max_risk_score} level={profile.risk_level} riskBands={riskBands} />
          </div>
          <div className="text-body-sm flex flex-col gap-2.5">
            <div className="flex justify-between">
              <span className="text-text-secondary">Account Age</span>
              <span className="text-text-primary font-medium">{profile.account_age_days ?? '—'} days</span>
            </div>
            <div className="flex justify-between">
              <span className="text-text-secondary">Primary Region</span>
              <span className="text-text-primary font-medium">
                {profile.primary_region?.state || '—'}
                {profile.primary_region?.city ? ` (${profile.primary_region.city})` : ''}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-text-secondary">Linked Devices</span>
              <span className="font-mono text-mono-sm text-text-primary">
                {profile.linked_devices?.total} total ({profile.linked_devices?.new_in_window} new in window)
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-text-secondary">Open Cases</span>
              <span className="flex flex-wrap gap-1.5">
                {profile.open_cases?.length ? (
                  profile.open_cases.map((c) => (
                    <Link
                      key={c.case_id}
                      to={`/investigations?case=${encodeURIComponent(c.case_id)}`}
                      className="font-mono text-mono-sm text-on-teal-tint hover:underline"
                    >
                      {isDetailed ? c.case_id : formatFriendlyRef(c.case_id)}
                    </Link>
                  ))
                ) : (
                  'None'
                )}
              </span>
            </div>
          </div>
        </>
      ) : (
        <p className="text-body-sm text-text-secondary">Select a customer row to view their anonymized profile.</p>
      )}
    </aside>
  )

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Customers"
        helpKey="customers"
        subtitle="See anonymized customer payment activity, repeat failures, and risk groupings."
      />

      {data?.scope && <ScopeNote scope={data.scope} />}

      {loading && !data ? (
        <LoadingState lines={6} />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? null : (
        <>
          <PlainSummary
            text={summarizeCustomers(data)}
            note="Customer IDs are anonymized. No personal names or card details are stored; risk levels are warning signs, not proof."
          />

          <section
            className={`grid grid-cols-1 ${isSimple ? 'sm:grid-cols-2' : 'sm:grid-cols-2 lg:grid-cols-4'} gap-gutter-md`}
            aria-label="Customer summary numbers"
          >
            <KpiCard
              label="Active customers"
              value={formatNumber(kpis.active_customers.value)}
              deltaPct={kpis.active_customers.delta_pct}
            />
            <KpiCard
              label="With unusual activity"
              value={formatNumber(kpis.unusual_behaviour_customers)}
              subtitle={kpis.unusual_rules_caption}
              tone="warning"
            />
            {isDetailed && (
              <>
                <KpiCard
                  label="With repeated failures"
                  value={formatNumber(kpis.repeated_failure_customers)}
                  subtitle="3 or more failed payments in 7 days"
                  tone="danger"
                />
                <KpiCard
                  label="Avg Payments / Customer"
                  value={kpis.avg_txns_per_customer ?? '—'}
                  subtitle={`Avg ticket ${formatINRCompact(kpis.avg_ticket)}`}
                  tone="success"
                />
              </>
            )}
          </section>

          <section className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md items-start">
            {isDetailed && (
              <div className="lg:col-span-4 bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
                <h2 className="font-headline text-headline-md text-text-primary">Risk Segmentation</h2>
                <div className="flex flex-col gap-2.5 text-body-sm">
                  {data.risk_segmentation.map((seg) => (
                    <div key={seg.level}>
                      <div className="flex justify-between mb-1">
                        <span className="text-text-secondary">{friendlyRisk(seg.level)}</span>
                        <span className="tabular-nums font-medium">
                          {formatNumber(seg.count)} ({formatPercent(seg.pct, 1)})
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-surface">
                        <div
                          className={`h-full rounded-full ${
                            seg.level === 'LOW'
                              ? 'bg-primary'
                              : seg.level === 'MEDIUM'
                                ? 'bg-warning'
                                : seg.level === 'UNSCORED'
                                  ? 'bg-info'
                                  : 'bg-danger'
                          }`}
                          style={{ width: `${Math.min(100, seg.pct)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className={`${isDetailed ? 'lg:col-span-8' : 'lg:col-span-12'} flex flex-col gap-3`}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-headline text-headline-md text-text-primary">Customer Profiles (Anonymized)</h2>
                  <p className="text-body-sm text-text-secondary">Click any row or inspect below; no personal details are stored.</p>
                </div>
                <input
                  type="search"
                  aria-label="Search customer"
                  placeholder="Search customer…"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  className="px-3 py-1.5 rounded bg-card border border-border-subtle text-body-sm"
                />
              </div>

              <DataTable
                columns={columns}
                visibleColumns={visibleCols}
                rows={data.customers?.items || []}
                sortField={sortField}
                sortDir={sortDir}
                onSort={handleSort}
                selectedRowKey={profile?.customer_id}
                onRowClick={(r) => updateParam('customer', r.customer_id, false)}
                loading={loading}
                showJumpToDataRange
              />
              {data.customers && (
                <Pagination
                  page={data.customers.page}
                  pageSize={data.customers.page_size}
                  total={data.customers.total}
                  totalPages={data.customers.total_pages}
                  onPageChange={(p) => updateParam('page', p, false)}
                  onPageSizeChange={(sz) => updateParam('page_size', sz)}
                />
              )}
            </div>
          </section>

          <MoreDetails count={3} label="Show more details">
            <section className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-md items-start">
              <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
                <div>
                  <h2 className="font-headline text-headline-md text-text-primary">Device Mix</h2>
                  <p className="text-body-sm text-text-secondary">By payment share in period</p>
                </div>
                <div className="flex flex-col gap-2.5 text-body-sm">
                  {data.device_distribution.map((d) => (
                    <div key={d.device_type} className="flex justify-between py-1.5 border-b border-border-subtle last:border-b-0">
                      <span className="text-text-secondary">{d.device_type}</span>
                      <span className="tabular-nums text-text-primary font-medium">{formatPercent(d.share_pct, 1)}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
                <div>
                  <h2 className="font-headline text-headline-md text-text-primary">New vs Returning</h2>
                  <p className="text-body-sm text-text-secondary">New = first-ever payment in selected window</p>
                </div>
                <div className="flex flex-col gap-2.5 text-body-sm">
                  <div className="flex justify-between py-1.5 border-b border-border-subtle">
                    <span className="text-text-secondary">Returning</span>
                    <span className="tabular-nums text-on-teal-tint font-medium">
                      {formatNumber(data.new_vs_returning.returning)} ({formatPercent(data.new_vs_returning.returning_pct, 1)})
                    </span>
                  </div>
                  <div className="flex justify-between py-1.5">
                    <span className="text-text-secondary">New</span>
                    <span className="tabular-nums text-on-info-tint font-medium">
                      {formatNumber(data.new_vs_returning.new)} ({formatPercent(data.new_vs_returning.new_pct, 1)})
                    </span>
                  </div>
                </div>
              </div>

              {profilePanel}
            </section>
          </MoreDetails>

          {can('transactions:read') && (
            <NextStep
              text="Look up payments for a customer ID in Payments to inspect individual timelines."
              actionLabel="Open Payments"
              to={profile?.customer_id ? `/transactions?search=${encodeURIComponent(profile.customer_id)}` : '/transactions'}
            />
          )}
        </>
      )}
    </div>
  )
}
