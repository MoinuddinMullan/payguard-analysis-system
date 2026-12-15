import EmptyState from './EmptyState'

export default function DataTable({
  columns,
  rows = [],
  rowKey = (r, idx) => r.id || r.transaction_id || r.case_id || r.merchant_id || r.customer_id || idx,
  sortField,
  sortDir,
  onSort,
  onRowClick,
  selectedRowKey,
  visibleColumns,
  loading = false,
  emptyTitle = 'No matching records',
  emptyMessage = 'Try adjusting your filters or date range.',
  showJumpToDataRange = false,
}) {
  const cols = visibleColumns
    ? columns.filter((c) => visibleColumns.includes(c.key))
    : columns

  if (!loading && rows.length === 0) {
    return (
      <EmptyState
        title={emptyTitle}
        message={emptyMessage}
        showJumpToDataRange={showJumpToDataRange}
      />
    )
  }

  return (
    <div className="bg-card border border-border-subtle rounded-md shadow-[0_1px_2px_rgba(36,59,58,0.04)] overflow-hidden">
      <div tabIndex={0} className="overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep">
        <table className="w-full text-left border-collapse">
          <thead className="bg-card-elevated border-b border-border-subtle">
            <tr>
              {cols.map((col) => {
                const isSorted = sortField && sortField === col.sortKey
                const ariaSort = col.sortable
                  ? isSorted
                    ? sortDir === 'asc'
                      ? 'ascending'
                      : 'descending'
                    : 'none'
                  : undefined
                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={ariaSort}
                    className={`px-3.5 py-3 font-label text-label-sm text-text-secondary uppercase whitespace-nowrap ${
                      col.align === 'right' ? 'text-right' : ''
                    }`}
                  >
                    {col.sortable && onSort ? (
                      <button
                        type="button"
                        onClick={() => onSort(col.sortKey || col.key)}
                        className="inline-flex items-center gap-1 hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep rounded"
                      >
                        <span>{col.label}</span>
                        {isSorted && <span aria-hidden="true">{sortDir === 'asc' ? '▲' : '▼'}</span>}
                      </button>
                    ) : (
                      col.label
                    )}
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle text-body-sm">
            {loading
              ? Array.from({ length: 6 }).map((_, rIdx) => (
                  <tr key={rIdx}>
                    {cols.map((c) => (
                      <td key={c.key} className="px-3.5 py-3.5">
                        <div className="pg-shimmer h-4 rounded w-20" />
                      </td>
                    ))}
                  </tr>
                ))
              : rows.map((row, idx) => {
                  const key = rowKey(row, idx)
                  const selected = selectedRowKey !== undefined && selectedRowKey === key
                  return (
                    <tr
                      key={key}
                      onClick={onRowClick ? () => onRowClick(row) : undefined}
                      className={`${
                        selected
                          ? 'bg-teal-tint/40 border-l-2 border-primary-deep'
                          : 'hover:bg-card-elevated'
                      } ${onRowClick ? 'cursor-pointer' : ''} transition-colors duration-state-change`}
                    >
                      {cols.map((col) => (
                        <td
                          key={col.key}
                          className={`px-3.5 py-3 ${col.align === 'right' ? 'text-right' : ''} ${col.cellClass || ''}`}
                        >
                          {col.render ? col.render(row) : (row[col.key] ?? '—')}
                        </td>
                      ))}
                    </tr>
                  )
                })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
