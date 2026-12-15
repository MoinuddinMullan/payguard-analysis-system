import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function RoleGate({ permission, perm, children }) {
  const auth = useAuth()
  const required = permission || perm
  if (!required || required === 'authenticated' || auth?.can?.(required)) {
    return children
  }
  return (
    <section className="bg-card border border-border-subtle rounded-md p-8 max-w-lg mx-auto my-12 text-center flex flex-col gap-3">
      <h1 className="font-headline text-headline-lg text-text-primary">Access Restricted (403)</h1>
      <p className="text-body-md text-text-secondary">
        Your current role ({auth?.user?.role}) does not include the <code className="font-mono text-mono-sm">{required}</code> permission.
      </p>
      <div className="pt-2">
        <Link to="/overview" className="inline-flex px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md">
          Return to Overview
        </Link>
      </div>
    </section>
  )
}
