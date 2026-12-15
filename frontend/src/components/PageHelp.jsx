import { useEffect, useRef, useState } from 'react'
import { PAGE_HELP } from '../utils/helpContent'
import { ICONS } from '../utils/icons'
import { openWelcomeGuide } from './WelcomeTour'

export default function PageHelp({ helpKey }) {
  const [open, setOpen] = useState(false)
  const wrapperRef = useRef(null)
  const content = PAGE_HELP[helpKey]

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape') setOpen(false)
    }
    const onClickOutside = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onClickOutside)
    return () => {
      window.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onClickOutside)
    }
  }, [open])

  if (!content) return null

  return (
    <div ref={wrapperRef} className="relative inline-flex items-center">
      <button
        type="button"
        aria-label="Page help"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="w-7 h-7 rounded-full bg-card border border-border-subtle text-text-secondary hover:text-text-primary hover:border-border-active inline-flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
      >
        <ICONS.help size={15} aria-hidden="true" />
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Page guide"
          className="absolute left-0 top-9 z-50 w-80 sm:w-96 bg-card border border-border-subtle rounded-md shadow-xl p-4 flex flex-col gap-3 text-body-sm"
        >
          <div className="flex items-start justify-between gap-2">
            <h3 className="font-headline text-headline-sm text-text-primary">What is this page for?</h3>
            <button
              type="button"
              aria-label="Close help"
              onClick={() => setOpen(false)}
              className="text-text-secondary hover:text-text-primary p-0.5 rounded"
            >
              <ICONS.close size={15} aria-hidden="true" />
            </button>
          </div>
          <p className="text-text-secondary">{content.whatFor}</p>

          <div>
            <h4 className="font-label text-label-md text-text-primary mb-1">What can I do here?</h4>
            <ul className="list-disc pl-4 text-text-secondary flex flex-col gap-1">
              {content.whatCanDo.map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ul>
          </div>

          {content.terms?.length > 0 && (
            <div className="pt-2 border-t border-border-subtle">
              <h4 className="font-label text-label-md text-text-primary mb-1">Words used on this page</h4>
              <dl className="flex flex-col gap-1.5">
                {content.terms.map((t, i) => (
                  <div key={i}>
                    <dt className="font-semibold text-text-primary inline">{t.label}: </dt>
                    <dd className="text-text-secondary inline">{t.meaning}</dd>
                  </div>
                ))}
              </dl>
            </div>
          )}

          <div className="pt-2 border-t border-border-subtle flex justify-end">
            <button
              type="button"
              onClick={() => {
                setOpen(false)
                openWelcomeGuide()
              }}
              className="text-label-sm font-label text-on-teal-tint hover:underline"
            >
              Open welcome guide
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
