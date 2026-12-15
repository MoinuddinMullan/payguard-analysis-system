import ErrorState from './ErrorState'
import EmptyState from './EmptyState'
import LoadingState from './LoadingState'
import Term from './Term'

export default function ChartCard({
  title,
  termKey,
  subtitle,
  howToRead,
  badge,
  actions,
  loading = false,
  error = null,
  empty = false,
  emptyMessage = 'No chart data for the selected filters.',
  onRetry,
  ariaSummary,
  children,
  className = '',
}) {
  return (
    <section
      data-chart="true"
      aria-label={title}
      className={`bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4 ${className}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="font-headline text-headline-md text-text-primary">
              {termKey ? <Term termKey={termKey} label={title} /> : title}
            </h2>
            {badge && (
              <span className="px-2 py-0.5 rounded-sm bg-purple-tint text-on-purple-tint font-label text-label-sm uppercase">
                {badge}
              </span>
            )}
          </div>
          {subtitle && <p className="text-body-sm text-text-secondary mt-0.5">{subtitle}</p>}
        </div>
        {actions && <div className="flex items-center gap-2">{actions}</div>}
      </div>

      {ariaSummary && <p className="sr-only">{ariaSummary}</p>}

      {loading ? (
        <LoadingState lines={4} />
      ) : error ? (
        <ErrorState error={error} onRetry={onRetry} compact />
      ) : empty ? (
        <EmptyState message={emptyMessage} compact />
      ) : (
        <div className="w-full min-w-0">{children}</div>
      )}
      {howToRead && !loading && !error && !empty && (
        <p className="text-label-sm text-text-secondary border-t border-border-subtle pt-2">
          <strong className="font-label text-text-primary">How to read this:</strong> {howToRead}
        </p>
      )}
    </section>
  )
}
