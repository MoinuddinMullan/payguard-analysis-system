export default function Pagination({ page = 1, pageSize = 25, total = 0, totalPages = 0, onPageChange, onPageSizeChange }) {
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1
  const end = Math.min(total, page * pageSize)

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 bg-card border border-border-subtle rounded-md text-body-sm text-text-secondary">
      <div className="tabular-nums">
        Showing <strong className="text-text-primary">{start}</strong>–<strong className="text-text-primary">{end}</strong> of{' '}
        <strong className="text-text-primary">{total.toLocaleString('en-IN')}</strong>
      </div>
      <div className="flex items-center gap-3">
        {onPageSizeChange && (
          <label className="inline-flex items-center gap-1.5">
            <span>Rows:</span>
            <select
              aria-label="Rows per page"
              value={pageSize}
              onChange={(e) => onPageSizeChange(Number(e.target.value))}
              className="px-2 py-1 rounded bg-surface border border-border-subtle text-body-sm text-text-primary focus:border-border-active focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
            >
              {[10, 25, 50, 100].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </label>
        )}
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            className="px-3 py-1 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary disabled:opacity-45 hover:bg-card-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
          >
            Previous
          </button>
          <span className="px-2 tabular-nums">
            Page {totalPages === 0 ? 0 : page} / {totalPages}
          </span>
          <button
            type="button"
            disabled={totalPages === 0 || page >= totalPages}
            onClick={() => onPageChange(page + 1)}
            className="px-3 py-1 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary disabled:opacity-45 hover:bg-card-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  )
}
