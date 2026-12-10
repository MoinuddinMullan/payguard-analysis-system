import { BrowserRouter, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { useState } from 'react'
import {
  LayoutDashboard, ReceiptText, ChartColumn, ShieldAlert, ClipboardCheck, Users,
  Store, BrainCircuit, Activity, FileText, Settings as SettingsIcon, Bell, Eye, EyeOff,
} from 'lucide-react'
import { useAuth } from './context/AuthContext.jsx'
import {
  Overview, TransactionExplorer, PaymentFailureIntelligence, FraudDetection,
  InvestigationCenter, CustomerIntelligence, MerchantAnalytics, MLModelLab,
  LiveMonitoring, Reports, Notifications, Settings,
} from './pages/OperationalPages.jsx'

const NAV = [
  ['/overview', 'Overview', LayoutDashboard, 'analytics:read'],
  ['/transactions', 'Transactions', ReceiptText, 'transactions:read'],
  ['/payment-analytics', 'Payment Analytics', ChartColumn, 'analytics:read'],
  ['/fraud-detection', 'Fraud Detection', ShieldAlert, 'fraud:read'],
  ['/investigations', 'Investigation Center', ClipboardCheck, 'cases:read'],
  ['/customers', 'Customer Intelligence', Users, 'customers:read'],
  ['/merchants', 'Merchant Analytics', Store, 'analytics:read'],
  ['/ml-lab', 'ML Model Lab', BrainCircuit, 'models:read'],
  ['/monitoring', 'Real-Time Monitoring', Activity, 'monitoring:read'],
  ['/reports', 'Reports & Insights', FileText, 'reports:read'],
  ['/settings', 'Settings', SettingsIcon, 'authenticated'],
]

function Protected() {
  const auth = useAuth()
  const location = useLocation()
  if (auth.loading) return <main className="loading-screen">Loading PayGuard…</main>
  if (!auth.user) return <Navigate to={`/login?returnTo=${encodeURIComponent(location.pathname)}`} replace />
  return <Dashboard />
}

function SignIn() {
  const auth = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const location = useLocation()
  if (auth.user) return <Navigate to="/overview" replace />

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (!email.includes('@') || password.length < 8) {
      setError('Please enter a valid work email and password (min 8 characters).')
      return
    }
    setBusy(true)
    try {
      await auth.login(email.trim(), password, remember)
      const requested = new URLSearchParams(location.search).get('returnTo')
      window.history.replaceState(null, '', requested?.startsWith('/') ? requested : '/overview')
    } catch (err) {
      setError(err.message === 'Network Error' ? 'Unable to reach PayGuard.' : `Authentication failed — ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login-shell">
      <section className="brand-panel">
        <strong className="login-brand">PayGuard</strong>
        <h1>Clarity across every payment rail and risk signal.</h1>
        <p>Demo environment</p>
      </section>
      <form className="login-card" onSubmit={handleSubmit}>
        <h2>Welcome back</h2>
        <p>Sign in to your payment intelligence workspace.</p>
        {error && <div className="login-error" role="alert">{error}</div>}
        <label>Work Email<input autoComplete="username" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
        <label>Password
          <span className="password-wrap"><input autoComplete="current-password" type={visible ? 'text' : 'password'} value={password} onChange={(event) => setPassword(event.target.value)} minLength="8" required /><button type="button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={18}/> : <Eye size={18}/>}</button></span>
        </label>
        <label className="checkbox"><input type="checkbox" checked={remember} onChange={(event) => setRemember(event.target.checked)} /> Remember this device</label>
        <button className="primary" type="submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </main>
  )
}

function Dashboard() {
  const auth = useAuth()
  const [mobile, setMobile] = useState(false)
  return (
    <div className="app-shell">
      <aside className={mobile ? 'sidebar open' : 'sidebar'}>
        <strong className="brand">PayGuard</strong>
        <nav aria-label="Primary">
          {NAV.filter(([, , , permission]) => permission === 'authenticated' || auth.permissions.includes(permission)).map(([path, label, Icon]) =>
            <NavLink key={path} to={path} onClick={() => setMobile(false)}><Icon size={19}/><span>{label}</span></NavLink>
          )}
        </nav>
      </aside>
      {mobile && <button className="drawer-backdrop" aria-label="Close navigation" onClick={() => setMobile(false)} />}
      <section className="workspace">
        <header className="topbar">
          <button className="mobile-menu" onClick={() => setMobile(true)} aria-label="Open navigation">Menu</button>
          <span className="demo-badge">SIMULATED DATA</span>
          <button className="icon-button" onClick={() => window.location.assign('/notifications')} aria-label="Notifications"><Bell size={19}/></button>
          <span className="user-name">{auth.user?.full_name}</span>
          <button className="logout" onClick={async () => { await auth.logout(); window.location.assign('/login') }}>Sign out</button>
        </header>
        <Routes>
          <Route path="/" element={<Navigate to="/overview" replace />} />
          <Route path="/overview" element={<Overview />} />
          <Route path="/transactions" element={<TransactionExplorer />} />
          <Route path="/payment-analytics" element={<PaymentFailureIntelligence />} />
          <Route path="/fraud-detection" element={<FraudDetection />} />
          <Route path="/investigations" element={<InvestigationCenter />} />
          <Route path="/customers" element={<CustomerIntelligence />} />
          <Route path="/merchants" element={<MerchantAnalytics />} />
          <Route path="/ml-lab" element={<MLModelLab />} />
          <Route path="/monitoring" element={<LiveMonitoring />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/notifications" element={<Notifications />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<main className="page"><h1>Page not found</h1></main>} />
        </Routes>
      </section>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<SignIn />} />
        <Route path="*" element={<Protected />} />
      </Routes>
    </BrowserRouter>
  )
}
