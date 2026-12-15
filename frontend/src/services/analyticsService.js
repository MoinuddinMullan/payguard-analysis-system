import { api } from './api'

export async function getFilterOptions(signal) {
  const { data } = await api.get('/meta/filter-options', { signal })
  return data
}

export async function getOverview(params = {}, signal) {
  const { data } = await api.get('/analytics/overview', { params, signal })
  return data
}

export async function getFailures(params = {}, signal) {
  const { data } = await api.get('/analytics/failures', { params, signal })
  return data
}

export async function getCustomers(params = {}, signal) {
  const { data } = await api.get('/analytics/customers', { params, signal })
  return data
}

export async function getCustomerProfile(customerId, params = {}, signal) {
  const { data } = await api.get(`/analytics/customers/${encodeURIComponent(customerId)}`, { params, signal })
  return data
}

export async function getMerchants(params = {}, signal) {
  const { data } = await api.get('/analytics/merchants', { params, signal })
  return data
}

export async function getMerchantDetail(merchantId, params = {}, signal) {
  const { data } = await api.get(`/analytics/merchants/${encodeURIComponent(merchantId)}`, { params, signal })
  return data
}

export const analyticsService = {
  getFilterOptions,
  getOverview,
  getFailures,
  getCustomers,
  getCustomerProfile,
  getMerchants,
  getMerchantDetail,
}
