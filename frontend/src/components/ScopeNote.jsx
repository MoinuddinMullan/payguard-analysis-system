import { useViewMode } from '../context/ViewModeContext'
import { formatFriendlyDate, formatIST } from '../utils/format'
import { ENUM_LABELS } from '../utils/labels'

export default function ScopeNote({ scope }) {
  const { isDetailed } = useViewMode()
  if (!scope) return null
  const rawSources = scope.data_sources_present || []
  const sources = isDetailed
    ? rawSources.join(', ') || 'none'
    : rawSources.map((s) => ENUM_LABELS.DATA_SOURCES[s] || s).join(', ') || 'Demo data'
  const filterEntries = Object.entries(scope.filters || {})
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2 rounded bg-card-elevated border border-border-subtle text-body-sm text-text-secondary">
      <div className="flex flex-wrap items-center gap-2">
        <span>
          {isDetailed ? 'Window: ' : 'Dates: '}
          <strong className="text-text-primary">
            {isDetailed ? formatIST(scope.date_from) : formatFriendlyDate(scope.date_from)}
          </strong>{' '}
          –{' '}
          <strong className="text-text-primary">
            {isDetailed ? formatIST(scope.date_to) : formatFriendlyDate(scope.date_to)}
          </strong>
        </span>
        <span aria-hidden="true">·</span>
        <span>
          {isDetailed ? 'Sources: ' : 'Using: '}
          <strong className="text-text-primary">{sources}</strong>
        </span>
        {isDetailed && filterEntries.length > 0 && (
          <>
            <span aria-hidden="true">·</span>
            <span>
              Filters:{' '}
              {filterEntries.map(([k, v]) => `${k}=${Array.isArray(v) ? v.join(',') : v}`).join('; ')}
            </span>
          </>
        )}
      </div>
      {scope.contains_simulated_data && (
        <span className="px-2 py-0.5 rounded-sm bg-warning-tint text-on-warning-tint font-label text-label-sm">
          {isDetailed ? 'Synthetic / Simulated Data' : 'Demo data'}
        </span>
      )}
    </div>
  )
}
