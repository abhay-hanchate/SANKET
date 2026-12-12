import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { Map as MlMap, NavigationControl, setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import 'maplibre-gl/dist/maplibre-gl.css'
import { BASEMAP_STYLE, MMR_BOUNDS, MUMBAI_VIEW } from '@/lib/basemap'

// Vite worker setup (OpenFreeMap quick start / MapLibre docs)
setWorkerUrl(workerUrl)

type Props = {
  /** Called once the style has loaded; later sections add their layers here. */
  onLoad?: (map: MlMap) => void
  className?: string
}

/** MapLibre map of Mumbai on OpenFreeMap tiles. Fills its parent. */
export function MumbaiMap({ onLoad, className }: Props) {
  const { t } = useTranslation()
  const ref = useRef<HTMLDivElement>(null)
  const onLoadRef = useRef(onLoad)
  useEffect(() => {
    onLoadRef.current = onLoad
  }, [onLoad])

  useEffect(() => {
    if (!ref.current) return
    const map = new MlMap({
      container: ref.current,
      style: BASEMAP_STYLE,
      bounds: MUMBAI_VIEW,
      fitBoundsOptions: { padding: 16 },
      maxBounds: MMR_BOUNDS,
    })
    map.addControl(new NavigationControl({ visualizePitch: false }), 'top-right')
    map.on('load', () => onLoadRef.current?.(map))
    // a tablet rotating or the side panel opening changes the container size
    const ro = new ResizeObserver(() => map.resize())
    ro.observe(ref.current)
    return () => {
      ro.disconnect()
      map.remove()
    }
  }, [])

  return <div ref={ref} role="region" aria-label={t('map.label')} className={className ?? 'h-full w-full'} />
}
