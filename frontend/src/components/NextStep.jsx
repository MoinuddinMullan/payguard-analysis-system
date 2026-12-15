import { Link } from 'react-router-dom'
import { ICONS } from '../utils/icons'

export default function NextStep({ text, actionLabel, to, onClick }) {
  if (!text) return null
  return (
    <aside
      aria-label="Suggested next step"
      data-testid="next-step"
      className="bg-card-elevated border border-border-subtle rounded-md px-4 py-3 flex flex-wrap items-center justify-between gap-3"
    >
      <div className="flex items-center gap-2.5 text-body-sm">
        <span className="px-2 py-0.5 rounded-sm bg-teal-tint text-on-teal-tint font-label text-label-sm">
          Next step
        </span>
        <span className="text-text-primary">{text}</span>
      </div>
      {to ? (
        <Link
          to={to}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95"
        >
          <span>{actionLabel}</span>
          <ICONS.chevronRight size={15} aria-hidden="true" />
        </Link>
      ) : onClick ? (
        <button
          type="button"
          onClick={onClick}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95"
        >
          <span>{actionLabel}</span>
          <ICONS.chevronRight size={15} aria-hidden="true" />
        </button>
      ) : null}
    </aside>
  )
}
