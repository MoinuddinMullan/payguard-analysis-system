import { useCallback, useEffect, useRef, useState } from 'react'

export function useApi(fetcher, deps = [], { immediate = true } = {}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(Boolean(immediate))
  const [error, setError] = useState(null)
  const controllerRef = useRef(null)

  const reload = useCallback(async () => {
    if (controllerRef.current) controllerRef.current.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    setLoading(true)
    setError(null)
    try {
      const result = await fetcher(controller.signal)
      if (!controller.signal.aborted) {
        setData(result)
      }
      return result
    } catch (err) {
      if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return undefined
      if (!controller.signal.aborted) {
        setError(err)
      }
      return undefined
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false)
      }
    }
  }, deps)

  useEffect(() => {
    if (!immediate) return undefined
    reload()
    return () => {
      if (controllerRef.current) controllerRef.current.abort()
    }
  }, [immediate, reload])

  return { data, setData, loading, error, reload }
}
