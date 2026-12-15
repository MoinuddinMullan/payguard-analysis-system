import { useEffect, useRef, useState } from 'react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ICONS } from '../utils/icons'
import DemoBadge from './DemoBadge'

const MORE_TOOLS_KEY = 'payguard.moreToolsOpen'

function loadMoreToolsOpen() {
  try {
    return localStorage.getItem(MORE_TOOLS_KEY) === 'true'
  } catch {
    return false
  }
}

export const NAV_GROUPS = [
  {
    id: 'everyday',
    label: 'Everyday',
    items: [
      { path: '/overview', label: 'Home', Icon: ICONS.overview, permission: 'analytics:read' },
      { path: '/companies', label: 'Companies', Icon: ICONS.customers, permission: 'companies:manage', roles: ['admin'] },
      { path: '/my-data', label: 'My data', Icon: ICONS.transactions, permission: 'transactions:import', roles: ['company'] },
      { path: '/history', label: 'Monthly history', Icon: ICONS.reports, permission: 'analytics:read', roles: ['company', 'admin'] },
      { path: '/transactions', label: 'Payments', Icon: ICONS.transactions, permission: 'transactions:read' },
      { path: '/payment-analytics', label: 'Why payments fail', Icon: ICONS.paymentAnalytics, permission: 'analytics:read' },
      { path: '/fraud-detection', label: 'Suspicious payments', Icon: ICONS.fraud, permission: 'fraud:read' },
      { path: '/investigations', label: 'Review cases', Icon: ICONS.investigations, permission: 'cases:read' },
      { path: '/reports', label: 'Reports', Icon: ICONS.reports, permission: 'reports:read' },
    ],
  },
  {
    id: 'more_tools',
    label: 'More tools',
    collapsible: true,
    items: [
      { path: '/customers', label: 'Customers', Icon: ICONS.customers, permission: 'customers:read' },
      { path: '/merchants', label: 'Merchants', Icon: ICONS.merchants, permission: 'analytics:read' },
      { path: '/monitoring', label: 'Live demo feed', Icon: ICONS.monitoring, permission: 'monitoring:read' },
      { path: '/ml-lab', label: 'Fraud detection quality', badge: 'Advanced', Icon: ICONS.mlLab, permission: 'models:read' },
      { path: '/notifications', label: 'Notifications', Icon: ICONS.notifications, permission: 'notifications:own' },
      { path: '/settings', label: 'Settings', Icon: ICONS.settings, permission: 'authenticated' },
    ],
  },
]

export const NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items)

export default function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  returnFocusRef,
}) {
  const auth = useAuth()
  const mobileDrawerRef = useRef(null)
  const wasMobileOpen = useRef(false)
  const [moreToolsOpen, setMoreToolsOpen] = useState(loadMoreToolsOpen)

  function toggleMoreTools() {
    setMoreToolsOpen((prev) => {
      const next = !prev
      try {
        localStorage.setItem(MORE_TOOLS_KEY, String(next))
      } catch {
        /* ignore */
      }
      return next
    })
  }

  const visibleGroups = NAV_GROUPS.map((g) => ({
    ...g,
    items: g.items.filter((item) =>
      (!item.roles || item.roles.includes(auth?.user?.role)) &&
      (item.permission === 'authenticated' || auth?.can?.(item.permission)),
    ),
  })).filter((g) => g.items.length > 0)

  const containsSimulated = auth?.flags?.contains_simulated_data ?? true

  useEffect(() => {
    if (mobileOpen) {
      wasMobileOpen.current = true
      const drawer = mobileDrawerRef.current
      const focusable = drawer?.querySelectorAll(
        'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])',
      )
      focusable?.[0]?.focus()

      const onKeyDown = (e) => {
        if (e.key === 'Escape') {
          onCloseMobile?.()
          return
        }
        if (e.key === 'Tab' && focusable && focusable.length > 0) {
          const first = focusable[0]
          const last = focusable[focusable.length - 1]
          if (e.shiftKey && document.activeElement === first) {
            e.preventDefault()
            last.focus()
          } else if (!e.shiftKey && document.activeElement === last) {
            e.preventDefault()
            first.focus()
          }
        }
      }
      window.addEventListener('keydown', onKeyDown)
      return () => window.removeEventListener('keydown', onKeyDown)
    } else if (wasMobileOpen.current) {
      wasMobileOpen.current = false
      returnFocusRef?.current?.focus?.()
    }
    return undefined
  }, [mobileOpen, onCloseMobile, returnFocusRef])

  const renderSidebarContent = (isMobile = false) => (
    <div className="flex flex-col h-full min-h-0">
      <div className="h-16 px-4 flex items-center justify-between border-b border-white/10 shrink-0">
        <NavLink to="/overview" onClick={onCloseMobile} className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded bg-white/10 border border-white/15 flex items-center justify-center shrink-0">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M12 2.5L4.5 5.8V11.6C4.5 16.6 7.7 21.1 12 22.5C16.3 21.1 19.5 16.6 19.5 11.6V5.8L12 2.5Z"
                stroke="#FFFFFF"
                strokeWidth="1.7"
                strokeLinejoin="round"
              />
              <path
                d="M8.5 12.2L10.8 14.5L15.6 9.6"
                stroke="#78A69A"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
          {(!collapsed || isMobile) && (
            <div className="truncate">
              <span className="font-headline text-headline-sm text-on-primary-deep block leading-none">PayGuard</span>
              <span className="font-label text-label-sm text-on-sidebar block mt-0.5">Payment Intelligence</span>
            </div>
          )}
        </NavLink>
        {isMobile ? (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation"
            className="p-2 rounded text-on-sidebar hover:text-on-primary-deep hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary min-h-[40px] min-w-[40px] flex items-center justify-center"
          >
            <ICONS.close size={18} aria-hidden="true" />
          </button>
        ) : (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden lg:inline-flex p-1.5 rounded text-on-sidebar hover:text-on-primary-deep hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            {collapsed ? <ICONS.collapseRight size={18} aria-hidden="true" /> : <ICONS.collapseLeft size={18} aria-hidden="true" />}
          </button>
        )}
      </div>

      <nav
        className="flex-1 min-h-0 py-3 px-2.5 flex flex-col gap-3 overflow-y-auto overscroll-contain"
        aria-label="Primary navigation"
      >
        {visibleGroups.map((group) => {
          const groupExpanded = !group.collapsible || moreToolsOpen || (collapsed && !isMobile)
          return (
            <div key={group.id} className="flex flex-col gap-0.5">
              {(!collapsed || isMobile) &&
                (group.collapsible ? (
                  <button
                    type="button"
                    data-testid="more-tools-toggle"
                    aria-expanded={moreToolsOpen}
                    onClick={toggleMoreTools}
                    className="flex items-center justify-between px-3 pt-2 pb-1 text-[11px] font-label uppercase tracking-wider text-on-sidebar hover:text-on-primary-deep rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                  >
                    <span>{group.label}</span>
                    {moreToolsOpen ? (
                      <ICONS.chevronDown size={14} aria-hidden="true" />
                    ) : (
                      <ICONS.chevronRight size={14} aria-hidden="true" />
                    )}
                  </button>
                ) : (
                  <span className="px-3 pt-1 pb-1 text-[11px] font-label uppercase tracking-wider text-on-sidebar">
                    {group.label}
                  </span>
                ))}
              {groupExpanded &&
                group.items.map((item) => {
                  const Icon = item.Icon
                  return (
                    <NavLink
                      key={item.path}
                      to={item.path}
                      title={item.label}
                      onClick={onCloseMobile}
                      className={({ isActive }) =>
                        `flex items-center justify-between gap-2 px-3 py-2 rounded transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                          isActive
                            ? 'bg-white/10 text-on-primary-deep border-l-2 border-primary font-semibold'
                            : 'text-on-sidebar hover:text-on-primary-deep hover:bg-white/10'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <span className="flex items-center gap-3 min-w-0">
                            <Icon
                              size={18}
                              className={`shrink-0 ${isActive ? 'text-primary' : ''}`}
                              aria-hidden="true"
                            />
                            {(!collapsed || isMobile) && (
                              <span className="font-label text-label-md truncate">{item.label}</span>
                            )}
                          </span>
                          {(!collapsed || isMobile) && item.badge && (
                            <span className="px-1.5 py-0.5 rounded-sm bg-white/10 text-on-sidebar text-[10px] font-label shrink-0">
                              {item.badge}
                            </span>
                          )}
                        </>
                      )}
                    </NavLink>
                  )
                })}
            </div>
          )
        })}
      </nav>

      <div className="p-3 border-t border-white/10 shrink-0">
        {collapsed && !isMobile ? (
          <div className="flex justify-center" title="Demo Environment · INR">
            <span className="w-2.5 h-2.5 rounded-full bg-primary" />
          </div>
        ) : (
          <DemoBadge containsSimulated={containsSimulated} />
        )}
      </div>
    </div>
  )

  return (
    <>
      <aside
        data-testid="desktop-sidebar"
        className={`hidden lg:flex flex-col shrink-0 bg-sidebar text-on-primary-deep h-screen h-dvh transition-[width] duration-surface-enter ${
          collapsed ? 'w-[68px]' : 'w-[250px]'
        }`}
      >
        {renderSidebarContent(false)}
      </aside>

      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden flex"
          role="dialog"
          aria-modal="true"
          aria-label="Navigation menu"
        >
          <div className="fixed inset-0 bg-primary-deep/40" onClick={onCloseMobile} aria-hidden="true" />
          <aside
            ref={mobileDrawerRef}
            data-testid="mobile-sidebar"
            className="relative z-10 w-[260px] bg-sidebar text-on-primary-deep h-full shadow-xl flex flex-col"
          >
            {renderSidebarContent(true)}
          </aside>
        </div>
      )}
    </>
  )
}
