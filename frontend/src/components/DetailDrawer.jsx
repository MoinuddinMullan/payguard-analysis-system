import { useEffect, useRef } from 'react'
import { ICONS } from '../utils/icons'

export default function DetailDrawer({ open, title, subtitle, onClose, children, footer }) {
  const closeBtnRef = useRef(null)
  const prevFocusRef = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    prevFocusRef.current = document.activeElement
    closeBtnRef.current?.focus()
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      prevFocusRef.current?.focus?.()
    }
  }, [open, onClose])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={title}>
      <div className="fixed inset-0 bg-primary-deep/35" onClick={onClose} aria-hidden="true" />
      <aside className="relative z-10 w-full max-w-xl bg-card border-l border-border-subtle shadow-xl flex flex-col h-full overflow-hidden">
        <header className="px-6 py-4 border-b border-border-subtle flex items-start justify-between gap-4 bg-card-elevated">
          <div className="min-w-0">
            <h2 className="font-headline text-headline-md text-text-primary truncate">{title}</h2>
            {subtitle && <p className="text-body-sm text-text-secondary mt-0.5 truncate">{subtitle}</p>}
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            aria-label="Close detail drawer"
            onClick={onClose}
            className="p-2 rounded bg-card border border-border-subtle text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
          >
            <ICONS.close size={18} aria-hidden="true" />
          </button>
        </header>
        <div className="flex-1 overflow-y-auto p-6 flex flex-col gap-5">{children}</div>
        {footer && <footer className="px-6 py-4 border-t border-border-subtle bg-card-elevated">{footer}</footer>}
      </aside>
    </div>
  )
}
