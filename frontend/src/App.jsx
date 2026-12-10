import { BrowserRouter, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { useState } from 'react'

const routes = [
  ['/overview', 'Overview'], ['/transactions', 'Transactions'], ['/payment-analytics', 'Payment Analytics'],
  ['/fraud-detection', 'Fraud Detection'], ['/investigations', 'Investigation Center'],
  ['/customers', 'Customer Intelligence'], ['/merchants', 'Merchant Analytics'], ['/ml-lab', 'ML Model Lab'],
  ['/monitoring', 'Real-Time Monitoring'], ['/reports', 'Reports & Insights'], ['/notifications', 'Notifications'], ['/settings', 'Settings'],
]

function Placeholder({ title }) {
  const location = useLocation()
  return <main className="placeholder"><span className="phase-badge">Demo shell</span><h1>{title}</h1><p>Backend and analytics wiring for this page is pending. No hard-coded KPI or model metrics are displayed.</p><code>{location.pathname}</code></main>
}

function Shell() {
  const [authed, setAuthed] = useState(() => Boolean(sessionStorage.getItem('payguard_demo_auth')))
  const location = useLocation()
  if (!authed && location.pathname !== '/login') return <Navigate to={`/login?returnTo=${encodeURIComponent(location.pathname)}`} replace />
  if (location.pathname === '/login') return <main className="login-shell"><section className="brand-panel"><strong>PayGuard</strong><h1>Clarity across every payment rail and risk signal.</h1><p>Demo environment</p></section><form className="login-card" onSubmit={(event) => { event.preventDefault(); sessionStorage.setItem('payguard_demo_auth', '1'); setAuthed(true) }}><h2>Welcome back</h2><label>Work email<input type="email" required /></label><label>Password<input type="password" minLength="8" required /></label><button type="submit">Sign in</button></form></main>

  return <div className="app-shell"><aside className="sidebar"><strong className="brand">PayGuard</strong><nav aria-label="Primary">{routes.map(([path, label]) => <NavLink key={path} to={path}>{label}</NavLink>)}</nav></aside><section className="content"><Routes><Route path="/" element={<Navigate to="/overview" replace />} />{routes.map(([path, label]) => <Route key={path} path={path} element={<Placeholder title={label} />} />)}<Route path="*" element={<Placeholder title="Page not found" />} /></Routes></section></div>
}

export default function App() {
  return <BrowserRouter><Routes><Route path="/login" element={<Shell />} /><Route path="*" element={<Shell />} /></Routes></BrowserRouter>
}

