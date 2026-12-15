import { Link } from 'react-router-dom'
import { useViewMode } from '../context/ViewModeContext'
import { formatFriendlyTime, formatIST, formatRelative } from '../utils/format'
import { ICONS } from '../utils/icons'
import { plainTextCleanup } from '../utils/labels'
import StatusBadge from './StatusBadge'

const CAT_ICON = {
  CRITICAL_FRAUD: ICONS.fraud,
  FAILURE_SPIKE: ICONS.warning,
  ML_MODEL: ICONS.mlLab,
  INVESTIGATION: ICONS.investigations,
  DATA_IMPORT: ICONS.upload,
  MONITORING: ICONS.monitoring,
  SYSTEM: ICONS.info,
}

export default function NotificationItem({ item, onMarkRead }) {
  const { isDetailed } = useViewMode()
  const Icon = CAT_ICON[item.category] || ICONS.info
  const unread = !item.is_read
  const title = isDetailed ? item.title : plainTextCleanup(item.title)
  const message = isDetailed ? item.message : plainTextCleanup(item.message)

  return (
    <article
      className={`p-4 rounded-md border flex items-start justify-between gap-4 transition-colors ${
        unread ? 'bg-teal-tint/25 border-primary/40' : 'bg-card border-border-subtle'
      }`}
    >
      <div className="flex items-start gap-3 min-w-0">
        <div className="p-2 rounded bg-surface border border-border-subtle text-primary-deep shrink-0 mt-0.5">
          <Icon size={18} aria-hidden="true" />
        </div>
        <div className="min-w-0 flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            {unread && (
              <>
                <span className="w-2 h-2 rounded-full bg-primary-deep shrink-0" aria-hidden="true" />
                <span className="sr-only">Unread</span>
              </>
            )}
            <h3 className={`text-body-md text-text-primary ${unread ? 'font-semibold' : 'font-medium'}`}>
              {title}
            </h3>
            <StatusBadge status={item.severity} />
          </div>
          <p className="text-body-sm text-text-secondary">{message}</p>
          <div className="flex flex-wrap items-center gap-3 text-label-sm text-text-secondary mt-0.5">
            <span title={isDetailed ? formatIST(item.created_at) : formatFriendlyTime(item.created_at)}>
              {formatRelative(item.created_at)}
            </span>
            {item.deep_link && (
              <Link
                to={item.deep_link}
                onClick={() => unread && onMarkRead?.(item)}
                className="text-on-teal-tint font-semibold hover:underline"
              >
                Open details →
              </Link>
            )}
          </div>
        </div>
      </div>

      {unread && onMarkRead && (
        <button
          type="button"
          onClick={() => onMarkRead(item)}
          className="px-3 py-1 rounded bg-card border border-border-subtle text-label-sm font-label text-text-primary hover:bg-card-elevated shrink-0"
        >
          Mark read
        </button>
      )}
    </article>
  )
}
