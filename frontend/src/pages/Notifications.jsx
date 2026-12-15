import { useCallback, useEffect, useMemo, useState } from 'react'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import LoadingState from '../components/LoadingState'
import NextStep from '../components/NextStep'
import NotificationItem from '../components/NotificationItem'
import PageHeader from '../components/PageHeader'
import Pagination from '../components/Pagination'
import PlainSummary from '../components/PlainSummary'
import { useNotifications } from '../context/NotificationContext'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { notificationService } from '../services/notificationService'
import { NOTIFICATION_CATEGORY_VALUES } from '../utils/constants'
import { formatNumber } from '../utils/format'

const CATEGORY_LABELS = {
  ALL: 'All',
  CRITICAL_FRAUD: 'Critical Fraud',
  FAILURE_SPIKE: 'Failure Spikes',
  ML_MODEL: 'ML Models',
  INVESTIGATION: 'Investigations',
  DATA_IMPORT: 'Data Imports',
  MONITORING: 'Monitoring',
  SYSTEM: 'System',
}

const SIMPLE_TABS = [
  { id: 'NEEDS_ACTION', label: 'Needs action' },
  { id: 'UPDATES', label: 'Updates' },
  { id: 'ALL', label: 'Everything' },
]

const NEEDS_ACTION_CATS = new Set(['CRITICAL_FRAUD', 'FAILURE_SPIKE', 'INVESTIGATION'])
const UPDATES_CATS = new Set(['ML_MODEL', 'DATA_IMPORT', 'MONITORING', 'SYSTEM'])

export default function Notifications() {
  const { refresh: refreshGlobalCount } = useNotifications()
  const { addToast } = useToast()
  const { isSimple } = useViewMode()

  const [category, setCategory] = useState(isSimple ? 'NEEDS_ACTION' : 'ALL')
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [page, setPage] = useState(1)
  const [data, setData] = useState({ items: [], total: 0, total_pages: 1, unread_count: 0, counts_by_category: {} })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const loadNotifications = useCallback(
    async (signal) => {
      setLoading(true)
      setError(null)
      try {
        const isGroupedTab = category === 'ALL' || category === 'NEEDS_ACTION' || category === 'UPDATES'
        const apiCategory = isGroupedTab ? undefined : category
        const res = await notificationService.listNotifications(
          {
            category: apiCategory,
            unread_only: unreadOnly,
            page,
            page_size: isGroupedTab && category !== 'ALL' ? 50 : 20,
          },
          signal,
        )
        setData(res)
      } catch (err) {
        if (err.name === 'CanceledError' || err.name === 'AbortError') return
        setError(err)
      } finally {
        setLoading(false)
      }
    },
    [category, unreadOnly, page],
  )

  useEffect(() => {
    const controller = new AbortController()
    loadNotifications(controller.signal)
    return () => controller.abort()
  }, [loadNotifications])

  async function handleMarkRead(notificationId) {
    try {
      await notificationService.markNotificationRead(notificationId)
      await Promise.all([loadNotifications(), refreshGlobalCount()])
    } catch (err) {
      addToast(err.message || 'Unable to mark notification as read', 'error')
    }
  }

  async function handleMarkAllRead() {
    setBusy(true)
    try {
      const isGroupedTab = category === 'ALL' || category === 'NEEDS_ACTION' || category === 'UPDATES'
      const apiCat = isGroupedTab ? null : category
      await notificationService.markAllNotificationsRead(apiCat)
      addToast('Notifications marked as read', 'success')
      await Promise.all([loadNotifications(), refreshGlobalCount()])
    } catch (err) {
      addToast(err.message || 'Action failed', 'error')
    } finally {
      setBusy(false)
    }
  }

  const counts = data.counts_by_category || {}
  const needsActionCount = ['CRITICAL_FRAUD', 'FAILURE_SPIKE', 'INVESTIGATION'].reduce((s, c) => s + (counts[c] || 0), 0)
  const updatesCount = ['ML_MODEL', 'DATA_IMPORT', 'MONITORING', 'SYSTEM'].reduce((s, c) => s + (counts[c] || 0), 0)

  const displayedItems = useMemo(() => {
    const items = data.items || []
    if (category === 'NEEDS_ACTION') return items.filter((it) => NEEDS_ACTION_CATS.has(it.category))
    if (category === 'UPDATES') return items.filter((it) => UPDATES_CATS.has(it.category))
    return items
  }, [data.items, category])

  const tabsToRender = isSimple
    ? SIMPLE_TABS
    : ['ALL', ...NOTIFICATION_CATEGORY_VALUES].map((cat) => ({ id: cat, label: CATEGORY_LABELS[cat] || cat }))

  return (
    <div className="flex flex-col gap-gutter-lg max-w-5xl">
      <PageHeader
        title="Notifications"
        helpKey="notifications"
        subtitle="Alerts about suspicious payments, failure spikes, model runs, and system notices."
        actions={
          <button
            type="button"
            disabled={busy || (data.unread_count ?? 0) === 0}
            onClick={handleMarkAllRead}
            className="px-3.5 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated disabled:opacity-45"
          >
            Mark all as read
          </button>
        }
      />

      <PlainSummary
        text={
          data.unread_count > 0
            ? `You have ${formatNumber(data.unread_count)} unread notifications. Click any item to jump straight to the matching page.`
            : 'All caught up — no unread notifications right now.'
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Notification categories">
          {tabsToRender.map((tab) => {
            const active = category === tab.id
            const badgeCount =
              tab.id === 'ALL'
                ? data.unread_count
                : tab.id === 'NEEDS_ACTION'
                  ? needsActionCount
                  : tab.id === 'UPDATES'
                    ? updatesCount
                    : counts[tab.id]
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  setCategory(tab.id)
                  setPage(1)
                }}
                className={`px-3 py-1.5 rounded font-label text-label-md transition-colors ${
                  active
                    ? 'bg-primary-deep text-on-primary-deep font-semibold'
                    : 'bg-card border border-border-subtle text-text-secondary hover:text-text-primary'
                }`}
              >
                {tab.label}
                {badgeCount > 0 ? ` (${badgeCount})` : ''}
              </button>
            )
          })}
        </div>

        <label className="inline-flex items-center gap-2 text-body-sm text-text-primary cursor-pointer">
          <input
            type="checkbox"
            checked={unreadOnly}
            onChange={(e) => {
              setUnreadOnly(e.target.checked)
              setPage(1)
            }}
          />
          <span>Unread only</span>
        </label>
      </div>

      {loading && data.items.length === 0 ? (
        <LoadingState lines={5} />
      ) : error ? (
        <ErrorState error={error} onRetry={() => loadNotifications()} />
      ) : displayedItems.length === 0 ? (
        <EmptyState
          title="No notifications in this view"
          message={unreadOnly ? 'All matching notifications have been read.' : 'System alerts and model updates will appear here.'}
        />
      ) : (
        <section className="flex flex-col gap-3">
          {displayedItems.map((item) => (
            <NotificationItem key={item.notification_id} item={item} onMarkRead={handleMarkRead} />
          ))}
        </section>
      )}

      <Pagination
        page={data.page || page}
        totalPages={data.total_pages || 1}
        total={data.total || 0}
        onPageChange={setPage}
      />

      <NextStep
        text="Check Overview or Suspicious Payments to act on any recent alert."
        actionLabel="Go to Overview"
        to="/overview"
      />
    </div>
  )
}
