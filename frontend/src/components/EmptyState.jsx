import { useFilters } from '../context/FilterContext'
import { ICONS } from '../utils/icons'

export default function EmptyState({
  title = 'No payments in this period',
  message = 'Try clearing filters or picking a longer time range.',
  showJumpToDataRange = false,
  compact = false,
  action,
}) {
  const filters = useFilters()
  return (
    <div
      className={`bg-card-elevated border border-border-subtle rounded-md flex flex-col items-center justify-center text-center gap-2 ${
        compact ? 'py-8 px-4' : 'py-12 px-6'
      }`}
    >
      <ICONS.info size={24} className="text-text-secondary" aria-hidden="true" />
      <h3 className="font-headline text-headline-sm text-text-primary">{title}</h3>
      <p className="text-body-sm text-text-secondary max-w-md">{message}</p>
      <div className="flex flex-wrap items-center gap-2 mt-1">
        {showJumpToDataRange && filters?.meta?.data_range?.min && (
          <button
            type="button"
            onClick={filters.jumpToDataRange}
            className="px-3 py-1.5 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
          >
            Jump to data range
          </button>
        )}
        {action}
      </div>
    </div>
  )
}
