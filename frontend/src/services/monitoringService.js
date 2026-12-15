import { api } from './api'

export async function getMonitoringStatus(signal) {
  const { data } = await api.get('/monitoring/status', { signal })
  return data
}

export async function getMonitoringStream(params = {}, signal) {
  const { data } = await api.get('/monitoring/stream', { params, signal })
  return data
}

export async function pauseMonitoring() {
  const { data } = await api.post('/monitoring/pause')
  return data
}

export async function resumeMonitoring() {
  const { data } = await api.post('/monitoring/resume')
  return data
}

export async function setMonitoringSpeed(multiplier) {
  const { data } = await api.post('/monitoring/speed', { multiplier })
  return data
}

export async function getSystemHealth(signal) {
  const { data } = await api.get('/health', { signal })
  return data
}

export const monitoringService = {
  getMonitoringStatus,
  getMonitoringStream,
  pauseMonitoring,
  resumeMonitoring,
  setMonitoringSpeed,
  getSystemHealth,
}
