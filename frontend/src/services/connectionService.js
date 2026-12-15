import { api } from './api'

export async function getConnection() {
  const { data } = await api.get('/connections')
  return data
}

export async function createPushKey() {
  const { data } = await api.post('/connections/push-key')
  return data
}

export async function connectGateway(payload) {
  const { data } = await api.post('/connections/gateway', payload)
  return data
}
