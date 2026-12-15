import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function Register() {
  const auth = useAuth()
  const navigate = useNavigate()
  const [companyName, setCompanyName] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventEvent?.()
    event.preventDefault()
    setError('')
    const normalizedCompanyName = companyName.trim().replace(/\s+/g, ' ')
    if (normalizedCompanyName && password.toLowerCase().includes(normalizedCompanyName.toLowerCase())) {
      setError('Choose a password that does not contain your company name.')
      return
    }

    try {
      await auth.register(companyName, password, confirmPassword)
      navigate('/overview')
    } catch (err) {
      const validationMessage = err.details?.find((detail) => typeof detail?.message === 'string')?.message
      setError(
        validationMessage?.replace(/^Value error,\s*/, '') ||
          err.message ||
          'Unable to create your company account.',
      )
    }
  }

  return (
    <main className="min-h-screen bg-surface flex items-center justify-center p-4">
      <form onSubmit={handleSubmit} className="w-full max-w-md bg-card border border-border-subtle rounded-lg p-6 flex flex-col gap-4">
        <h1 className="font-headline text-headline-lg text-text-primary">Create a company account</h1>
        <label className="flex flex-col gap-1 text-label-md text-text-secondary">
          Company name
          <input value={companyName} onChange={(e) => setCompanyName(e.target.value)} required minLength={3} maxLength={60} className="min-h-[44px] px-3 rounded bg-surface border border-border-subtle text-text-primary" />
        </label>
        <label className="flex flex-col gap-1 text-label-md text-text-secondary">
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={10} className="min-h-[44px] px-3 rounded bg-surface border border-border-subtle text-text-primary" />
        </label>
        <label className="flex flex-col gap-1 text-label-md text-text-secondary">
          Confirm password
          <input type="password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} required minLength={10} className="min-h-[44px] px-3 rounded bg-surface border border-border-subtle text-text-primary" />
        </label>
        {error && <p role="alert" className="text-body-sm text-danger">{error}</p>}
        <p className="text-body-sm text-text-secondary">PayGuard administrators can see the data you share. We only use it to show your analysis.</p>
        <button type="submit" className="min-h-[44px] rounded bg-primary-deep text-on-primary-deep font-label">Create account</button>
        <Link to="/login" className="text-center text-body-sm text-primary-deep">Already have an account? Sign in</Link>
      </form>
    </main>
  )
}
