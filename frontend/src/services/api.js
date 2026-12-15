import axios from 'axios'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api',
  timeout: 30000,
})

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('payguard_token') || localStorage.getItem('payguard_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  const companyScope = localStorage.getItem('payguard_company_scope') || ''
  if (companyScope) {
    config.params = { ...(config.params || {}), company: companyScope }
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (axios.isCancel(error) || error?.code === 'ERR_CANCELED' || error?.name === 'CanceledError') {
      return Promise.reject(error)
    }
    const payload = error.response?.data?.error
    if (error.response?.status === 401 && !error.config?.url?.includes('/auth/login')) {
      sessionStorage.removeItem('payguard_token')
      localStorage.removeItem('payguard_token')
      window.dispatchEvent(new CustomEvent('payguard:unauthenticated'))
    }
    return Promise.reject({
      code: payload?.code || (error.request ? 'NETWORK_ERROR' : 'INTERNAL_ERROR'),
      message: payload?.message || (error.request ? 'Unable to reach PayGuard.' : 'Unexpected error.'),
      details: payload?.details || [],
      requestId: payload?.request_id,
      status: error.response?.status,
    })
  },
)
