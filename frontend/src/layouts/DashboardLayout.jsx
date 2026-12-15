import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Sidebar from '../components/Sidebar'
import ToastContainer from '../components/Toast'
import Topbar from '../components/Topbar'
import WelcomeTour from '../components/WelcomeTour'

export default function DashboardLayout() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const mainRef = useRef(null)
  const mobileMenuBtnRef = useRef(null)
  const { pathname } = useLocation()

  useEffect(() => {
    if (mainRef.current) {
      mainRef.current.scrollTo({ top: 0, behavior: 'auto' })
    }
  }, [pathname])

  return (
    <div className="h-screen h-dvh overflow-hidden flex bg-surface text-text-primary">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-4 focus:py-2 focus:rounded focus:bg-primary-deep focus:text-on-primary-deep"
      >
        Skip to content
      </a>
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        returnFocusRef={mobileMenuBtnRef}
      />
      <div className="flex min-w-0 flex-1 flex-col h-screen h-dvh overflow-hidden">
        <Topbar onOpenMobile={() => setMobileOpen(true)} mobileButtonRef={mobileMenuBtnRef} />
        <main
          ref={mainRef}
          id="main-content"
          tabIndex={-1}
          className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden overscroll-contain focus:outline-none"
        >
          <div className="p-4 sm:p-6 lg:p-page-margin max-w-[1560px] w-full mx-auto flex flex-col gap-gutter-lg min-w-0">
            <Outlet />
          </div>
        </main>
      </div>
      <ToastContainer />
      <WelcomeTour />
    </div>
  )
}
