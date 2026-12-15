import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { listNotifications } from '../services/notificationService'
import { useAuth } from './AuthContext'

const NotificationContext = createContext(null)

export function NotificationProvider({ children }) {
  const auth = useAuth()
  const [unreadCount, setUnreadCount] = useState(0)
  const [countsByCategory, setCountsByCategory] = useState({})

  const refreshUnread = useCallback(async () => {
    if (!auth?.user) {
      setUnreadCount(0)
      setCountsByCategory({})
      return
    }
    try {
      const res = await listNotifications({ page: 1, page_size: 1 })
      setUnreadCount(res.unread_count ?? res.unread ?? 0)
      setCountsByCategory(res.counts_by_category || {})
    } catch {
      /* ignore polling error */
    }
  }, [auth?.user])

  useEffect(() => {
    refreshUnread()
    if (!auth?.user) return undefined
    const timer = setInterval(() => {
      if (!document.hidden) refreshUnread()
    }, 30000)
    return () => clearInterval(timer)
  }, [auth?.user, refreshUnread])

  const value = useMemo(
    () => ({ unreadCount, setUnreadCount, countsByCategory, refreshUnread, refresh: refreshUnread }),
    [unreadCount, countsByCategory, refreshUnread],
  )
  return <NotificationContext.Provider value={value}>{children}</NotificationContext.Provider>
}

export function useNotificationBadge() {
  return useContext(NotificationContext)
}

export function useNotifications() {
  return useContext(NotificationContext)
}
