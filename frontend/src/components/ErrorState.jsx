import { ICONS } from '../utils/icons'

export default function ErrorState({ error, onRetry, compact = false }) {
  const msg =
    error?.code === 'NETWORK_ERROR'
      ? 'Could not reach the server. Check that PayGuard is running and try again.'
      : error?.message || 'Could not load this section right now. Please try again.'

  return (
    <div
      role="alert"
      className={`bg-danger-tint/60 border border-danger rounded-md flex flex-col gap-2 ${
        compact ? 'p-4' : 'p-6'
      }`}
    >
      <div className="flex items-center gap-2 text-on-danger-tint font-label text-label-lg">
        <ICONS.error size={18} aria-hidden="true" />
        <span>Something could not load</span>
      </div>
      <p className="text-body-sm text-on-danger-tint">{msg}</p>
      <div className="flex flex-wrap items-center gap-3">
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
          >
            <ICONS.refresh size={14} aria-hidden="true" />
            <span>Try again</span>
          </button>
        )}
        {error?.requestId && (
          <span className="font-mono text-[11px] text-on-danger-tint/70">Details: {error.requestId}</span>
        )}
      </div>
    </div>
  )
}
