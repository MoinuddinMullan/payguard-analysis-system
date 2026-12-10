import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { login as loginApi, logout as logoutApi, me } from '../services/authService'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [permissions, setPermissions] = useState([])
  const [flags, setFlags] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!sessionStorage.getItem('payguard_token') && !localStorage.getItem('payguard_token')) {
      setLoading(false)
      return
    }
    me().then((result) => {
      setUser(result.user)
      setPermissions(result.permissions)
      setFlags(result)
    }).catch(() => {
      sessionStorage.removeItem('payguard_token')
      localStorage.removeItem('payguard_token')
    }).finally(() => setLoading(false))
  }, [])

  async function login(email, password, rememberMe) {
    const result = await loginApi(email, password, rememberMe)
    setUser(result.user)
    setPermissions(result.permissions || [])
    const flagsResult = await me()
    setFlags(flagsResult)
    return result
  }

  async function logout() {
    try { await logoutApi() } catch { /* local logout remains safe */ }
    setUser(null)
    setPermissions([])
    setFlags(null)
  }

  const value = useMemo(() => ({
    user, permissions, flags, loading,
    can: (permission) => permissions.includes(permission),
    login, logout,
  }), [user, permissions, flags, loading])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
