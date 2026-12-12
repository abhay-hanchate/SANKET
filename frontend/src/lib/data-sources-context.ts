import { createContext, useContext, useEffect } from 'react'
import type { ScreenSource } from '@/lib/provenance'

export type DataSourcesCtx = { sources: ScreenSource[]; setSources: (s: ScreenSource[]) => void }
export const DataSourcesContext = createContext<DataSourcesCtx | null>(null)

/** Each screen declares the sources behind what it shows. Cleared when the screen unmounts. */
export function useScreenSources(sources: ScreenSource[]) {
  const ctx = useContext(DataSourcesContext)
  if (!ctx) throw new Error('useScreenSources must be used inside DataSourcesProvider')
  const { setSources } = ctx
  const key = JSON.stringify(sources)
  useEffect(() => {
    setSources(JSON.parse(key) as ScreenSource[])
    return () => setSources([])
  }, [key, setSources])
}
