import { api } from './api'

export async function getMonthlyHistory(year) {
  const { data } = await api.get('/analytics/history', { params: { year } })
  return data
}
