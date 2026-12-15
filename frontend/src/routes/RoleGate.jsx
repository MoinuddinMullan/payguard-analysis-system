import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useViewMode } from '../context/ViewModeContext'
import { ROLE_LABELS } from '../utils/constants'

export default function RoleGate({ permission, perm, children }) {
  const auth = useAuth()
  const { isDetailed } = useViewMode()
  const required = permission || perm
  if (!required || required === 'authenticated' || auth?.can?.(required)) {
    return children
  }
  const roleLabel = ROLE_LABELS[auth?.user?.role] || auth?.user?.role || 'your role'
  return (
    <section className="bg-card border border-border-subtle rounded-md p-8 max-w-lg mx-auto my-12 text-center flex flex-col gap-3">
      <h1 className="font-headline text-headline-lg text-text-primary">This page is locked for your account</h1>
      <p className="text-body-md text-text-secondary">
        Your role ({roleLabel}) does not include access to this area. Ask an administrator if you need it unlocked.
        {isDetailed && (
          <span className="block mt-1 font-mono text-mono-sm text-text-muted">Required permission: {required}</span>
        )}
      </p>
      <div className="pt-2">
        <Link to="/overview" className="inline-flex px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md">
          Return to Home
        </Link>
      </div>
    </section>
  )
}
