import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useFilters } from '../context/FilterContext'
import { useNotificationBadge } from '../context/NotificationContext'
import { useViewMode } from '../context/ViewModeContext'
import { DATE_RANGES } from '../utils/constants'
import { ENUM_LABELS } from '../utils/labels'
import { ICONS } from '../utils/icons'
import ViewModeToggle from './ViewModeToggle'
import { listCompanies } from '../services/companyService'

const ANALYTICS_ROUTES = new Set([
  '/overview',
  '/payment-analytics',
  '/fraud-detection',
  '/fraud',
  '/customers',
  '/merchants',
])

const BREADCRUMB_TITLES = {
  '/overview': 'Home',
  '/transactions': 'Payments',
  '/payment-analytics': 'Why payments fail',
  '/fraud-detection': 'Suspicious payments',
  '/fraud': 'Suspicious payments',
  '/investigations': 'Review cases',
  '/customers': 'Customers',
  '/merchants': 'Merchants',
  '/ml-lab': 'Fraud detection quality',
  '/monitoring': 'Live demo feed',
  '/reports': 'Reports',
  '/notifications': 'Notifications',
  '/settings': 'Settings',
}

export default function Topbar({ onOpenMobile, mobileButtonRef }) {
  const auth = useAuth()
  const filters = useFilters()
  const notif = useNotificationBadge()
  const { isDetailed } = useViewMode()
  const location = useLocation()
  const navigate = useNavigate()
  const [searchText, setSearchText] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const [customOpen, setCustomOpen] = useState(false)
  const [customFrom, setCustomFrom] = useState(filters?.dateFrom || '')
  const [customTo, setCustomTo] = useState(filters?.dateTo || '')
  const [companies, setCompanies] = useState([])
  const [companyScope, setCompanyScope] = useState(localStorage.getItem('payguard_company_scope') || '')

  useEffect(() => {
    if (auth?.user?.role !== 'admin') return
    listCompanies({ page_size: 100 }).then((data) => setCompanies(data.items || [])).catch(() => setCompanies([]))
  }, [auth?.user?.role])

  const pageTitle = BREADCRUMB_TITLES[location.pathname] || 'Workspace'
  const showDateFilter = ANALYTICS_ROUTES.has(location.pathname)
  const simState = auth?.flags?.simulator_state
  const simRunning = Boolean(simState?.running)
  const simRate = (simState?.base_rate_per_min || 60) * (simState?.speed || 1)
  const initials = (auth?.user?.full_name || 'PG')
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('')

  function handleSearchSubmit(e) {
    e.preventDefault()
    const q = searchText.trim()
    if (!q) return
    navigate(`/transactions?search=${encodeURIComponent(q)}`)
  }

  function handleRangeChange(val) {
    if (val === 'custom') {
      setCustomOpen(true)
      return
    }
    setCustomOpen(false)
    filters?.setDateRange(val)
  }

  function applyCustomRange(e) {
    e.preventDefault()
    if (customFrom && customTo) {
      filters?.setDateRange('custom', customFrom, customTo)
      setCustomOpen(false)
    }
  }

  return (
    <header className="h-16 shrink-0 bg-card border-b border-border-subtle z-30 px-4 lg:px-gutter-lg flex items-center justify-between gap-3">
      <div className="flex items-center gap-3 min-w-0">
        <button
          ref={mobileButtonRef}
          type="button"
          onClick={onOpenMobile}
          aria-label="Open navigation"
          className="lg:hidden p-2 rounded bg-surface border border-border-subtle text-text-secondary hover:text-text-primary min-h-[40px] min-w-[40px] flex items-center justify-center"
        >
          <ICONS.menu size={20} aria-hidden="true" />
        </button>
        <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-body-sm truncate">
          <span className="text-text-secondary hidden sm:inline">PayGuard</span>
          <span className="text-text-secondary hidden sm:inline">/</span>
          <span className="font-headline text-headline-sm text-text-primary truncate">{pageTitle}</span>
        </nav>
      </div>

      <div className="flex items-center gap-2.5 sm:gap-3">
        {auth?.user?.role === 'admin' && (
          <select
            aria-label="Company scope"
            value={companyScope}
            onChange={(e) => {
              const value = e.target.value
              setCompanyScope(value)
              if (value) localStorage.setItem('payguard_company_scope', value)
              else localStorage.removeItem('payguard_company_scope')
              window.location.reload()
            }}
            className="hidden sm:block max-w-48 px-3 py-1.5 rounded bg-card border border-border-subtle text-label-md"
          >
            <option value="">Viewing: All companies</option>
            {companies.map((company) => (
              <option key={company.company_id} value={company.company_id}>{company.company_name}</option>
            ))}
          </select>
        )}
        {auth?.can?.('transactions:read') && (
          <form onSubmit={handleSearchSubmit} className="relative hidden md:flex items-center w-56 lg:w-64">
            <ICONS.search size={16} className="text-text-secondary absolute left-3 pointer-events-none" aria-hidden="true" />
            <input
              type="search"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Find a payment or customer…"
              aria-label="Global payment search"
              className="w-full pl-9 pr-3 py-1.5 rounded bg-surface border border-border-subtle text-body-sm text-text-primary placeholder:text-text-secondary focus:border-border-active focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
            />
          </form>
        )}

        {showDateFilter && filters && (
          <div className="relative flex items-center gap-1.5">
            <select
              aria-label="Date range"
              value={filters.range}
              onChange={(e) => handleRangeChange(e.target.value)}
              className="px-3 py-1.5 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary focus:border-border-active focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep cursor-pointer"
            >
              {DATE_RANGES.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            {customOpen && (
              <form
                onSubmit={applyCustomRange}
                className="absolute right-0 top-11 z-40 bg-card border border-border-subtle rounded-md shadow-lg p-3 flex flex-col gap-2 w-64"
              >
                <label className="text-label-sm text-text-secondary">
                  {isDetailed ? 'From (IST)' : 'From date'}
                  <input
                    type="date"
                    value={customFrom}
                    onChange={(e) => setCustomFrom(e.target.value)}
                    required
                    className="mt-1 w-full rounded bg-surface border border-border-subtle text-body-sm px-2 py-1"
                  />
                </label>
                <label className="text-label-sm text-text-secondary">
                  {isDetailed ? 'To (IST)' : 'To date'}
                  <input
                    type="date"
                    value={customTo}
                    onChange={(e) => setCustomTo(e.target.value)}
                    required
                    className="mt-1 w-full rounded bg-surface border border-border-subtle text-body-sm px-2 py-1"
                  />
                </label>
                <div className="flex justify-end gap-2 pt-1">
                  <button type="button" onClick={() => setCustomOpen(false)} className="px-2.5 py-1 text-label-sm text-text-secondary">
                    Cancel
                  </button>
                  <button type="submit" className="px-3 py-1 rounded bg-primary-deep text-on-primary-deep text-label-sm font-label">
                    Apply
                  </button>
                </div>
              </form>
            )}
          </div>
        )}

        <div className="hidden sm:block">
          <ViewModeToggle />
        </div>

        {auth?.can?.('monitoring:read') && (
          <Link
            to="/monitoring"
            className={`hidden xl:inline-flex items-center gap-2 px-3 py-1 rounded font-label text-label-sm tabular-nums ${
              simRunning ? 'bg-teal-tint text-on-teal-tint' : 'bg-surface text-text-secondary border border-border-subtle'
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${simRunning ? 'bg-primary animate-pulse' : 'bg-text-muted'}`} />
            <span>
              {isDetailed
                ? simRunning
                  ? `SIMULATED · ${simRate}/min`
                  : 'PAUSED'
                : simRunning
                  ? `Demo live · ${simRate}/min`
                  : 'Demo paused'}
            </span>
          </Link>
        )}

        <Link
          to="/notifications"
          className="relative p-2 rounded bg-surface border border-border-subtle text-text-secondary hover:text-text-primary hover:border-border-active min-h-[40px] min-w-[40px] flex items-center justify-center"
        >
          <span className="sr-only">Notifications</span>
          <ICONS.notifications size={19} aria-hidden="true" />
          {(notif?.unreadCount || 0) > 0 && (
            <>
              <span className="absolute -top-1 -right-1 min-w-4 h-4 px-1 rounded-full bg-primary-deep text-on-primary-deep font-label text-label-sm flex items-center justify-center tabular-nums">
                {notif.unreadCount > 99 ? '99+' : notif.unreadCount}
              </span>
              <span className="sr-only">unread</span>
            </>
          )}
        </Link>

        <div className="relative pl-2.5 border-l border-border-subtle">
          <button
            type="button"
            onClick={() => setMenuOpen((o) => !o)}
            aria-expanded={menuOpen}
            className="flex items-center gap-2.5 rounded px-1.5 py-1 hover:bg-card-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
          >
            <div className="w-8 h-8 rounded-full bg-teal-tint border border-primary/40 flex items-center justify-center font-label text-label-md text-on-teal-tint">
              {initials}
            </div>
            <div className="hidden sm:block text-left leading-tight">
              <span className="font-label text-label-md text-text-primary block">{auth?.user?.full_name}</span>
              <span className="text-label-sm font-label text-text-secondary block">
                {ENUM_LABELS.ROLES[auth?.user?.role] || auth?.user?.role}
              </span>
            </div>
          </button>

          {menuOpen && (
            <div className="absolute right-0 top-12 w-52 bg-card border border-border-subtle rounded-md shadow-lg py-1 z-40">
              <div className="sm:hidden px-3 py-2 border-b border-border-subtle">
                <span className="text-label-sm font-label text-text-secondary block mb-1">View mode</span>
                <ViewModeToggle compact />
              </div>
              <Link
                to="/settings?tab=profile"
                onClick={() => setMenuOpen(false)}
                className="block px-4 py-2 text-body-sm text-text-primary hover:bg-card-elevated"
              >
                My Profile
              </Link>
              <Link
                to="/settings?tab=security"
                onClick={() => setMenuOpen(false)}
                className="block px-4 py-2 text-body-sm text-text-primary hover:bg-card-elevated"
              >
                Account Security
              </Link>
              <button
                type="button"
                onClick={async () => {
                  setMenuOpen(false)
                  await auth?.logout()
                  navigate('/login', { replace: true })
                }}
                className="w-full text-left px-4 py-2 text-body-sm text-on-danger-tint hover:bg-danger-tint/40"
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
