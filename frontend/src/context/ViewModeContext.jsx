import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

const STORAGE_KEY = 'payguard.viewMode'
const ViewModeContext = createContext(null)

function readSavedMode() {
  try {
    const val = localStorage.getItem(STORAGE_KEY)
    return val === 'detailed' || val === 'simple' ? val : 'simple'
  } catch {
    return 'simple'
  }
}

export function ViewModeProvider({ children }) {
  const [searchParams, setSearchParams] = useSearchParams()
  const urlView = searchParams.get('view')
  const [storedMode, setStoredMode] = useState(readSavedMode)

  const mode = urlView === 'detailed' || urlView === 'simple' ? urlView : storedMode

  useEffect(() => {
    if (urlView === 'detailed' || urlView === 'simple') {
      setStoredMode(urlView)
      try {
        localStorage.setItem(STORAGE_KEY, urlView)
      } catch {
        // ignore storage errors
      }
    }
  }, [urlView])

  const setMode = useCallback(
    (nextMode) => {
      const normalized = nextMode === 'detailed' ? 'detailed' : 'simple'
      setStoredMode(normalized)
      try {
        localStorage.setItem(STORAGE_KEY, normalized)
      } catch {
        // ignore storage errors
      }
      if (searchParams.has('view')) {
        const next = new URLSearchParams(searchParams)
        next.set('view', normalized)
        setSearchParams(next, { replace: true })
      }
    },
    [searchParams, setSearchParams],
  )

  const value = useMemo(
    () => ({
      mode,
      isSimple: mode === 'simple',
      isDetailed: mode === 'detailed',
      setMode,
    }),
    [mode, setMode],
  )

  return <ViewModeContext.Provider value={value}>{children}</ViewModeContext.Provider>
}

export function useViewMode() {
  const ctx = useContext(ViewModeContext)
  if (!ctx) {
    return { mode: 'simple', isSimple: true, isDetailed: false, setMode: () => {} }
  }
  return ctx
}
