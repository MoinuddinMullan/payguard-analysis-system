import { useId, useState } from 'react'
import { useViewMode } from '../context/ViewModeContext'
import { ICONS } from '../utils/icons'

export default function MoreDetails({
  count,
  label = 'Show more details',
  collapseLabel = 'Hide extra details',
  children,
}) {
  const { isDetailed } = useViewMode()
  const [openSimple, setOpenSimple] = useState(false)
  const panelId = useId()

  if (isDetailed) {
    return (
      <div data-testid="more-details-content" className="flex flex-col gap-gutter-md">
        {children}
      </div>
    )
  }

  const expanded = openSimple

  return (
    <section className="flex flex-col gap-gutter-md">
      <div className="flex items-center justify-between border-t border-border-subtle pt-3">
        <button
          type="button"
          aria-expanded={expanded}
          aria-controls={panelId}
          onClick={() => setOpenSimple((v) => !v)}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded bg-card border border-border-subtle font-label text-label-md text-text-primary hover:border-border-active hover:bg-card-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
        >
          {expanded ? (
            <ICONS.chevronDown size={16} aria-hidden="true" />
          ) : (
            <ICONS.chevronRight size={16} aria-hidden="true" />
          )}
          <span>{expanded ? collapseLabel : label}</span>
          {!expanded && count !== undefined && (
            <span className="px-2 py-0.5 rounded-full bg-surface text-text-secondary text-label-sm tabular-nums">
              {count}
            </span>
          )}
        </button>
      </div>
      {expanded && (
        <div id={panelId} data-testid="more-details-content" className="flex flex-col gap-gutter-md">
          {children}
        </div>
      )}
    </section>
  )
}
