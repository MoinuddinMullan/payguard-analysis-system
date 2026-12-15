import { useState } from 'react'
import { ICONS } from '../utils/icons'

export default function ExportButton({ label = 'Export CSV', onExport, disabled = false, variant = 'secondary' }) {
  const [busy, setBusy] = useState(false)

  async function handleClick() {
    if (busy || disabled || !onExport) return
    setBusy(true)
    try {
      await onExport()
    } finally {
      setBusy(false)
    }
  }

  const cls =
    variant === 'primary'
      ? 'bg-primary-deep text-on-primary-deep hover:opacity-95'
      : 'bg-card border border-border-subtle text-text-primary hover:bg-card-elevated'

  return (
    <button
      type="button"
      disabled={disabled || busy}
      onClick={handleClick}
      className={`inline-flex items-center gap-2 px-3.5 py-2 rounded font-label text-label-md transition-colors disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep ${cls}`}
    >
      <ICONS.download size={16} aria-hidden="true" />
      <span>{busy ? 'Exporting…' : label}</span>
    </button>
  )
}
