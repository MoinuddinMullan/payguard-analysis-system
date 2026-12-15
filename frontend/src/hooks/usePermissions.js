import { useAuth } from '../context/AuthContext'

export function usePermissions() {
  const auth = useAuth()
  return {
    role: auth?.user?.role || null,
    permissions: auth?.permissions || [],
    can: (perm) => Boolean(auth?.can?.(perm)),
    canAny: (...perms) => perms.some((p) => Boolean(auth?.can?.(p))),
    isAdmin: auth?.user?.role === 'admin',
  }
}
