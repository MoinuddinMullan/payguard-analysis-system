export default function Tabs({ tabs = [], activeTab, onChange, vertical = false }) {
  return (
    <div
      role="tablist"
      aria-orientation={vertical ? 'vertical' : 'horizontal'}
      className={
        vertical
          ? 'flex flex-col gap-1'
          : 'flex flex-wrap items-center gap-1.5 border-b border-border-subtle pb-2'
      }
    >
      {tabs.map((tab) => {
        const active = tab.id === activeTab
        return (
          <button
            key={tab.id}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(tab.id)}
            className={`inline-flex items-center justify-between gap-2 px-3.5 py-2 rounded font-label text-label-md transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep ${
              active
                ? 'bg-primary-deep text-on-primary-deep font-semibold'
                : 'text-text-secondary hover:text-text-primary hover:bg-card-elevated'
            }`}
          >
            <span>{tab.label}</span>
            {tab.count !== undefined && (
              <span
                className={`px-1.5 py-0.5 rounded-full text-label-sm tabular-nums ${
                  active ? 'bg-white/20 text-on-primary-deep' : 'bg-surface text-text-secondary'
                }`}
              >
                {tab.count}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}
