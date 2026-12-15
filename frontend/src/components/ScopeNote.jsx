import { formatIST } from '../utils/format'

export default function ScopeNote({ scope }) {
  if (!scope) return null
  const sources = (scope.data_sources_present || []).join(', ') || 'none'
  const filterEntries = Object.entries(scope.filters || {})
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2 rounded bg-card-elevated border border-border-subtle text-body-sm text-text-secondary">
      <div className="flex flex-wrap items-center gap-2">
        <span>
          Window: <strong className="text-text-primary">{formatIST(scope.date_from)}</strong> –{' '}
          <strong className="text-text-primary">{formatIST(scope.date_to)}</strong>
        </span>
        <span aria-hidden="true">·</span>
        <span>
          Sources: <strong className="text-text-primary">{sources}</strong>
        </span>
        {filterEntries.length > 0 && (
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
          Synthetic / Simulated Data
        </span>
      )}
    </div>
  )
}
