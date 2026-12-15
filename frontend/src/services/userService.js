import { api } from './api'

export async function listUsers(params = {}, signal) {
  const { data } = await api.get('/users', { params, signal })
  return data
}

export async function createUser(payload) {
  const { data } = await api.post('/users', payload)
  return data
}

export async function updateUser(userId, payload) {
  const { data } = await api.patch(`/users/${encodeURIComponent(userId)}`, payload)
  return data
}

export const userService = {
  listUsers,
  createUser,
  updateUser,
}
