import { useViewMode } from '../context/ViewModeContext'

export default function ViewModeToggle({ compact = false }) {
  const { mode, setMode } = useViewMode()

  return (
    <div
      role="group"
      aria-label="View mode"
      className={`inline-flex items-center rounded bg-surface border border-border-subtle p-0.5 ${compact ? 'w-full' : ''}`}
    >
      {[
        { id: 'simple', label: 'Simple' },
        { id: 'detailed', label: 'Full details' },
      ].map((opt) => {
        const active = mode === opt.id
        return (
          <button
            key={opt.id}
            type="button"
            aria-pressed={active}
            onClick={() => setMode(opt.id)}
            className={`${compact ? 'flex-1' : ''} px-2.5 py-1 rounded-sm font-label text-label-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep ${
              active
                ? 'bg-primary-deep text-on-primary-deep font-semibold'
                : 'text-text-secondary hover:text-text-primary'
            }`}
          >
            {opt.label}
          </button>
        )
      })}
    </div>
  )
}
