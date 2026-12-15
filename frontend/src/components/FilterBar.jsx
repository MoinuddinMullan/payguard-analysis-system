export default function FilterBar({ children, onReset, footerLeft }) {
  return (
    <section
      aria-label="Filters"
      className="bg-card border border-border-subtle rounded-md p-4 shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3"
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6 gap-3">{children}</div>
      {(footerLeft || onReset) && (
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2.5 border-t border-border-subtle">
          <div className="flex flex-wrap items-center gap-2">{footerLeft}</div>
          {onReset && (
            <button
              type="button"
              onClick={onReset}
              className="text-label-md font-label text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep rounded px-2 py-1"
            >
              Reset Filters
            </button>
          )}
        </div>
      )}
    </section>
  )
}
