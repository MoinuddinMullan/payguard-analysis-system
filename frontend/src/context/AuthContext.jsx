import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { login as loginApi, logout as logoutApi, me, register as registerApi } from '../services/authService'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [permissions, setPermissions] = useState([])
  const [flags, setFlags] = useState(null)
  const [loading, setLoading] = useState(true)

  const refreshMe = useCallback(async () => {
    const result = await me()
    setUser(result.user)
    setPermissions(result.permissions || [])
    setFlags(result)
    return result
  }, [])

  useEffect(() => {
    if (!sessionStorage.getItem('payguard_token') && !localStorage.getItem('payguard_token')) {
      setLoading(false)
      return
    }
    refreshMe()
      .catch(() => {
        sessionStorage.removeItem('payguard_token')
        localStorage.removeItem('payguard_token')
        setUser(null)
        setPermissions([])
        setFlags(null)
      })
      .finally(() => setLoading(false))
  }, [refreshMe])

  useEffect(() => {
    const handleUnauth = () => {
      setUser(null)
      setPermissions([])
      setFlags(null)
    }
    window.addEventListener('payguard:unauthenticated', handleUnauth)
    return () => window.removeEventListener('payguard:unauthenticated', handleUnauth)
  }, [])

  async function login(email, password, rememberMe) {
    const result = await loginApi(email, password, rememberMe)
    setUser(result.user)
    const flagsResult = await me()
    setUser(flagsResult.user)
    setPermissions(flagsResult.permissions || [])
    setFlags(flagsResult)
    return flagsResult
  }

  async function register(companyName, password, confirmPassword) {
    const result = await registerApi(companyName, password, confirmPassword)
    setUser(result.user)
    setPermissions([])
    const flagsResult = await me()
    setPermissions(flagsResult.permissions || [])
    setFlags(flagsResult)
    return flagsResult
  }

  async function logout() {
    try {
      await logoutApi()
    } catch {
      /* local logout remains safe */
    }
    sessionStorage.removeItem('payguard_token')
    localStorage.removeItem('payguard_token')
    setUser(null)
    setPermissions([])
    setFlags(null)
  }

  const value = useMemo(
    () => ({
      user,
      permissions,
      flags,
      loading,
      can: (permission) => permissions.includes(permission),
      login,
      register,
      logout,
      refreshMe,
    }),
    [user, permissions, flags, loading, refreshMe],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
