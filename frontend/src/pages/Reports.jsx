import { useCallback, useEffect, useState } from 'react'
import DataTable from '../components/DataTable'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import ExportButton from '../components/ExportButton'
import IstTime from '../components/IstTime'
import LoadingState from '../components/LoadingState'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import PageHeader from '../components/PageHeader'
import Pagination from '../components/Pagination'
import PlainSummary from '../components/PlainSummary'
import StatusBadge from '../components/StatusBadge'
import { useFilters } from '../context/FilterContext'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { usePermissions } from '../hooks/usePermissions'
import { analyticsService } from '../services/analyticsService'
import { reportService } from '../services/reportService'
import { REPORT_TYPE_VALUES } from '../utils/constants'
import { formatFriendlyRef, formatINR, formatIST, formatNumber } from '../utils/format'
import { ICONS } from '../utils/icons'
import { getEnumLabel, plainTextCleanup, REPORT_FRIENDLY_DESCRIPTIONS } from '../utils/labels'
import { summarizeReports } from '../utils/summaries'

export default function Reports() {
  const { filters, setFilter, toQueryParams } = useFilters()
  const { can } = usePermissions()
  const { addToast } = useToast()
  const { isSimple } = useViewMode()

  const [reportType, setReportType] = useState('DAILY_TRANSACTION_SUMMARY')
  const [merchantFilter, setMerchantFilter] = useState('')
  const [methodFilter, setMethodFilter] = useState('')
  const [filterOpts, setFilterOpts] = useState({ merchants: [], payment_methods: [] })

  const [reportsList, setReportsList] = useState({ items: [], page: 1, total: 0, total_pages: 1 })
  const [page, setPage] = useState(1)
  const [selectedReport, setSelectedReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [genBusy, setGenBusy] = useState(false)
  const [error, setError] = useState(null)

  const loadReports = useCallback(
    async (signal) => {
      setLoading(true)
      setError(null)
      try {
        const [listRes, optRes] = await Promise.all([
          reportService.listReports({ page, page_size: 10 }, signal),
          analyticsService.getFilterOptions(signal).catch(() => null),
        ])
        setReportsList(listRes)
        if (optRes) setFilterOpts(optRes)
        if (listRes?.items?.length > 0 && !selectedReport) {
          const full = await reportService.getReport(listRes.items[0].report_id, signal)
          setSelectedReport(full)
        }
      } catch (err) {
        if (err.name === 'CanceledError' || err.name === 'AbortError') return
        setError(err)
      } finally {
        setLoading(false)
      }
    },
    [page, selectedReport],
  )

  useEffect(() => {
    const controller = new AbortController()
    loadReports(controller.signal)
    return () => controller.abort()
  }, [loadReports])

  async function handleGenerate() {
    setGenBusy(true)
    try {
      const qp = toQueryParams()
      const created = await reportService.generateReport({
        report_type: reportType,
        date_range: { range: filters.range, from: qp.date_from, to: qp.date_to },
        filters: {
          range: filters.range,
          ...(qp.date_from ? { date_from: qp.date_from } : {}),
          ...(qp.date_to ? { date_to: qp.date_to } : {}),
          ...(merchantFilter ? { merchant_id: merchantFilter } : {}),
          ...(methodFilter ? { payment_method: methodFilter } : {}),
        },
      })
      setSelectedReport(created)
      addToast(`Report ${created.report_id} ready`, 'success')
      const listRes = await reportService.listReports({ page: 1, page_size: 10 })
      setPage(1)
      setReportsList(listRes)
    } catch (err) {
      addToast(err.message || 'Report generation failed', 'error')
    } finally {
      setGenBusy(false)
    }
  }

  async function handleSelectRow(row) {
    try {
      const full = await reportService.getReport(row.report_id)
      setSelectedReport(full)
    } catch (err) {
      addToast(err.message || 'Unable to load report', 'error')
    }
  }

  const payload = selectedReport?.payload || {}
  const canGenerate = can('reports:generate')
  const visibleSummaryKpis = isSimple
    ? (payload.summary_kpis || []).slice(0, 4)
    : payload.summary_kpis || []

  const historyColumns = [
    {
      key: 'report_id',
      label: 'Report ID',
      render: (r) => <span className="font-mono text-mono-sm text-on-teal-tint font-medium">{r.report_id}</span>,
    },
    { key: 'title', label: 'Title', render: (r) => <span className="text-text-primary font-medium">{r.title}</span> },
    {
      key: 'report_type',
      label: 'Type',
      render: (r) => (
        <span className="text-body-sm text-text-secondary">
          {getEnumLabel('REPORT_TYPES', r.report_type)}
        </span>
      ),
    },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
    {
      key: 'generated_at',
      label: 'Created (IST)',
      render: (r) => <span className="font-mono text-mono-sm text-text-secondary">{formatIST(r.generated_at)}</span>,
    },
    {
      key: 'download',
      label: 'Download',
      render: (r) => (
        <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            onClick={() => reportService.downloadReport(r.report_id, 'csv')}
            className="text-label-sm font-label text-on-teal-tint hover:underline"
          >
            CSV
          </button>
          <button
            type="button"
            onClick={() => reportService.downloadReport(r.report_id, 'pdf')}
            className="text-label-sm font-label text-on-purple-tint hover:underline"
          >
            PDF
          </button>
        </div>
      ),
    },
  ]

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Reports"
        helpKey="reports"
        subtitle="Create and download CSV or PDF summaries in three quick steps."
        actions={
          <>
            {!isSimple && (
              <ExportButton
                label="Download CSV"
                disabled={!selectedReport}
                onExport={async () => {
                  await reportService.downloadReport(selectedReport.report_id, 'csv')
                  addToast('Report CSV downloaded', 'success')
                }}
              />
            )}
            <ExportButton
              label={isSimple ? 'Download' : 'Download PDF'}
              variant="primary"
              disabled={!selectedReport}
              onExport={async () => {
                await reportService.downloadReport(selectedReport.report_id, 'pdf')
                addToast('Report downloaded', 'success')
              }}
            />
          </>
        }
      />

      {/* Three-Step Generator */}
      <section
        aria-label="Create a report"
        className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3"
      >
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-end">
          <label className="lg:col-span-5 flex flex-col gap-1">
            <span className="font-label text-label-sm text-text-secondary">1. Choose a report</span>
            <select
              aria-label="Report category"
              value={reportType}
              onChange={(e) => setReportType(e.target.value)}
              className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
            >
              {REPORT_TYPE_VALUES.map((rt) => (
                <option key={rt} value={rt}>
                  {getEnumLabel('REPORT_TYPES', rt)}
                </option>
              ))}
            </select>
            <span className="text-label-sm text-text-secondary">
              {REPORT_FRIENDLY_DESCRIPTIONS[reportType] || ''}
            </span>
          </label>

          <label className="lg:col-span-4 flex flex-col gap-1">
            <span className="font-label text-label-sm text-text-secondary">2. Choose a period</span>
            <select
              aria-label="Date range"
              value={filters.range}
              onChange={(e) => setFilter('range', e.target.value)}
              className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
            >
              <option value="today">Today</option>
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
              <option value="90d">Last 90 days</option>
            </select>
            <span className="text-label-sm text-text-secondary">
              {isSimple ? 'Uses full-day calendar boundaries' : 'Uses IST calendar boundaries'}
            </span>
          </label>

          <div className="lg:col-span-3 flex flex-col gap-1">
            <span className="font-label text-label-sm text-text-secondary">3. Generate</span>
            {canGenerate ? (
              <button
                type="button"
                disabled={genBusy}
                onClick={handleGenerate}
                className="w-full px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 disabled:opacity-50"
              >
                {genBusy ? 'Generating…' : 'Generate report'}
              </button>
            ) : (
              <button
                type="button"
                disabled
                title="View-only accounts can download existing reports but cannot create new ones"
                className="w-full px-4 py-2 rounded bg-surface border border-border-subtle text-text-secondary font-label text-label-md cursor-not-allowed opacity-70"
              >
                Generate report (locked)
              </button>
            )}
          </div>
        </div>
      </section>

      <PlainSummary
        text={summarizeReports(selectedReport)}
        note="Synthetic or simulated data is clearly labelled inside every report."
      />

      {loading && !selectedReport && reportsList.items.length === 0 ? (
        <LoadingState lines={5} />
      ) : error ? (
        <ErrorState error={error} onRetry={() => loadReports()} />
      ) : selectedReport ? (
        <div className="flex flex-col gap-gutter-md">
          {selectedReport.contains_simulated_data && (
            <div className="flex items-start gap-2.5 px-4 py-2.5 rounded-md bg-warning-tint/70 border border-warning/40 text-body-sm text-on-warning-tint">
              <ICONS.alert size={18} className="shrink-0 mt-0.5" aria-hidden="true" />
              <p>
                <strong>{isSimple ? 'Demo Data Notice:' : 'Simulated / Demo Data Disclosure:'}</strong> This report includes data from{' '}
                {Object.entries(selectedReport.data_sources_summary || {})
                  .map(([k, v]) => `${isSimple ? getEnumLabel('DATA_SOURCES', k) : k}: ${formatNumber(v)}`)
                  .join(' · ')}
                . Figures do not represent real bank or payment service metrics.
              </p>
            </div>
          )}

          <section className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4">
            <div className="flex flex-wrap items-start justify-between gap-2 pb-3 border-b border-border-subtle">
              <div>
                <span className="font-mono text-mono-sm text-on-teal-tint">
                  {isSimple ? formatFriendlyRef(selectedReport.report_id) : selectedReport.report_id} ·{' '}
                  {getEnumLabel('REPORT_TYPES', selectedReport.report_type)}
                </span>
                <h2 className="font-headline text-headline-md text-text-primary mt-0.5">{selectedReport.title}</h2>
              </div>
              <div className="text-right text-body-sm text-text-secondary">
                <div>Created by {selectedReport.generated_by_name}</div>
                <IstTime value={selectedReport.generated_at} className="text-text-secondary" />
              </div>
            </div>

            <div className={`grid grid-cols-1 sm:grid-cols-2 ${isSimple ? 'lg:grid-cols-4' : 'lg:grid-cols-5'} gap-3`}>
              {visibleSummaryKpis.map((kpi, idx) => (
                <div key={idx} className="p-3.5 rounded bg-card-elevated border border-border-subtle">
                  <span className="font-label text-label-sm text-text-secondary block">
                    {isSimple ? plainTextCleanup(kpi.label) : kpi.label}
                  </span>
                  <span className="font-metric text-metric-md text-text-primary tabular-nums mt-1 block">
                    {typeof kpi.value === 'number'
                      ? kpi.label.includes('INR') || kpi.label.includes('Value')
                        ? formatINR(kpi.value, 0)
                        : formatNumber(kpi.value)
                      : kpi.value ?? '—'}
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-md">
            <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
              <h2 className="font-headline text-headline-md text-text-primary">Key Findings</h2>
              <div className="flex flex-col gap-2.5 text-body-sm">
                {(payload.key_findings || []).map((f, i) => (
                  <div key={i} className="p-3.5 rounded bg-card-elevated border border-border-subtle">
                    <span className="font-label text-label-md text-on-teal-tint block">
                      {isSimple ? plainTextCleanup(f.title) : f.title}
                    </span>
                    <p className="text-text-primary mt-0.5">
                      {isSimple ? plainTextCleanup(f.statement) : f.statement}
                    </p>
                    {f.assumption && (
                      <p className="text-label-sm text-on-warning-tint mt-0.5">
                        {isSimple ? plainTextCleanup(f.assumption) : f.assumption}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
              <h2 className="font-headline text-headline-md text-text-primary">Recommended Actions</h2>
              <ul className="flex flex-col gap-2.5 text-body-sm text-text-secondary">
                {(payload.recommended_actions || []).map((act, i) => (
                  <li key={i} className="p-3.5 rounded bg-card-elevated border border-border-subtle">
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="font-label text-label-md text-text-primary font-medium">
                        {isSimple ? plainTextCleanup(act.action) : act.action}
                      </span>
                      <span className="px-2 py-0.5 rounded-sm bg-info-tint text-on-info-tint font-label text-label-sm">
                        {act.label || 'Suggested · requires human review'}
                      </span>
                    </div>
                    <p>{isSimple ? plainTextCleanup(act.evidence) : act.evidence}</p>
                  </li>
                ))}
              </ul>
            </div>
          </section>
        </div>
      ) : (
        <EmptyState
          title="No reports created yet"
          message={
            canGenerate
              ? 'Choose a report and period above, then click Generate report.'
              : 'No created reports exist for this workspace yet.'
          }
        />
      )}

      <MoreDetails label="Show filters, tables & report history" count={4}>
        <section className="bg-card border border-border-subtle rounded-md p-4 shadow-[0_1px_2px_rgba(36,59,58,0.04)] grid grid-cols-1 sm:grid-cols-2 gap-3">
          <label className="flex flex-col gap-1 text-body-sm">
            <span className="text-label-sm text-text-secondary">Optional merchant filter</span>
            <select
              aria-label="Merchant filter"
              value={merchantFilter}
              onChange={(e) => setMerchantFilter(e.target.value)}
              className="px-3 py-2 rounded bg-surface border border-border-subtle text-text-primary"
            >
              <option value="">All merchants</option>
              {(filterOpts.merchants || []).map((m) => (
                <option key={m.merchant_id} value={m.merchant_id}>{m.merchant_name}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-body-sm">
            <span className="text-label-sm text-text-secondary">Optional payment method filter</span>
            <select
              aria-label="Payment method"
              value={methodFilter}
              onChange={(e) => setMethodFilter(e.target.value)}
              className="px-3 py-2 rounded bg-surface border border-border-subtle text-text-primary"
            >
              <option value="">All payment methods</option>
              {(filterOpts.payment_methods || []).map((pm) => (
                <option key={pm} value={pm}>{pm}</option>
              ))}
            </select>
          </label>
        </section>

        {(payload.assumptions || []).length > 0 && (
          <section className="bg-card border border-border-subtle rounded-md p-gutter-lg text-body-sm text-text-secondary">
            <h3 className="font-headline text-headline-sm text-text-primary mb-2">Report Formulas &amp; Assumptions</h3>
            <ul className="list-disc pl-4 flex flex-col gap-1">
              {(payload.key_findings || []).map((f, i) => (
                <li key={`f-${i}`} className="font-mono text-label-sm">
                  {f.title}: {f.formula}
                </li>
              ))}
              {payload.assumptions.map((a, i) => (
                <li key={`a-${i}`}>{a}</li>
              ))}
            </ul>
          </section>
        )}

        {(payload.tables || []).map((tbl, idx) => (
          <section key={idx} className="bg-card border border-border-subtle rounded-md shadow-[0_1px_2px_rgba(36,59,58,0.04)] overflow-hidden">
            <div className="px-gutter-lg py-3 border-b border-border-subtle">
              <h3 className="font-headline text-headline-sm text-text-primary">{tbl.title}</h3>
            </div>
            <div tabIndex={0} className="overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep">
              <table className="w-full text-left border-collapse text-body-sm">
                <thead className="bg-card-elevated border-b border-border-subtle">
                  <tr>
                    {(tbl.columns || []).map((c, ci) => (
                      <th key={ci} className="px-4 py-2.5 font-label text-label-md text-text-secondary uppercase">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle tabular-nums">
                  {(tbl.rows || []).map((row, ri) => (
                    <tr key={ri} className="hover:bg-card-elevated">
                      {row.map((cell, ci) => (
                        <td key={ci} className="px-4 py-2.5 text-text-primary">
                          {cell ?? '—'}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))}

        <section className="flex flex-col gap-3">
          <h2 className="font-headline text-headline-md text-text-primary">Past Reports</h2>
          <DataTable
            columns={historyColumns}
            rows={reportsList.items || []}
            rowKey={(r) => r.report_id}
            selectedRowKey={selectedReport?.report_id}
            onRowClick={handleSelectRow}
            emptyTitle="No report history"
            emptyMessage="Created reports appear here for viewing and CSV/PDF export."
          />
          <Pagination
            page={reportsList.page || page}
            totalPages={reportsList.total_pages || 1}
            total={reportsList.total || 0}
            onPageChange={setPage}
          />
        </section>
      </MoreDetails>

      <NextStep text="Return to Overview to explore live payment health." actionLabel="Go to Overview" to="/overview" />
    </div>
  )
}
