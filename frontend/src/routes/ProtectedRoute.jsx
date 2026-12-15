import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import LoadingState from '../components/LoadingState'

export default function ProtectedRoute({ children }) {
  const auth = useAuth()
  const location = useLocation()

  if (auth.loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface p-6">
        <div className="w-full max-w-3xl">
          <LoadingState lines={6} label="Initializing PayGuard intelligence workspace…" />
        </div>
      </div>
    )
  }

  if (!auth.user) {
    const returnTo = `${location.pathname}${location.search}`
    return <Navigate to={`/login?returnTo=${encodeURIComponent(returnTo)}`} replace />
  }

  if (auth.user.must_change_password && location.pathname !== '/settings') {
    return <Navigate to="/settings?tab=security" replace />
  }

  return children
}
