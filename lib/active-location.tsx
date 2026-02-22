'use client'

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'

export type ActiveLocation = {
  backendLocationId: string | null
  name: string | null
}

type ActiveLocationContextValue = {
  activeLocation: ActiveLocation
  setActiveLocation: (next: ActiveLocation) => void
  refreshFromStorage: () => void
}

const ActiveLocationContext = createContext<ActiveLocationContextValue | null>(null)

export function ActiveLocationProvider({ children }: { children: React.ReactNode }) {
  const [activeLocation, setActiveLocationState] = useState<ActiveLocation>({
    backendLocationId: null,
    name: null
  })

  const refreshFromStorage = useCallback(() => {
    const backendLocationId = localStorage.getItem('activeBackendLocationId')
    const name = localStorage.getItem('activeBackendLocationName')
    setActiveLocationState({ backendLocationId, name })
  }, [])

  useEffect(() => {
    refreshFromStorage()
  }, [refreshFromStorage])

  const setActiveLocation = useCallback((next: ActiveLocation) => {
    if (next.backendLocationId) localStorage.setItem('activeBackendLocationId', next.backendLocationId)
    else localStorage.removeItem('activeBackendLocationId')

    if (next.name) localStorage.setItem('activeBackendLocationName', next.name)
    else localStorage.removeItem('activeBackendLocationName')

    setActiveLocationState(next)
  }, [])

  const value = useMemo(
    () => ({ activeLocation, setActiveLocation, refreshFromStorage }),
    [activeLocation, setActiveLocation, refreshFromStorage]
  )

  return <ActiveLocationContext.Provider value={value}>{children}</ActiveLocationContext.Provider>
}

export function useActiveLocation() {
  const ctx = useContext(ActiveLocationContext)
  if (!ctx) throw new Error('useActiveLocation must be used within ActiveLocationProvider')
  return ctx
}
