import { useToast } from '../context/ToastContext'
import { ICONS } from '../utils/icons'

export default function ToastContainer() {
  const ctx = useToast()
  if (!ctx?.toasts?.length) return null

  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none"
    >
      {ctx.toasts.map((t) => {
        const cls =
          t.tone === 'danger'
            ? 'bg-danger-tint border-danger text-on-danger-tint'
            : t.tone === 'success'
              ? 'bg-teal-tint border-primary text-on-teal-tint'
              : t.tone === 'warning'
                ? 'bg-warning-tint border-warning text-on-warning-tint'
                : 'bg-card border-border-subtle text-text-primary'
        return (
          <div
            key={t.id}
            role="status"
            className={`pointer-events-auto border rounded-md px-4 py-3 shadow-lg flex items-start justify-between gap-3 ${cls}`}
          >
            <div className="text-body-sm">
              {t.title && <strong className="block font-label text-label-md">{t.title}</strong>}
              <span>{t.message}</span>
            </div>
            <button
              type="button"
              onClick={() => ctx.dismiss(t.id)}
              aria-label="Dismiss notification"
              className="p-0.5 rounded hover:bg-black/5"
            >
              <ICONS.close size={15} aria-hidden="true" />
            </button>
          </div>
        )
      })}
    </div>
  )
}
