import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { getFilterOptions } from '../services/analyticsService'
import { useAuth } from './AuthContext'

const FilterContext = createContext(null)

export function FilterProvider({ children }) {
  const auth = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const [meta, setMeta] = useState(null)

  const range = searchParams.get('range') || '30d'
  const dateFrom = searchParams.get('date_from') || ''
  const dateTo = searchParams.get('date_to') || ''
  const month = searchParams.get('month') || ''

  const loadMeta = useCallback(async () => {
    if (!auth?.user) return
    try {
      const res = await getFilterOptions()
      setMeta(res)
    } catch {
      /* ignore transient meta error */
    }
  }, [auth?.user])

  useEffect(() => {
    loadMeta()
  }, [loadMeta])

  const setDateRange = useCallback(
    (nextRange, nextFrom = '', nextTo = '') => {
      const next = new URLSearchParams(searchParams)
      next.set('range', nextRange)
      next.delete('month')
      if (nextRange === 'custom' && nextFrom && nextTo) {
        next.set('date_from', nextFrom)
        next.set('date_to', nextTo)
      } else {
        next.delete('date_from')
        next.delete('date_to')
      }
      setSearchParams(next, { replace: true })
    },
    [searchParams, setSearchParams],
  )

  const jumpToDataRange = useCallback(() => {
    const minDt = meta?.data_range?.min
    const maxDt = meta?.data_range?.max
    if (!minDt || !maxDt) {
      setDateRange('90d')
      return
    }
    const fmt = (iso) => new Date(iso).toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' })
    setDateRange('custom', fmt(minDt), fmt(maxDt))
  }, [meta, setDateRange])

  const rangeQuery = useMemo(() => {
    const q = { range }
    if (month) q.month = month
    if (range === 'custom' && dateFrom && dateTo) {
      q.date_from = dateFrom
      q.date_to = dateTo
    }
    return q
  }, [range, dateFrom, dateTo])

  const toQueryParams = useCallback(() => ({ ...rangeQuery }), [rangeQuery])

  const setFilter = useCallback(
    (key, val) => {
      if (key === 'range') {
        setDateRange(val || '30d')
      }
    },
    [setDateRange],
  )

  const setMonth = useCallback(
    (nextMonth) => {
      const next = new URLSearchParams(searchParams)
      next.set('range', 'month')
      next.set('month', nextMonth)
      next.delete('date_from')
      next.delete('date_to')
      setSearchParams(next, { replace: true })
    },
    [searchParams, setSearchParams],
  )

  const filters = useMemo(
    () => ({ range, date_from: dateFrom, date_to: dateTo, month }),
    [range, dateFrom, dateTo, month],
  )

  const value = useMemo(
    () => ({
      range,
      dateFrom,
      dateTo,
      month,
      rangeQuery,
      filters,
      toQueryParams,
      setDateRange,
      setMonth,
      setFilter,
      jumpToDataRange,
      meta,
      refreshMeta: loadMeta,
    }),
    [
      range,
      dateFrom,
      dateTo,
      month,
      rangeQuery,
      filters,
      toQueryParams,
      setDateRange,
      setMonth,
      setFilter,
      jumpToDataRange,
      meta,
      loadMeta,
    ],
  )

  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>
}

export function useFilters() {
  return useContext(FilterContext)
}
