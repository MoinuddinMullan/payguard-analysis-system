import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import AuthLayout from '../layouts/AuthLayout'
import { useAuth } from '../context/AuthContext'
import { ICONS } from '../utils/icons'

export default function SignIn() {
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [forgotOpen, setForgotOpen] = useState(false)

  if (auth.user) {
    return <Navigate to="/overview" replace />
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    const trimmedEmail = email.trim()
    if (!trimmedEmail || password.length < 8) {
      setError('Please enter a company name and password (min 8 characters).')
      return
    }
    setBusy(true)
    try {
      const meData = await auth.login(trimmedEmail, password, remember)
      const requested = new URLSearchParams(location.search).get('returnTo')
      if (meData?.user?.must_change_password) {
        navigate('/settings?tab=security', { replace: true })
      } else if (requested && requested.startsWith('/') && !requested.startsWith('//')) {
        navigate(requested, { replace: true })
      } else {
        navigate('/overview', { replace: true })
      }
    } catch (err) {
      if (err?.status === 429) {
        const retrySec = err?.details?.[0]?.retry_after_seconds
        setError(
          retrySec
            ? `Too many login attempts. Please retry in ${retrySec} seconds.`
            : 'Too many login attempts. Please wait and try again.',
        )
      } else if (err?.status === 401) {
        setError('Invalid company name or password.')
      } else if (err?.code === 'NETWORK_ERROR') {
        setError('Could not reach PayGuard. Check that the server is running.')
      } else {
        setError('Could not sign you in right now. Please try again.')
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout>
      <div className="w-full max-w-md">
        <div className="flex lg:hidden items-center gap-3 mb-gutter-xl">
          <div className="w-9 h-9 rounded-md bg-sidebar flex items-center justify-center">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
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
          <div>
            <span className="font-headline text-headline-md text-text-primary block">PayGuard</span>
            <span className="font-label text-label-sm text-text-secondary">Payment Intelligence</span>
          </div>
        </div>

        <div className="bg-card border border-border-subtle rounded-lg p-gutter-lg sm:p-gutter-xl shadow-[0_1px_3px_rgba(36,59,58,0.05)]">
          <header className="mb-gutter-lg">
            <h1 className="font-headline text-headline-lg text-text-primary mb-1">Welcome back</h1>
            <p className="text-body-md text-text-secondary">Sign in to your payment intelligence workspace.</p>
          </header>

          {error && (
            <div
              role="alert"
              className="mb-gutter-md p-3 rounded bg-danger-tint border border-danger/50 flex items-start gap-2.5"
            >
              <ICONS.error size={18} className="text-on-danger-tint shrink-0 mt-0.5" aria-hidden="true" />
              <div className="text-body-sm text-on-danger-tint">{error}</div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md" noValidate>
            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md text-text-primary">Company name</span>
              <input
                type="text"
                name="email"
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Company name"
                required
                className="w-full px-3.5 py-2.5 rounded bg-card border border-border-subtle text-body-md text-text-primary placeholder:text-text-secondary focus:border-border-active focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
              />
              <span className="text-body-sm text-text-secondary">Admins: use your admin username.</span>
            </label>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="password-input" className="font-label text-label-md text-text-primary">
                Password
              </label>
              <div className="relative flex items-center">
                <input
                  id="password-input"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  minLength={8}
                  required
                  className="w-full pl-3.5 pr-11 py-2.5 rounded bg-card border border-border-subtle text-body-md text-text-primary placeholder:text-text-secondary focus:border-border-active focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-2 text-text-secondary hover:text-text-primary p-1.5 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
                >
                  {showPassword ? <ICONS.eyeOff size={18} aria-hidden="true" /> : <ICONS.eye size={18} aria-hidden="true" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 py-1">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(e) => setRemember(e.target.checked)}
                  className="w-4 h-4 rounded-sm bg-card border-border-subtle text-primary-deep focus:ring-primary-deep"
                />
                <span className="text-body-sm text-text-secondary">Remember this device</span>
              </label>
              <button
                type="button"
                onClick={() => setForgotOpen(true)}
                className="font-label text-label-md text-on-teal-tint hover:underline"
              >
                Forgot password?
              </button>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded bg-primary-deep text-on-primary-deep font-label text-label-lg hover:opacity-95 disabled:opacity-55 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep"
            >
              {busy ? 'Signing in…' : 'Sign In'}
            </button>

            <Link to="/register" className="text-center text-body-sm text-primary-deep">New here? Create a company account</Link>

            {import.meta.env.DEV && (
              <div className="pt-4 border-t border-border-subtle flex items-center justify-between text-body-sm">
                <span className="text-text-secondary">Demo workspace (dev mode)</span>
                <button
                  type="button"
                  onClick={() => setError('Please enter a valid corporate email and password (min 8 characters).')}
                  className="text-label-md font-label text-on-warning-tint hover:underline"
                >
                  Test Error State
                </button>
              </div>
            )}
          </form>
        </div>
      </div>

      {forgotOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Password reset">
          <div className="fixed inset-0 bg-primary-deep/40" onClick={() => setForgotOpen(false)} aria-hidden="true" />
          <div className="relative z-10 max-w-sm w-full bg-card border border-border-subtle rounded-md p-6 shadow-xl flex flex-col gap-3">
            <h2 className="font-headline text-headline-md text-text-primary">Password Reset</h2>
            <p className="text-body-sm text-text-secondary">
              Password resets are handled by your administrator. Contact your PayGuard admin to receive a temporary
              password.
            </p>
            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={() => setForgotOpen(false)}
                className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </AuthLayout>
  )
}
