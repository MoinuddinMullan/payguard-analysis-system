import { useEffect, useRef } from 'react'

export function usePolling(callback, intervalMs, { enabled = true, pauseWhenHidden = true } = {}) {
  const saved = useRef(callback)
  saved.current = callback

  useEffect(() => {
    if (!enabled || !intervalMs) return undefined
    const tick = () => {
      if (pauseWhenHidden && document.hidden) return
      saved.current()
    }
    const id = setInterval(tick, intervalMs)
    return () => clearInterval(id)
  }, [intervalMs, enabled, pauseWhenHidden])
}
