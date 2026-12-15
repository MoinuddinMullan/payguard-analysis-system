import { useState } from 'react'

export default function NoteForm({ onSubmit, disabled = false, placeholder = 'Add an investigation note (1–2,000 chars)…' }) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    const trimmed = note.trim()
    if (!trimmed) {
      setErr('Please enter a note.')
      return
    }
    if (trimmed.length > 2000) {
      setErr('Note cannot exceed 2,000 characters.')
      return
    }
    setBusy(true)
    setErr('')
    try {
      await onSubmit(trimmed)
      setNote('')
    } catch (error) {
      setErr(error?.message || 'Unable to save note.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-2">
      <textarea
        rows={2}
        value={note}
        disabled={disabled || busy}
        onChange={(e) => {
          setNote(e.target.value)
          setErr('')
        }}
        placeholder={placeholder}
        className="w-full rounded bg-surface border border-border-subtle text-body-sm text-text-primary p-2.5 focus:border-border-active focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
      />
      {err && <span className="text-body-sm text-on-danger-tint" role="alert">{err}</span>}
      <div className="flex justify-end">
        <button
          type="submit"
          disabled={disabled || busy || !note.trim()}
          className="px-3.5 py-1.5 rounded bg-primary-deep text-on-primary-deep font-label text-label-md disabled:opacity-50 hover:opacity-95"
        >
          {busy ? 'Saving…' : 'Add Investigation Note'}
        </button>
      </div>
    </form>
  )
}
