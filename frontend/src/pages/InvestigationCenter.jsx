import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import ConfirmDialog from '../components/ConfirmDialog'
import CopyRef from '../components/CopyRef'
import DataTable from '../components/DataTable'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import IstTime from '../components/IstTime'
import LoadingState from '../components/LoadingState'
import Money from '../components/Money'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import NoteForm from '../components/NoteForm'
import PageHeader from '../components/PageHeader'
import Pagination from '../components/Pagination'
import PlainSummary from '../components/PlainSummary'
import RiskBadge from '../components/RiskBadge'
import StatusBadge from '../components/StatusBadge'
import Term from '../components/Term'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { useDebounce } from '../hooks/useDebounce'
import { usePermissions } from '../hooks/usePermissions'
import { usePolling } from '../hooks/usePolling'
import { investigationService } from '../services/investigationService'
import { PRIORITY_VALUES } from '../utils/constants'
import { formatFriendlyRef, formatFriendlyTime, formatIST } from '../utils/format'
import { ICONS } from '../utils/icons'
import { friendlyAnomalyBand, getEnumLabel } from '../utils/labels'
import { summarizeInvestigations } from '../utils/summaries'

const PRIORITY_BADGE = {
  CRITICAL: 'bg-danger-tint text-on-danger-tint',
  HIGH: 'bg-warning-tint text-on-warning-tint',
  MEDIUM: 'bg-info-tint text-on-info-tint',
  LOW: 'bg-surface text-text-secondary',
}

const PRIORITY_DISPLAY = {
  CRITICAL: 'P1 CRITICAL',
  HIGH: 'P2 HIGH',
  MEDIUM: 'P3 MEDIUM',
  LOW: 'P4 LOW',
}

const SIMPLE_QUEUE_COLS = ['transaction_id', 'risk', 'waiting_since']

function CaseProgressSteps({ activeCase }) {
  const status = activeCase?.status || 'OPEN'
  const assignedDone = Boolean(activeCase?.assigned_analyst_id) || status !== 'OPEN'
  const reviewDone = status !== 'OPEN'
  const decisionDone = ['CONFIRMED_FRAUD', 'FALSE_POSITIVE', 'CLOSED'].includes(status)
  const closedDone = status === 'CLOSED'

  const steps = [
    { key: 'assigned', label: 'Assigned', done: assignedDone },
    { key: 'review', label: 'In review', done: reviewDone },
    { key: 'decision', label: 'Decision', done: decisionDone },
    { key: 'closed', label: 'Closed', done: closedDone },
  ]

  return (
    <ol aria-label="Case progress" className="grid grid-cols-4 gap-2 text-center text-label-sm font-label">
      {steps.map((s, idx) => (
        <li
          key={s.key}
          className={`px-2 py-1.5 rounded border ${
            s.done
              ? 'bg-teal-tint/60 border-primary/40 text-on-teal-tint font-semibold'
              : 'bg-surface border-border-subtle text-text-secondary'
          }`}
        >
          {idx + 1}. {s.label}
        </li>
      ))}
    </ol>
  )
}

export default function InvestigationCenter() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { user } = useAuth()
  const { can } = usePermissions()
  const { addToast } = useToast()
  const { isSimple, isDetailed } = useViewMode()

  const [view, setView] = useState('all_open')
  const [priorityFilter, setPriorityFilter] = useState('')
  const [assigneeFilter, setAssigneeFilter] = useState('')
  const [showMoreFilters, setShowMoreFilters] = useState(false)
  const [searchInput, setSearchInput] = useState('')
  const debouncedSearch = useDebounce(searchInput, 300)
  const [page, setPage] = useState(1)

  const [queueData, setQueueData] = useState({ items: [], page: 1, total: 0, total_pages: 1, open_count: 0 })
  const [queueLoading, setQueueLoading] = useState(true)
  const [queueError, setQueueError] = useState(null)

  const selectedCaseId = searchParams.get('case') || ''
  const [detail, setDetail] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [actionBusy, setActionBusy] = useState(false)

  const [confirmState, setConfirmState] = useState(null)

  const loadQueue = useCallback(
    async (signal) => {
      try {
        const res = await investigationService.listCases(
          {
            view,
            page,
            page_size: isSimple ? 10 : 20,
            ...(priorityFilter ? { priority: priorityFilter } : {}),
            ...(assigneeFilter ? { assignee: assigneeFilter } : {}),
            ...(debouncedSearch ? { search: debouncedSearch } : {}),
          },
          signal,
        )
        setQueueData(res)
        setQueueError(null)
        if (!selectedCaseId && res?.items?.length > 0) {
          const next = new URLSearchParams(searchParams)
          next.set('case', res.items[0].case_id)
          setSearchParams(next, { replace: true })
        }
      } catch (err) {
        if (err.name === 'CanceledError' || err.name === 'AbortError') return
        setQueueError(err)
      } finally {
        setQueueLoading(false)
      }
    },
    [view, page, priorityFilter, assigneeFilter, debouncedSearch, selectedCaseId, searchParams, setSearchParams],
  )

  useEffect(() => {
    setQueueLoading(true)
    const controller = new AbortController()
    loadQueue(controller.signal)
    return () => controller.abort()
  }, [loadQueue])

  usePolling(() => {
    loadQueue()
  }, 30000, true)

  const loadCaseDetail = useCallback(
    async (cid, signal) => {
      if (!cid) {
        setDetail(null)
        return
      }
      setDetailLoading(true)
      try {
        const res = await investigationService.getCaseDetail(cid, signal)
        setDetail(res)
      } catch (err) {
        if (err.name === 'CanceledError' || err.name === 'AbortError') return
        addToast(err.message || `Failed to load ${cid}`, 'error')
      } finally {
        setDetailLoading(false)
      }
    },
    [addToast],
  )

  useEffect(() => {
    const controller = new AbortController()
    loadCaseDetail(selectedCaseId, controller.signal)
    return () => controller.abort()
  }, [selectedCaseId, loadCaseDetail])

  async function runCasePatch(payload, successMsg) {
    if (!detail?.case) return
    setActionBusy(true)
    try {
      await investigationService.updateCase(detail.case.case_id, {
        ...payload,
        expected_updated_at: detail.case.updated_at,
      })
      addToast(successMsg, 'success')
      await Promise.all([loadCaseDetail(detail.case.case_id), loadQueue()])
    } catch (err) {
      if (err.status === 409) {
        addToast(err.message || 'Case was updated by another user — refreshing latest state.', 'warning')
        await Promise.all([loadCaseDetail(detail.case.case_id), loadQueue()])
      } else {
        addToast(err.message || 'Case update failed', 'error')
      }
    } finally {
      setActionBusy(false)
      setConfirmState(null)
    }
  }

  async function handleAddNote(noteText) {
    if (!detail?.case) return
    await investigationService.addCaseNote(detail.case.case_id, noteText)
    addToast('Investigation note recorded', 'success')
    await loadCaseDetail(detail.case.case_id)
  }

  const activeCase = detail?.case
  const canWrite = can('cases:write')
  const canDisposition = can('cases:disposition')
  const isSlaBreached =
    activeCase?.sla_due_at &&
    ['OPEN', 'UNDER_REVIEW'].includes(activeCase.status) &&
    new Date(activeCase.sla_due_at).getTime() < Date.now()

  const columns = [
    {
      key: 'case_id',
      label: 'Case',
      render: (r) => <CopyRef id={r.case_id} />,
    },
    {
      key: 'transaction_id',
      label: isDetailed ? 'Payment ID' : 'Reference',
      render: (r) => <CopyRef id={r.transaction_id} />,
    },
    {
      key: 'risk',
      label: 'Risk',
      render: (r) =>
        isSimple ? (
          <RiskBadge level={r.priority === 'CRITICAL' ? 'CRITICAL' : r.priority === 'HIGH' ? 'HIGH' : 'MEDIUM'} score={r.risk_score} />
        ) : (
          <span className="font-mono text-mono-sm font-semibold tabular-nums">
            {r.risk_score ?? '—'}
          </span>
        ),
    },
    {
      key: 'waiting_since',
      label: 'Waiting since',
      render: (r) => <IstTime value={r.created_at} />,
    },
    {
      key: 'amount',
      label: 'Amount',
      render: (r) => <Money value={r.transaction_amount} />,
    },
    {
      key: 'analyst',
      label: 'Analyst',
      render: (r) => <span className="text-text-primary">{r.assigned_analyst_name || 'Unassigned'}</span>,
    },
    {
      key: 'priority',
      label: 'Priority',
      render: (r) => (
        <span className={`px-2 py-0.5 rounded-sm font-label text-label-sm ${PRIORITY_BADGE[r.priority] || PRIORITY_BADGE.MEDIUM}`}>
          {isDetailed ? PRIORITY_DISPLAY[r.priority] || r.priority : getEnumLabel('PRIORITIES', r.priority)}
        </span>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      render: (r) => <StatusBadge status={r.display_status || r.status} />,
    },
  ]

  const visibleColumns = isSimple ? SIMPLE_QUEUE_COLS : columns.map((c) => c.key)

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Review cases"
        helpKey="cases"
        subtitle="Inspect flagged payments and record whether they are fraud or a false alarm."
      />
      {auth?.user?.role === 'company' && (
        <p className="text-body-sm text-text-secondary">
          Risk checks come from PayGuard's general model, which was trained on demo data. They are warning signs, not proof.
        </p>
      )}

      <PlainSummary
        text={summarizeInvestigations(queueData.open_count)}
        note="Only a human analyst can confirm fraud. Final decisions require a written reason (at least 10 characters)."
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-md items-start">
        <section className="xl:col-span-6 flex flex-col gap-3">
          <div className="bg-card border border-border-subtle rounded-md px-gutter-lg py-4 flex flex-col gap-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-headline text-headline-md text-text-primary">
                Cases Queue ({queueData.open_count ?? 0} Open)
              </h2>
              {isSimple && (
                <button
                  type="button"
                  aria-expanded={showMoreFilters}
                  onClick={() => setShowMoreFilters((v) => !v)}
                  className="px-2.5 py-1 rounded border border-border-subtle bg-surface text-label-sm font-label text-text-secondary hover:text-text-primary"
                >
                  {showMoreFilters ? 'Fewer filters' : 'More filters'}
                </button>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="search"
                value={searchInput}
                onChange={(e) => {
                  setSearchInput(e.target.value)
                  setPage(1)
                }}
                placeholder="Search case or payment…"
                aria-label="Search cases"
                className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-body-sm text-text-primary w-36"
              />
              <select
                aria-label="Filter by status"
                value={view}
                onChange={(e) => {
                  setView(e.target.value)
                  setPage(1)
                }}
                className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
              >
                <option value="all_open">All Open Cases</option>
                <option value="under_review">In Review</option>
                <option value="critical">Critical Priority</option>
                <option value="all">All Cases (incl. Closed)</option>
              </select>
              <select
                aria-label="Filter by assignee"
                value={assigneeFilter}
                onChange={(e) => {
                  setAssigneeFilter(e.target.value)
                  setPage(1)
                }}
                className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
              >
                <option value="">Any assignee</option>
                <option value="me">Assigned to me</option>
                <option value="unassigned">Unassigned</option>
              </select>
              {(isDetailed || showMoreFilters) && (
                <select
                  aria-label="Filter by priority"
                  value={priorityFilter}
                  onChange={(e) => {
                    setPriorityFilter(e.target.value)
                    setPage(1)
                  }}
                  className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
                >
                  <option value="">All priorities</option>
                  {PRIORITY_VALUES.map((p) => (
                    <option key={p} value={p}>{PRIORITY_DISPLAY[p]}</option>
                  ))}
                </select>
              )}
            </div>
          </div>

          {queueError ? (
            <ErrorState error={queueError} onRetry={() => loadQueue()} />
          ) : (
            <DataTable
              columns={columns}
              visibleColumns={visibleColumns}
              rows={queueData.items || []}
              rowKey={(r) => r.case_id}
              selectedRowKey={selectedCaseId}
              loading={queueLoading}
              onRowClick={(r) => {
                const next = new URLSearchParams(searchParams)
                next.set('case', r.case_id)
                setSearchParams(next)
              }}
              emptyTitle="No review cases in this view"
              emptyMessage="Try switching the status filter to All Cases or clearing filters."
            />
          )}

          <Pagination
            page={queueData.page || page}
            totalPages={queueData.total_pages || 1}
            total={queueData.total || 0}
            onPageChange={setPage}
          />
        </section>

        <section className="xl:col-span-6 bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4">
          {detailLoading && !activeCase ? (
            <LoadingState lines={6} />
          ) : !activeCase ? (
            <EmptyState
              title="Select a case from the list"
              message="Choose any row on the left to inspect what happened and record a decision."
            />
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2 px-3 py-2 rounded bg-teal-tint/25 border border-border-subtle text-label-sm font-label text-text-primary">
                <span>1. Look at the payment</span>
                <span aria-hidden="true">→</span>
                <span>2. Read what stood out</span>
                <span aria-hidden="true">→</span>
                <span>3. Decide</span>
              </div>
              <CaseProgressSteps activeCase={activeCase} />

              {/* 1. What happened */}
              <div className="flex items-start justify-between gap-2 pb-3 border-b border-border-subtle">
                <div>
                  <span className="text-label-sm font-label uppercase text-text-secondary block">1. What happened</span>
                  <span className="font-mono text-mono-sm text-on-teal-tint font-medium">
                    {isDetailed
                      ? `${activeCase.case_id} · ${activeCase.transaction_id}`
                      : `${formatFriendlyRef(activeCase.case_id)} · ${formatFriendlyRef(activeCase.transaction_id)}`}
                  </span>
                  <h2 className="font-headline text-headline-md text-text-primary mt-0.5">
                    <Money value={detail.transaction?.transaction_amount} /> · {detail.transaction?.merchant_name || 'Unknown Merchant'}
                  </h2>
                  <p className={`text-label-sm font-label mt-1 ${isSlaBreached ? 'text-on-danger-tint font-semibold' : 'text-text-secondary'}`}>
                    {isDetailed
                      ? `Target review by: ${formatIST(activeCase.sla_due_at)}`
                      : `Review by: ${formatFriendlyTime(activeCase.sla_due_at)}`}{' '}
                    {isSlaBreached ? '(Overdue)' : ''}
                  </p>
                </div>
                <StatusBadge status={activeCase.display_status || activeCase.status} />
              </div>

              {/* 2. Why it was flagged */}
              <div className="p-3.5 rounded bg-purple-tint border border-border-subtle text-body-sm flex flex-col gap-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-label text-label-md text-on-purple-tint">
                    2. Why it was flagged (<Term termKey="riskScore" label="Risk check" />)
                  </span>
                  {detail.model_explanation?.supervised && (
                    <RiskBadge
                      level={detail.model_explanation.supervised.risk_level}
                      score={detail.model_explanation.supervised.risk_score}
                    />
                  )}
                </div>
                {detail.model_explanation?.anomaly && (
                  <p className="text-body-sm text-on-info-tint font-medium">
                    <Term termKey="anomalyScore" label="Unusual behaviour" />:{' '}
                    {isDetailed
                      ? `${Number(detail.model_explanation.anomaly.anomaly_score).toFixed(3)} (${Number(detail.model_explanation.anomaly.anomaly_percentile).toFixed(1)}th percentile)`
                      : `${friendlyAnomalyBand(detail.model_explanation.anomaly.anomaly_score)} (not a fraud chance)`}
                  </p>
                )}
                {detail.model_explanation?.supervised?.top_factors?.length > 0 ? (
                  <div className="mt-1">
                    <span className="font-label text-label-sm text-text-primary block mb-1">
                      <Term termKey="topFactors" label="What stood out" />
                    </span>
                    <ul className="text-text-secondary flex flex-col gap-1">
                      {detail.model_explanation.supervised.top_factors.slice(0, 4).map((f, i) => (
                        <li key={i} className="flex justify-between font-mono text-mono-sm">
                          <span>{f.feature}</span>
                          <span>{f.contribution >= 0 ? `+${Number(f.contribution).toFixed(3)}` : Number(f.contribution).toFixed(3)}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : (
                  <p className="text-text-secondary">{detail.model_explanation?.caution}</p>
                )}
              </div>

              {/* 3. Your decision */}
              <div className="flex flex-col gap-2.5 pt-1 border-t border-border-subtle">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-label text-label-md text-text-primary">3. Your decision</span>
                  {canWrite &&
                    activeCase.assigned_analyst_id !== user?.id &&
                    !['CLOSED', 'CONFIRMED_FRAUD', 'FALSE_POSITIVE'].includes(activeCase.status) && (
                      <button
                        type="button"
                        disabled={actionBusy}
                        onClick={() =>
                          runCasePatch(
                            { assigned_analyst_id: user?.id },
                            'Assigned case to you',
                          )
                        }
                        className="px-2.5 py-1 rounded border border-border-subtle bg-surface text-label-sm font-label text-on-teal-tint hover:border-border-active disabled:opacity-50"
                      >
                        Assign to me
                      </button>
                    )}
                </div>

                <div className="flex flex-wrap gap-2">
                  {activeCase.status === 'OPEN' && canWrite && (
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={() =>
                        runCasePatch(
                          {
                            status: 'UNDER_REVIEW',
                            assigned_analyst_id: activeCase.assigned_analyst_id || user?.id,
                          },
                          'Case moved to In Review',
                        )
                      }
                      className="flex-1 py-2 px-3 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 disabled:opacity-50"
                    >
                      Start Review
                    </button>
                  )}

                  {activeCase.status === 'UNDER_REVIEW' && (
                    <>
                      {canWrite && (
                        <button
                          type="button"
                          disabled={actionBusy}
                          onClick={() => runCasePatch({ status: 'OPEN' }, 'Case released back to queue')}
                          className="px-3 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated disabled:opacity-50"
                        >
                          Release
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={actionBusy || !canDisposition}
                        title={!canDisposition ? 'Only fraud analysts or admins can record decisions' : undefined}
                        onClick={() =>
                          setConfirmState({
                            disposition: 'FALSE_POSITIVE',
                            title: 'Not fraud (false alarm)',
                            message: `Marking ${activeCase.case_id} as not fraud restores the payment's earlier status, records a permanent audit entry, and sets is_fraud=false.`,
                            confirmLabel: 'Not fraud (false alarm)',
                            tone: 'primary',
                          })
                        }
                        className="flex-1 py-2 px-3 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated disabled:opacity-45 disabled:cursor-not-allowed"
                      >
                        Not fraud (false alarm)
                      </button>
                      <button
                        type="button"
                        disabled={actionBusy || !canDisposition}
                        title={!canDisposition ? 'Only fraud analysts or admins can record decisions' : undefined}
                        onClick={() =>
                          setConfirmState({
                            disposition: 'CONFIRMED_FRAUD',
                            title: 'Confirm as fraud',
                            message: `Confirming ${isDetailed ? activeCase.case_id : formatFriendlyRef(activeCase.case_id)} as fraud saves your decision permanently. Proceed only with verified evidence.`,
                            confirmLabel: 'Confirm as fraud',
                            tone: 'danger',
                          })
                        }
                        className="flex-1 py-2 px-3 rounded bg-danger-tint border border-danger/50 text-label-md font-label text-on-danger-tint hover:bg-danger/20 disabled:opacity-45 disabled:cursor-not-allowed"
                      >
                        Confirm as fraud
                      </button>
                    </>
                  )}

                  {['CONFIRMED_FRAUD', 'FALSE_POSITIVE'].includes(activeCase.status) && canDisposition && (
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={() => runCasePatch({ status: 'CLOSED' }, 'Case closed')}
                      className="flex-1 py-2 px-3 rounded bg-primary-deep text-on-primary-deep font-label text-label-md"
                    >
                      Close Case
                    </button>
                  )}

                  {activeCase.status === 'CLOSED' && canDisposition && (
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={() =>
                        setConfirmState({
                          reopen: true,
                          title: 'Reopen closed case',
                          message: `Provide a short reason (min 10 chars) to reopen ${activeCase.case_id} for review.`,
                          confirmLabel: 'Reopen Case',
                          tone: 'primary',
                        })
                      }
                      className="flex-1 py-2 px-3 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated"
                    >
                      Reopen Case
                    </button>
                  )}
                </div>

                {!canDisposition && (
                  <p className="text-label-sm font-label text-text-secondary flex items-center gap-1.5">
                    <ICONS.lock size={14} aria-hidden="true" />
                    <span>Only fraud analysts or admins can record fraud decisions (your view is read-only).</span>
                  </p>
                )}
              </div>

              {/* 4. Notes */}
              <div className="pt-2 border-t border-border-subtle flex flex-col gap-3">
                <div className="flex items-center justify-between">
                  <span className="font-label text-label-md text-text-primary">4. Notes</span>
                  <Link
                    to={`/transactions?txn=${encodeURIComponent(activeCase.transaction_id)}`}
                    className="text-label-sm font-label text-on-teal-tint hover:underline"
                  >
                    Inspect payment
                  </Link>
                </div>
                {(activeCase.notes || []).length === 0 ? (
                  <p className="text-body-sm text-text-secondary">No analyst notes yet.</p>
                ) : (
                  <ul className="max-h-44 overflow-y-auto flex flex-col gap-2 text-body-sm">
                    {activeCase.notes.map((n, idx) => (
                      <li key={n.note_id || idx} className="p-2.5 rounded bg-card-elevated border border-border-subtle">
                        <div className="flex justify-between text-label-sm font-label text-text-secondary mb-0.5">
                          <span>{n.author_name || 'Analyst'} · {n.type}</span>
                          <IstTime value={n.created_at} withSeconds />
                        </div>
                        <p className="text-text-primary">{n.note}</p>
                      </li>
                    ))}
                  </ul>
                )}
                {canWrite && <NoteForm onSubmit={handleAddNote} disabled={actionBusy} />}
              </div>

              <MoreDetails label="Show customer, device & assignment controls" count={4}>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-body-sm">
                  <div className="p-3 rounded bg-card-elevated border border-border-subtle">
                    <span className="text-text-secondary block font-medium">Customer Summary</span>
                    <span className="font-mono text-mono-sm text-text-primary font-medium block mt-0.5">
                      {detail.customer_summary?.customer_id || '—'}
                    </span>
                    <span className="text-text-secondary block mt-1">
                      {detail.customer_summary?.txns_30d ?? 0} txns (30d) · {detail.customer_summary?.prior_failed_30d ?? 0} prior failed
                    </span>
                  </div>
                  <div className="p-3 rounded bg-card-elevated border border-border-subtle">
                    <span className="text-text-secondary block font-medium">Device & Geo Summary</span>
                    <span className="font-mono text-mono-sm text-text-primary font-medium block mt-0.5">
                      {detail.device_summary?.device_id || '—'} ({detail.device_summary?.device_type || '—'})
                    </span>
                    <span className="text-text-secondary block mt-1">
                      {detail.device_summary?.is_new_device ? 'New device · ' : 'Known device · '}
                      {detail.device_summary?.geo_jump_note || detail.device_summary?.state || 'Region unchanged'}
                    </span>
                  </div>
                </div>

                {detail.model_explanation?.supervised && (
                  <p className="text-body-sm text-text-secondary">
                    Model version:{' '}
                    <strong className="font-mono text-text-primary">
                      {detail.model_explanation.supervised.model_name} v{detail.model_explanation.supervised.model_version}
                    </strong>
                  </p>
                )}

                {canWrite && (
                  <div className="grid grid-cols-2 gap-2.5 text-body-sm">
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-text-secondary">Assigned Analyst</span>
                      <select
                        value={activeCase.assigned_analyst_id || ''}
                        disabled={actionBusy}
                        onChange={(e) =>
                          runCasePatch(
                            { assigned_analyst_id: e.target.value || null },
                            'Case assignment updated',
                          )
                        }
                        className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-text-primary"
                      >
                        <option value="">Unassigned</option>
                        {(detail.analysts || []).map((a) => (
                          <option key={a.id} value={a.id}>
                            {a.full_name} ({a.role})
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-text-secondary">Priority</span>
                      <select
                        value={activeCase.priority}
                        disabled={actionBusy}
                        onChange={(e) => runCasePatch({ priority: e.target.value }, 'Priority updated')}
                        className="px-2.5 py-1.5 rounded bg-surface border border-border-subtle text-text-primary"
                      >
                        {PRIORITY_VALUES.map((p) => (
                          <option key={p} value={p}>{PRIORITY_DISPLAY[p]}</option>
                        ))}
                      </select>
                    </label>
                  </div>
                )}
              </MoreDetails>
            </>
          )}
        </section>
      </div>

      {can('fraud:read') && (
        <NextStep
          text="Want to see all flagged alerts or check a specific payment score?"
          actionLabel="Open Suspicious Payments"
          to="/fraud-detection"
        />
      )}

      <ConfirmDialog
        open={Boolean(confirmState)}
        title={confirmState?.title}
        message={confirmState?.message}
        confirmLabel={confirmState?.confirmLabel}
        tone={confirmState?.tone || 'primary'}
        requireReason
        minReasonLength={10}
        reasonLabel="Tell us why, so the team can follow up (min 10 characters)"
        busy={actionBusy}
        onCancel={() => setConfirmState(null)}
        onConfirm={(reason) => {
          if (confirmState?.reopen) {
            runCasePatch({ status: 'UNDER_REVIEW', reason }, 'Case reopened')
          } else {
            runCasePatch({ disposition: confirmState.disposition, reason }, 'Case disposition recorded')
          }
        }}
      />
    </div>
  )
}
