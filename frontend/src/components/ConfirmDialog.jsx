import { useEffect, useState } from 'react'
import { ICONS } from '../utils/icons'

export default function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  tone = 'primary',
  requireReason = false,
  minReasonLength = 10,
  reasonLabel = 'Reason (required)',
  reasonPlaceholder = 'Provide clear evidence or operational reason…',
  busy = false,
  onConfirm,
  onCancel,
  children,
}) {
  const [reason, setReason] = useState('')
  const [err, setErr] = useState('')

  useEffect(() => {
    if (open) {
      setReason('')
      setErr('')
    }
  }, [open])

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape' && !busy) onCancel?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, busy, onCancel])

  if (!open) return null

  function handleConfirm(e) {
    e.preventDefault()
    if (requireReason && reason.trim().length < minReasonLength) {
      setErr(`Please enter at least ${minReasonLength} characters.`)
      return
    }
    onConfirm?.(reason.trim())
  }

  const confirmCls =
    tone === 'danger'
      ? 'bg-danger-tint text-on-danger-tint border border-danger hover:bg-danger/30'
      : 'bg-primary-deep text-on-primary-deep hover:opacity-95'

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="fixed inset-0 bg-primary-deep/40" onClick={() => !busy && onCancel?.()} aria-hidden="true" />
      <form
        onSubmit={handleConfirm}
        className="relative z-10 w-full max-w-lg bg-card border border-border-subtle rounded-md shadow-xl p-6 flex flex-col gap-4"
      >
        <div className="flex items-start justify-between gap-3">
          <h2 className="font-headline text-headline-md text-text-primary">{title}</h2>
          <button
            type="button"
            disabled={busy}
            onClick={onCancel}
            aria-label="Close dialog"
            className="p-1.5 rounded text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
          >
            <ICONS.close size={18} aria-hidden="true" />
          </button>
        </div>
        {message && <p className="text-body-md text-text-secondary">{message}</p>}
        {children}
        {requireReason && (
          <label className="flex flex-col gap-1.5">
            <span className="font-label text-label-md text-text-primary">{reasonLabel}</span>
            <textarea
              rows={3}
              value={reason}
              onChange={(e) => {
                setReason(e.target.value)
                setErr('')
              }}
              placeholder={reasonPlaceholder}
              className="w-full rounded bg-surface border border-border-subtle text-body-sm text-text-primary p-2.5 focus:border-border-active focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
            />
            {err && <span className="text-body-sm text-on-danger-tint" role="alert">{err}</span>}
          </label>
        )}
        <div className="flex items-center justify-end gap-2.5 pt-2">
          <button
            type="button"
            disabled={busy}
            onClick={onCancel}
            className="px-4 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated"
          >
            {cancelLabel}
          </button>
          <button
            type="submit"
            disabled={busy}
            className={`px-4 py-2 rounded font-label text-label-md disabled:opacity-50 ${confirmCls}`}
          >
            {busy ? 'Working…' : confirmLabel}
          </button>
        </div>
      </form>
    </div>
  )
}
