import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import ConfirmDialog from '../components/ConfirmDialog'
import CopyRef from '../components/CopyRef'
import DataTable from '../components/DataTable'
import DetailDrawer from '../components/DetailDrawer'
import ErrorState from '../components/ErrorState'
import ExportButton from '../components/ExportButton'
import FilterBar from '../components/FilterBar'
import IstTime from '../components/IstTime'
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
import { useApi } from '../hooks/useApi'
import { useDebounce } from '../hooks/useDebounce'
import { usePermissions } from '../hooks/usePermissions'
import { createCase } from '../services/investigationService'
import {
  downloadImportErrorsCsv,
  exportTransactionsCsv,
  getImportBatch,
  getTransactionDetail,
  listTransactions,
  uploadTransactionsCsv,
} from '../services/transactionService'
import { DATA_SOURCES, DATE_RANGES, PAYMENT_METHOD_LABELS, PAYMENT_METHODS, TRANSACTION_STATUSES } from '../utils/constants'
import { formatFriendlyRef, formatINR, formatNumber } from '../utils/format'
import { ICONS } from '../utils/icons'
import { friendlyAnomalyBand, friendlyReason, friendlyStatus, getEnumLabel, RISK_LABELS } from '../utils/labels'
import { getRiskBandLabels } from '../utils/risk'
import { summarizePayments } from '../utils/summaries'

const ALL_COLUMNS = [
  { key: 'transaction_id', label: 'Payment ID' },
  { key: 'customer_id', label: 'Customer' },
  { key: 'merchant_name', label: 'Merchant' },
  { key: 'transaction_amount', label: 'Amount' },
  { key: 'payment_method', label: 'Method' },
  { key: 'transaction_status', label: 'Status' },
  { key: 'risk_score', label: 'Risk' },
  { key: 'transaction_time', label: 'Time' },
  { key: 'actions', label: 'Inspect' },
]
const DEFAULT_COLS = ALL_COLUMNS.map((c) => c.key)
const SIMPLE_COLS = [
  'transaction_time',
  'transaction_amount',
  'merchant_name',
  'transaction_status',
  'risk_score',
]

function loadSavedColumns() {
  try {
    const raw = localStorage.getItem('pg_explorer_cols')
    if (raw) {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed) && parsed.length) return parsed
    }
  } catch {
    /* ignore storage errors */
  }
  return DEFAULT_COLS
}

export default function TransactionExplorer() {
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()
  const filtersCtx = useFilters()
  const toast = useToast()
  const { can } = usePermissions()
  const { isSimple, isDetailed } = useViewMode()

  const searchInputRef = useRef(null)
  const [searchInput, setSearchInput] = useState(searchParams.get('search') || '')
  const debouncedSearch = useDebounce(searchInput, 300)

  const page = Number(searchParams.get('page') || 1)
  const pageSize = Number(searchParams.get('page_size') || (isSimple ? 10 : 25))
  const sort = searchParams.get('sort') || 'transaction_time:desc'
  const statusParam = searchParams.get('status') || ''
  const methodParam = searchParams.get('payment_method') || ''
  const merchantParam = searchParams.get('merchant_id') || ''
  const riskParam = searchParams.get('risk_level') || ''
  const sourceParam = searchParams.get('data_source') || ''
  const minAmount = searchParams.get('min_amount') || ''
  const maxAmount = searchParams.get('max_amount') || ''
  const rangeParam = searchParams.get('range') || '30d'
  const dateFrom = searchParams.get('date_from') || ''
  const dateTo = searchParams.get('date_to') || ''
  const selectedTxnId = searchParams.get('txn') || ''

  const [showMoreFilters, setShowMoreFilters] = useState(
    Boolean(methodParam || merchantParam || riskParam || sourceParam || maxAmount),
  )
  const [colsOpen, setColsOpen] = useState(false)
  const [visibleCols, setVisibleCols] = useState(loadSavedColumns)
  const [exportConfirmOpen, setExportConfirmOpen] = useState(false)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [uploadFile, setUploadFile] = useState(null)
  const [uploadSource, setUploadSource] = useState('imported')
  const [scoreAfter, setScoreAfter] = useState(false)
  const [uploadBusy, setUploadBusy] = useState(false)
  const [uploadBatch, setUploadBatch] = useState(null)

  const [detailData, setDetailData] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState(null)
  const [openingCase, setOpeningCase] = useState(false)

  useEffect(() => {
    const next = new URLSearchParams(searchParams)
    if (debouncedSearch.trim()) next.set('search', debouncedSearch.trim())
    else next.delete('search')
    if (next.toString() !== searchParams.toString()) {
      next.set('page', '1')
      setSearchParams(next, { replace: true })
    }
  }, [debouncedSearch])

  const queryParams = useMemo(() => {
    const p = { page, page_size: pageSize, sort, range: rangeParam }
    if (rangeParam === 'custom' && dateFrom && dateTo) {
      p.date_from = dateFrom
      p.date_to = dateTo
    }
    if (debouncedSearch.trim()) p.search = debouncedSearch.trim()
    if (statusParam) p.status = statusParam
    if (methodParam) p.payment_method = methodParam
    if (merchantParam) p.merchant_id = merchantParam
    if (riskParam) p.risk_level = riskParam
    if (sourceParam) p.data_source = sourceParam
    if (minAmount) p.min_amount = minAmount
    if (maxAmount) p.max_amount = maxAmount
    return p
  }, [page, pageSize, sort, rangeParam, dateFrom, dateTo, debouncedSearch, statusParam, methodParam, merchantParam, riskParam, sourceParam, minAmount, maxAmount])

  const { data, loading, error, reload } = useApi(
    (signal) => listTransactions(queryParams, signal),
    [JSON.stringify(queryParams)],
  )

  useEffect(() => {
    if (!selectedTxnId) {
      setDetailData(null)
      return undefined
    }
    const ctrl = new AbortController()
    setDetailLoading(true)
    setDetailError(null)
    getTransactionDetail(selectedTxnId, ctrl.signal)
      .then((res) => setDetailData(res))
      .catch((err) => {
        if (err?.code !== 'ERR_CANCELED') setDetailError(err)
      })
      .finally(() => setDetailLoading(false))
    return () => ctrl.abort()
  }, [selectedTxnId])

  function updateParam(key, val, resetPage = true) {
    const next = new URLSearchParams(searchParams)
    if (val === '' || val === null || val === undefined) next.delete(key)
    else next.set(key, String(val))
    if (resetPage && key !== 'page' && key !== 'txn') next.set('page', '1')
    setSearchParams(next, { replace: true })
  }

  function resetAllFilters() {
    setSearchInput('')
    setSearchParams({ range: rangeParam }, { replace: true })
  }

  function toggleColumn(key) {
    setVisibleCols((prev) => {
      const next = prev.includes(key) ? (prev.length > 2 ? prev.filter((k) => k !== key) : prev) : [...prev, key]
      try {
        localStorage.setItem('pg_explorer_cols', JSON.stringify(next))
      } catch {
        /* ignore */
      }
      return next
    })
  }

  const [sortField, sortDir] = sort.split(':')
  function handleSort(field) {
    const nextDir = sortField === field && sortDir === 'desc' ? 'asc' : 'desc'
    updateParam('sort', `${field}:${nextDir}`)
  }

  async function doExport() {
    try {
      await exportTransactionsCsv(queryParams)
      toast?.push('Payments CSV downloaded.', { tone: 'success' })
    } catch (err) {
      toast?.push(err?.message || 'Export failed.', { tone: 'danger' })
    }
  }

  async function handleUploadSubmit(e) {
    e.preventDefault()
    if (!uploadFile) return
    setUploadBusy(true)
    try {
      const queued = await uploadTransactionsCsv(uploadFile, { dataSource: uploadSource, scoreAfterImport: scoreAfter })
      setUploadBatch(queued)
      for (let i = 0; i < 30; i += 1) {
        await new Promise((r) => setTimeout(r, 800))
        const statusDoc = await getImportBatch(queued.batch_id)
        setUploadBatch(statusDoc)
        if (statusDoc.status === 'COMPLETED' || statusDoc.status === 'FAILED') break
      }
      reload()
      filtersCtx?.refreshMeta?.()
    } catch (err) {
      toast?.push(err?.message || 'CSV upload failed.', { tone: 'danger' })
    } finally {
      setUploadBusy(false)
    }
  }

  async function handleOpenInvestigation() {
    if (!detailData?.transaction?.transaction_id) return
    if (detailData.case?.case_id) {
      navigate(`/investigations?case=${encodeURIComponent(detailData.case.case_id)}`)
      return
    }
    setOpeningCase(true)
    try {
      const created = await createCase({ transaction_id: detailData.transaction.transaction_id })
      toast?.push(`Opened ${created.case_id}`, { tone: 'success' })
      navigate(`/investigations?case=${encodeURIComponent(created.case_id)}`)
    } catch (err) {
      toast?.push(err?.message || 'Unable to open case.', { tone: 'danger' })
    } finally {
      setOpeningCase(false)
    }
  }

  const riskBands = filtersCtx?.meta?.risk_bands
  const riskLabels = getRiskBandLabels(riskBands)
  const counts = data?.status_counts || {}

  const tableColumns = [
    {
      key: 'transaction_id',
      label: isDetailed ? 'Payment ID' : 'Reference',
      render: (r) => <CopyRef id={r.transaction_id} />,
    },
    {
      key: 'transaction_time',
      label: isDetailed ? 'Time (IST)' : 'When',
      sortable: true,
      sortKey: 'transaction_time',
      render: (r) => <IstTime value={r.transaction_time} />,
    },
    {
      key: 'customer_id',
      label: 'Customer',
      render: (r) => <CopyRef id={r.customer_id} />,
    },
    {
      key: 'merchant_name',
      label: 'Merchant',
      render: (r) => <span className="font-medium text-text-primary">{r.merchant_name || r.merchant_id || '—'}</span>,
    },
    {
      key: 'transaction_amount',
      label: 'Amount',
      align: 'right',
      sortable: true,
      sortKey: 'transaction_amount',
      render: (r) => <Money value={r.transaction_amount} className="font-medium" />,
    },
    {
      key: 'payment_method',
      label: 'Method',
      render: (r) => <span className="text-text-secondary">{PAYMENT_METHOD_LABELS[r.payment_method] || r.payment_method}</span>,
    },
    {
      key: 'transaction_status',
      label: 'Status',
      render: (r) => <StatusBadge status={r.transaction_status} />,
    },
    {
      key: 'risk_score',
      label: 'Risk',
      sortable: true,
      sortKey: 'risk_score',
      render: (r) => (
        <RiskBadge
          score={r.latest_prediction?.risk_score}
          level={r.latest_prediction?.risk_level}
          riskBands={riskBands}
        />
      ),
    },
    {
      key: 'actions',
      label: 'Inspect',
      render: (r) => (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation()
            updateParam('txn', r.transaction_id, false)
          }}
          className="text-on-teal-tint font-label text-label-md hover:underline"
        >
          {r.transaction_status === 'FLAGGED' ? 'Review' : 'Inspect'}
        </button>
      ),
    },
  ]

  const activeColumns = isSimple ? SIMPLE_COLS : visibleCols
  const txn = detailData?.transaction

  const statusChips = isSimple
    ? [
        { key: 'SUCCESS', label: 'Went through', val: counts.SUCCESS, cls: 'text-on-teal-tint' },
        { key: 'FAILED', label: 'Failed', val: counts.FAILED, cls: 'text-on-danger-tint' },
        { key: 'FLAGGED', label: 'On hold for review', val: counts.FLAGGED, cls: 'text-on-warning-tint' },
      ]
    : [
        { key: '', label: 'Total Transactions', val: counts.total, cls: 'text-text-primary' },
        { key: 'SUCCESS', label: 'Went through', val: counts.SUCCESS, cls: 'text-on-teal-tint' },
        { key: 'FAILED', label: 'Failed', val: counts.FAILED, cls: 'text-on-danger-tint' },
        { key: 'PENDING', label: 'In progress', val: counts.PENDING, cls: 'text-on-info-tint' },
        { key: 'FLAGGED', label: 'On hold for review', val: counts.FLAGGED, cls: 'text-on-warning-tint' },
      ]

  const extraFilterCount = [merchantParam, methodParam, riskParam, sourceParam, maxAmount].filter(Boolean).length
  const showAdvancedFilters = isDetailed || showMoreFilters

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Payments"
        helpKey="payments"
        subtitle="Where is that payment? Search, filter, or click any row for its story."
        actions={
          isSimple ? (
            <button
              type="button"
              onClick={() => searchInputRef.current?.focus()}
              className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 min-h-[44px]"
            >
              <ICONS.search size={16} aria-hidden="true" />
              <span>Search</span>
            </button>
          ) : (
            <>
              <button
                type="button"
                disabled={!can('transactions:import')}
                title={!can('transactions:import') ? 'Only admins can upload CSV files' : undefined}
                onClick={() => {
                  setUploadBatch(null)
                  setUploadFile(null)
                  setUploadOpen(true)
                }}
                className="inline-flex items-center gap-2 px-3.5 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated disabled:opacity-45 disabled:cursor-not-allowed"
              >
                <ICONS.upload size={16} aria-hidden="true" />
                <span>Upload CSV</span>
              </button>
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setColsOpen((o) => !o)}
                  className="inline-flex items-center gap-2 px-3.5 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated"
                >
                  <ICONS.columns size={16} aria-hidden="true" />
                  <span>Columns</span>
                </button>
                {colsOpen && (
                  <div className="absolute right-0 top-11 z-40 w-52 bg-card border border-border-subtle rounded-md shadow-lg p-3 flex flex-col gap-2">
                    {ALL_COLUMNS.map((c) => (
                      <label key={c.key} className="inline-flex items-center gap-2 text-body-sm cursor-pointer">
                        <input
                          type="checkbox"
                          checked={visibleCols.includes(c.key)}
                          onChange={() => toggleColumn(c.key)}
                          className="rounded-sm border-border-subtle text-primary-deep"
                        />
                        <span>{c.label}</span>
                      </label>
                    ))}
                  </div>
                )}
              </div>
              {can('transactions:export') && (
                <ExportButton
                  label={`Download CSV (${formatNumber(data?.total ?? 0)})`}
                  variant="primary"
                  disabled={!data?.total}
                  onExport={() => {
                    if ((data?.total || 0) > 100000) {
                      setExportConfirmOpen(true)
                      return Promise.resolve()
                    }
                    return doExport()
                  }}
                />
              )}
            </>
          )
        }
      />

      {data && (
        <PlainSummary
          text={summarizePayments(data)}
          note="Risk indicators are warning signs only — not proof of fraud."
        />
      )}

      {/* Status Summary Strip */}
      <section
        className={`grid grid-cols-1 ${isSimple ? 'sm:grid-cols-3' : 'sm:grid-cols-3 lg:grid-cols-5'} gap-gutter-md`}
        aria-label="Status counts"
      >
        {statusChips.map((chip) => {
          const active = statusParam === chip.key
          return (
            <button
              key={chip.label}
              type="button"
              data-testid="status-chip"
              title={isSimple ? 'Click to filter; click again to clear' : undefined}
              onClick={() => updateParam('status', isSimple && active ? '' : chip.key)}
              className={`text-left bg-card border rounded-md p-4 shadow-[0_1px_2px_rgba(36,59,58,0.04)] transition-colors ${
                active ? 'border-primary-deep bg-teal-tint/25' : 'border-border-subtle hover:border-border-active'
              }`}
            >
              <span className="font-label text-label-md text-text-secondary block">{chip.label}</span>
              <span className={`font-metric text-metric-md tabular-nums mt-1 block ${chip.cls}`}>
                {formatNumber(chip.val)}
              </span>
            </button>
          )
        })}
      </section>

      <FilterBar
        onReset={resetAllFilters}
        footerLeft={
          <div className="flex flex-wrap items-center gap-2 text-body-sm">
            {isSimple && (
              <button
                type="button"
                aria-expanded={showMoreFilters}
                onClick={() => setShowMoreFilters((v) => !v)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-border-subtle bg-surface text-label-sm font-label text-text-primary hover:border-border-active"
              >
                {showMoreFilters ? (
                  <ICONS.chevronDown size={14} aria-hidden="true" />
                ) : (
                  <ICONS.chevronRight size={14} aria-hidden="true" />
                )}
                <span>{showMoreFilters ? 'Fewer filters' : 'More filters'}</span>
                {extraFilterCount > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full bg-teal-tint text-on-teal-tint tabular-nums">
                    {extraFilterCount}
                  </span>
                )}
              </button>
            )}
            {showAdvancedFilters && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-text-secondary">Max amount (₹):</span>
                <input
                  type="number"
                  aria-label="Maximum amount"
                  placeholder="Max"
                  value={maxAmount}
                  onChange={(e) => updateParam('max_amount', e.target.value)}
                  className="w-24 px-2.5 py-1 rounded bg-surface border border-border-subtle text-body-sm"
                />
              </div>
            )}
          </div>
        }
      >
        <input
          ref={searchInputRef}
          type="search"
          aria-label="Search payment ID, customer, or merchant"
          placeholder="Search ID, customer, merchant…"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary placeholder:text-text-secondary"
        />
        <select
          aria-label="Time period"
          value={rangeParam}
          onChange={(e) => updateParam('range', e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
        >
          {DATE_RANGES.filter((r) => r.value !== 'custom' || (dateFrom && dateTo)).map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Status"
          value={statusParam}
          onChange={(e) => updateParam('status', e.target.value)}
          className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
        >
          <option value="">All statuses</option>
          {TRANSACTION_STATUSES.map((st) => (
            <option key={st} value={st}>
              {friendlyStatus(st)}
            </option>
          ))}
        </select>
        {showAdvancedFilters && (
          <input
            type="number"
            aria-label="Minimum amount"
            placeholder="Min amount (₹)"
            value={minAmount}
            onChange={(e) => updateParam('min_amount', e.target.value)}
            className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary placeholder:text-text-secondary"
          />
        )}
        {showAdvancedFilters && (
          <>
            <select
              aria-label="Merchant"
              value={merchantParam}
              onChange={(e) => updateParam('merchant_id', e.target.value)}
              className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
            >
              <option value="">All merchants</option>
              {(filtersCtx?.meta?.merchants || []).map((m) => (
                <option key={m.merchant_id} value={m.merchant_id}>
                  {isDetailed ? `${m.merchant_name} (${m.merchant_id})` : m.merchant_name}
                </option>
              ))}
            </select>
            <select
              aria-label="Payment method"
              value={methodParam}
              onChange={(e) => updateParam('payment_method', e.target.value)}
              className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
            >
              <option value="">All payment methods</option>
              {PAYMENT_METHODS.map((pm) => (
                <option key={pm} value={pm}>
                  {PAYMENT_METHOD_LABELS[pm]}
                </option>
              ))}
            </select>
            <select
              aria-label="Risk level"
              value={riskParam}
              onChange={(e) => updateParam('risk_level', e.target.value)}
              className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
            >
              <option value="">All risk levels</option>
              {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL', 'UNSCORED'].map((lvl) => (
                <option key={lvl} value={lvl}>
                  {isDetailed ? riskLabels[lvl] : RISK_LABELS[lvl] || 'Not checked yet'}
                </option>
              ))}
            </select>
            <select
              aria-label="Data source"
              value={sourceParam}
              onChange={(e) => updateParam('data_source', e.target.value)}
              className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
            >
              <option value="">All sources</option>
              {DATA_SOURCES.map((ds) => (
                <option key={ds} value={ds}>
                  {getEnumLabel('DATA_SOURCES', ds)}
                </option>
              ))}
            </select>
          </>
        )}
      </FilterBar>

      {data?.scope && <ScopeNote scope={data.scope} />}

      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : (
        <>
          <DataTable
            columns={tableColumns}
            rows={data?.items || []}
            visibleColumns={activeColumns}
            sortField={sortField}
            sortDir={sortDir}
            onSort={handleSort}
            selectedRowKey={selectedTxnId}
            onRowClick={(row) => updateParam('txn', row.transaction_id, false)}
            loading={loading}
            showJumpToDataRange
          />
          {data && (
            <Pagination
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              totalPages={data.total_pages}
              onPageChange={(p) => updateParam('page', p, false)}
              onPageSizeChange={(sz) => updateParam('page_size', sz)}
            />
          )}
          {isSimple && (can('transactions:export') || can('transactions:import')) && (
            <MoreDetails label="Download & upload options" count={2}>
              <div className="flex flex-wrap items-center gap-3">
                {can('transactions:export') && (
                  <ExportButton
                    label={`Download CSV (${formatNumber(data?.total ?? 0)})`}
                    disabled={!data?.total}
                    onExport={() => {
                      if ((data?.total || 0) > 100000) {
                        setExportConfirmOpen(true)
                        return Promise.resolve()
                      }
                      return doExport()
                    }}
                  />
                )}
                {can('transactions:import') && (
                  <button
                    type="button"
                    onClick={() => {
                      setUploadBatch(null)
                      setUploadFile(null)
                      setUploadOpen(true)
                    }}
                    className="inline-flex items-center gap-2 px-3.5 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated"
                  >
                    <ICONS.upload size={16} aria-hidden="true" />
                    <span>Upload CSV</span>
                  </button>
                )}
              </div>
            </MoreDetails>
          )}
        </>
      )}

      {can('fraud:read') && (
        <NextStep
          text="Want to see which payments need a double-check?"
          actionLabel="Open Suspicious Payments"
          to="/fraud-detection"
        />
      )}

      {/* Payment Detail Drawer */}
      <DetailDrawer
        open={Boolean(selectedTxnId)}
        title={isDetailed ? selectedTxnId || 'Payment' : formatFriendlyRef(selectedTxnId) || 'Payment'}
        subtitle={txn ? `${txn.merchant_name || ''} · ${getEnumLabel('DATA_SOURCES', txn.data_source)}` : undefined}
        onClose={() => updateParam('txn', '', false)}
        footer={
          txn ? (
            <button
              type="button"
              disabled={!can('cases:write') || openingCase}
              title={!can('cases:write') ? 'Only fraud analysts or admins can open a review case' : undefined}
              onClick={handleOpenInvestigation}
              className="w-full py-2.5 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 disabled:opacity-45 disabled:cursor-not-allowed"
            >
              {detailData?.case?.case_id
                ? `Open ${isDetailed ? detailData.case.case_id : formatFriendlyRef(detailData.case.case_id)}`
                : openingCase
                  ? 'Opening case…'
                  : 'Open review case'}
            </button>
          ) : null
        }
      >
        {detailLoading ? (
          <p className="text-body-sm text-text-secondary">Loading payment details…</p>
        ) : detailError ? (
          <ErrorState error={detailError} compact />
        ) : txn ? (
          <>
            <div className="p-3.5 rounded bg-card-elevated border border-border-subtle">
              <p className="text-body-md font-medium text-text-primary">
                {formatINR(txn.transaction_amount)} at {txn.merchant_name || txn.merchant_id || 'merchant'} —{' '}
                {friendlyStatus(txn.transaction_status).toLowerCase()}
                {txn.failure_reason ? ` (${friendlyReason(txn.failure_reason).toLowerCase()})` : ''}.
              </p>
              <IstTime value={txn.transaction_time} withSeconds className="text-text-secondary mt-1 block" />
            </div>

            <div className="flex items-center justify-between pb-3 border-b border-border-subtle">
              <Money value={txn.transaction_amount} decimals={2} className="font-headline text-headline-lg text-text-primary" />
              <StatusBadge status={txn.transaction_status} />
            </div>

            <div className="pt-1">
              <h3 className="font-headline text-headline-sm text-text-primary mb-3">What happened (timeline)</h3>
              <ol className="flex flex-col gap-3 text-body-sm border-l border-border-subtle pl-3 ml-1.5">
                {(detailData?.timeline || []).map((ev, idx) => (
                  <li key={idx} className="relative">
                    <span className="w-2 h-2 rounded-full bg-primary absolute -left-[16.5px] top-1.5" />
                    <span className="text-text-primary font-medium block">{ev.event}</span>
                    <span className="text-text-secondary text-label-sm block">{ev.detail}</span>
                    <IstTime value={ev.timestamp} withSeconds className="text-text-secondary" />
                  </li>
                ))}
              </ol>
            </div>

            <div className="p-4 rounded bg-purple-tint border border-border-subtle flex flex-col gap-2 text-body-sm">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-on-purple-tint">
                  <Term termKey="riskScore" label="Risk check" />
                </span>
                <span className="text-label-sm text-text-secondary">Warning sign, not proof</span>
              </div>
              {txn.latest_prediction ? (
                <>
                  <div className="flex items-center justify-between">
                    <RiskBadge
                      score={txn.latest_prediction.risk_score}
                      level={txn.latest_prediction.risk_level}
                      riskBands={riskBands}
                    />
                    {txn.latest_prediction.anomaly_score !== null && txn.latest_prediction.anomaly_score !== undefined && (
                      <span className="text-label-sm text-on-purple-tint tabular-nums">
                        <Term termKey="anomalyScore" label="Unusual behaviour" />:{' '}
                        {isDetailed
                          ? Number(txn.latest_prediction.anomaly_score).toFixed(3)
                          : friendlyAnomalyBand(txn.latest_prediction.anomaly_score)}
                      </span>
                    )}
                  </div>
                  {(detailData?.predictions || []).slice(0, 1).map((p) => (
                    <div key={p.id} className="text-text-secondary flex flex-col gap-1">
                      {Array.isArray(p.top_factors) && p.top_factors.length > 0 && (
                        <div className="mt-1">
                          <span className="font-label text-label-sm text-text-primary block">
                            <Term termKey="topFactors" label="What stood out" />
                          </span>
                          <ul className="list-disc pl-4 mt-1">
                            {p.top_factors.map((f) => (
                              <li key={f.feature}>
                                <span className="font-mono text-mono-sm">{f.feature}</span> ({f.direction}, {f.contribution})
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  ))}
                </>
              ) : (
                <p className="text-text-secondary">This payment has not been scored by a model yet.</p>
              )}
            </div>

            <MoreDetails label="Show technical IDs & scoring details" collapseLabel="Hide technical details" count={6}>
              <div className="grid grid-cols-2 gap-3 text-body-sm pt-2">
                <div>
                  <span className="text-text-secondary block">Merchant</span>
                  <span className="text-text-primary font-medium">
                    {txn.merchant_name || '—'} {txn.merchant_id ? `(${txn.merchant_id})` : ''}
                  </span>
                </div>
                <div>
                  <span className="text-text-secondary block">Method &amp; Partner</span>
                  <span className="text-text-primary font-medium">
                    {PAYMENT_METHOD_LABELS[txn.payment_method] || txn.payment_method}
                    {txn.provider_name ? ` · ${txn.provider_name}` : ''}
                  </span>
                </div>
                <div>
                  <span className="text-text-secondary block">Customer ID</span>
                  <Link
                    to={`/customers?search=${encodeURIComponent(txn.customer_id)}`}
                    className="font-mono text-mono-sm text-on-teal-tint hover:underline"
                  >
                    {txn.customer_id}
                  </Link>
                </div>
                <div>
                  <span className="text-text-secondary block">Device ID</span>
                  <span className="font-mono text-mono-sm text-text-primary">
                    {txn.device_id || '—'} {txn.device_type ? `(${txn.device_type})` : ''}
                  </span>
                </div>
                <div>
                  <span className="text-text-secondary block">Location</span>
                  <span className="text-text-primary">
                    {txn.transaction_location?.state || '—'}
                    {txn.transaction_location?.city ? `, ${txn.transaction_location.city}` : ''}
                  </span>
                </div>
                <div>
                  <span className="text-text-secondary block">Failure Reason</span>
                  <span className="text-text-primary">{friendlyReason(txn.failure_reason)}</span>
                </div>
              </div>
              {(detailData?.predictions || []).slice(0, 1).map((p) => (
                <div key={`raw-${p.id}`} className="text-body-sm text-text-secondary">
                  <span>
                    Model: <strong className="font-mono text-text-primary">{p.model_name} v{p.model_version}</strong>
                  </span>
                  {p.calibrated && p.fraud_probability !== null && (
                    <span className="block mt-1">
                      Calibrated fraud probability: <strong className="text-text-primary tabular-nums">{p.fraud_probability}</strong>
                    </span>
                  )}
                </div>
              ))}
            </MoreDetails>
          </>
        ) : null}
      </DetailDrawer>

      <ConfirmDialog
        open={exportConfirmOpen}
        title="Large CSV export"
        message="More than 100,000 payments match the current filters. The download will include the most recent 100,000 rows."
        confirmLabel="Download 100,000 rows"
        onCancel={() => setExportConfirmOpen(false)}
        onConfirm={async () => {
          setExportConfirmOpen(false)
          await doExport()
        }}
      />

      {uploadOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Upload Payments CSV">
          <div className="fixed inset-0 bg-primary-deep/40" onClick={() => !uploadBusy && setUploadOpen(false)} aria-hidden="true" />
          <form onSubmit={handleUploadSubmit} className="relative z-10 max-w-lg w-full bg-card border border-border-subtle rounded-md p-6 shadow-xl flex flex-col gap-4">
            <h2 className="font-headline text-headline-md text-text-primary">Upload Payments CSV</h2>
            <p className="text-body-sm text-text-secondary">
              Files with card numbers, CVVs, PINs, or OTP columns are rejected automatically.
            </p>
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              required
              className="text-body-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <label className="text-label-sm text-text-secondary">
                Data Source
                <select
                  value={uploadSource}
                  onChange={(e) => setUploadSource(e.target.value)}
                  className="mt-1 w-full rounded bg-surface border border-border-subtle text-body-sm px-2.5 py-1.5"
                >
                  <option value="imported">imported</option>
                  <option value="original">original</option>
                </select>
              </label>
              <label className="inline-flex items-center gap-2 text-body-sm text-text-primary mt-5">
                <input
                  type="checkbox"
                  checked={scoreAfter}
                  onChange={(e) => setScoreAfter(e.target.checked)}
                  className="rounded-sm border-border-subtle text-primary-deep"
                />
                <span>Score after import</span>
              </label>
            </div>
            {uploadBatch && (
              <div className="p-3 rounded bg-card-elevated border border-border-subtle text-body-sm flex flex-col gap-1">
                <div>
                  Batch <strong className="font-mono">{uploadBatch.batch_id}</strong>: <StatusBadge status={uploadBatch.status} />
                </div>
                {uploadBatch.status === 'COMPLETED' && (
                  <div className="text-text-secondary tabular-nums">
                    Accepted: <strong>{uploadBatch.rows_accepted}</strong> · Duplicates:{' '}
                    <strong>{uploadBatch.rows_duplicate}</strong> · Rejected: <strong>{uploadBatch.rows_rejected}</strong>
                  </div>
                )}
                {uploadBatch.errors_file && (
                  <button
                    type="button"
                    onClick={() => downloadImportErrorsCsv(uploadBatch.batch_id)}
                    className="text-left text-on-teal-tint font-label text-label-md hover:underline mt-1"
                  >
                    Download Validation Error CSV →
                  </button>
                )}
              </div>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" disabled={uploadBusy} onClick={() => setUploadOpen(false)} className="px-4 py-2 rounded border border-border-subtle text-label-md">
                Close
              </button>
              <button type="submit" disabled={uploadBusy || !uploadFile} className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md disabled:opacity-50">
                {uploadBusy ? 'Importing…' : 'Start Import'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
