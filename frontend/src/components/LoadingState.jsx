export default function LoadingState({ lines = 4, label = 'Loading PayGuard telemetry…', compact = false }) {
  const fullPage = !compact && lines >= 5

  return (
    <div role="status" aria-live="polite" aria-label={label} className="flex flex-col gap-5 py-2 w-full">
      <div className="bg-card border border-border-subtle rounded-md px-5 py-4 shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex items-center justify-between gap-4 overflow-hidden relative">
        <div className="flex items-center gap-3.5">
          <div className="relative w-10 h-10 flex items-center justify-center shrink-0">
            <span className="pg-radar-ring absolute inset-0 rounded-full border-2 border-primary/50" aria-hidden="true" />
            <div className="w-9 h-9 rounded-md bg-sidebar flex items-center justify-center relative z-10 shadow-sm">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M12 2.5L4.5 5.8V11.6C4.5 16.6 7.7 21.1 12 22.5C16.3 21.1 19.5 16.6 19.5 11.6V5.8L12 2.5Z"
                  stroke="#FFFFFF"
                  strokeWidth="1.8"
                  strokeLinejoin="round"
                />
                <path
                  d="M8.5 12.2L10.8 14.5L15.6 9.6"
                  stroke="#78A69A"
                  strokeWidth="2.1"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </div>
          </div>
          <div>
            <span className="font-headline text-headline-sm text-text-primary block">{label}</span>
            <span className="text-label-sm font-label text-text-secondary block">
              Aggregating IST metrics &amp; ML risk signals…
            </span>
          </div>
        </div>
        <div className="hidden sm:block w-44 h-1.5 rounded-full bg-surface overflow-hidden">
          <div className="pg-sweep-bar h-full w-2/5 rounded-full bg-primary-deep" />
        </div>
        <div className="sm:hidden w-full h-1 bg-surface absolute bottom-0 left-0 overflow-hidden">
          <div className="pg-sweep-bar h-full w-2/5 bg-primary-deep" />
        </div>
      </div>

      {fullPage ? (
        <div className="flex flex-col gap-gutter-md" aria-hidden="true">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="bg-card border border-border-subtle rounded-md p-5 flex flex-col gap-3">
                <div className="pg-shimmer h-3.5 rounded w-28" />
                <div className="pg-shimmer h-7 rounded w-36" />
                <div className="pg-shimmer h-3 rounded w-24" />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
            <div className="lg:col-span-7 bg-card border border-border-subtle rounded-md p-5 flex flex-col gap-3">
              <div className="pg-shimmer h-4 rounded w-48" />
              <div className="pg-shimmer h-44 rounded w-full" />
            </div>
            <div className="lg:col-span-5 bg-card border border-border-subtle rounded-md p-5 flex flex-col gap-3">
              <div className="pg-shimmer h-4 rounded w-40" />
              <div className="pg-shimmer h-44 rounded w-full" />
            </div>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-2.5" aria-hidden="true">
          {Array.from({ length: lines }).map((_, idx) => (
            <div
              key={idx}
              className="pg-shimmer h-4 rounded"
              style={{ width: `${Math.max(48, 100 - idx * 12)}%` }}
            />
          ))}
        </div>
      )}
    </div>
  )
}
