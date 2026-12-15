import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ROLE_LABELS } from '../utils/constants'
import { ICONS } from '../utils/icons'

const ROLE_SUMMARIES = {
  admin: {
    canDo: 'Look up any payment, review fraud alerts, run checks, and manage workspace settings and team accounts.',
    cannotDo: 'All tools are unlocked for you. Confirm fraud only when evidence is clear.',
    startTo: '/transactions',
    startLabel: 'Find a payment',
  },
  company: {
    canDo: 'Check this company’s payments, review suspicious activity, add case notes, and make human review decisions.',
    cannotDo: 'Company accounts cannot change global risk settings or train PayGuard’s shared models.',
    startTo: '/overview',
    startLabel: 'Open Home',
  },
}

export function getWelcomeStorageKey(user) {
  const identity = user?.id || user?.email || 'guest'
  return `payguard.welcomeSeen.${identity}`
}

export function openWelcomeGuide() {
  window.dispatchEvent(new CustomEvent('payguard:open-welcome'))
}

export default function WelcomeTour({ inlineOnly = false }) {
  const auth = useAuth()
  const user = auth?.user
  const roleKey = user?.role || 'company'
  const roleName = ROLE_LABELS[roleKey] || 'Member'
  const summary = ROLE_SUMMARIES[roleKey] || ROLE_SUMMARIES.company
  const storageKey = getWelcomeStorageKey(user)

  const [dismissed, setDismissed] = useState(() => {
    try {
      return localStorage.getItem(storageKey) === 'true'
    } catch {
      return false
    }
  })
  const [modalOpen, setModalOpen] = useState(false)

  useEffect(() => {
    try {
      setDismissed(localStorage.getItem(storageKey) === 'true')
    } catch {
      setDismissed(false)
    }
  }, [storageKey])

  useEffect(() => {
    const onDismissed = () => setDismissed(true)
    window.addEventListener('payguard:welcome-dismissed', onDismissed)
    if (inlineOnly) {
      return () => window.removeEventListener('payguard:welcome-dismissed', onDismissed)
    }
    const onOpen = () => setModalOpen(true)
    window.addEventListener('payguard:open-welcome', onOpen)
    return () => {
      window.removeEventListener('payguard:welcome-dismissed', onDismissed)
      window.removeEventListener('payguard:open-welcome', onOpen)
    }
  }, [inlineOnly])

  function handleDismiss() {
    setDismissed(true)
    setModalOpen(false)
    try {
      localStorage.setItem(storageKey, 'true')
    } catch {
      /* ignore storage errors */
    }
    window.dispatchEvent(new CustomEvent('payguard:welcome-dismissed'))
  }

  const showInline = inlineOnly && !dismissed
  const showModal = !inlineOnly && modalOpen
  if (!showInline && !showModal) return null

  const card = (
    <section
      aria-label="Welcome guide"
      data-testid="welcome-tour"
      className="bg-card border border-primary/40 rounded-md p-5 shadow-[0_1px_2px_rgba(36,59,58,0.06)] flex flex-col gap-3"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <span className="font-label text-label-sm uppercase text-on-teal-tint">Welcome to PayGuard</span>
          <h2 className="font-headline text-headline-md text-text-primary">
            Signed in as {user?.full_name || 'Guest'} ({roleName})
          </h2>
        </div>
        <button
          type="button"
          onClick={handleDismiss}
          className="px-3 py-1.5 rounded border border-border-subtle text-label-sm font-label text-text-secondary hover:text-text-primary hover:bg-card-elevated min-h-[36px]"
        >
          {modalOpen ? 'Close' : 'Skip guide'}
        </button>
      </div>

      <ol className="grid grid-cols-1 md:grid-cols-3 gap-3 text-body-sm">
        <li className="p-3 rounded bg-card-elevated border border-border-subtle">
          <strong className="text-text-primary block">1. What you can do</strong>
          <span className="text-text-secondary">{summary.canDo}</span>
        </li>
        <li className="p-3 rounded bg-card-elevated border border-border-subtle">
          <strong className="text-text-primary block">2. What is locked</strong>
          <span className="text-text-secondary">{summary.cannotDo}</span>
        </li>
        <li className="p-3 rounded bg-card-elevated border border-border-subtle flex flex-col justify-between gap-2">
          <div>
            <strong className="text-text-primary block">3. Where to start</strong>
            <span className="text-text-secondary">
              Use Simple view for plain answers, or Full details anytime from the top bar.
            </span>
          </div>
          <Link
            to={summary.startTo}
            onClick={handleDismiss}
            className="inline-flex items-center gap-1 font-label text-label-sm text-on-teal-tint hover:underline"
          >
            <span>Go to {summary.startLabel}</span>
            <ICONS.chevronRight size={14} aria-hidden="true" />
          </Link>
        </li>
      </ol>
    </section>
  )

  if (modalOpen) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Welcome guide">
        <div className="fixed inset-0 bg-primary-deep/40" onClick={() => setModalOpen(false)} aria-hidden="true" />
        <div className="relative z-10 max-w-3xl w-full">{card}</div>
      </div>
    )
  }

  return card
}
