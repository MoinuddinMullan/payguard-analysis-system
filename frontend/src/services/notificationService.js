import { api } from './api'

export async function listNotifications(params = {}, signal) {
  const { data } = await api.get('/notifications', { params, signal })
  return data
}

export async function markNotificationRead(notificationId) {
  const { data } = await api.patch(`/notifications/${encodeURIComponent(notificationId)}/read`)
  return data
}

export async function markAllNotificationsRead(category) {
  const params = category && category !== 'ALL' ? { category } : {}
  const { data } = await api.post('/notifications/read-all', null, { params })
  return data
}

export const notificationService = {
  listNotifications,
  markNotificationRead,
  markAllNotificationsRead,
}
