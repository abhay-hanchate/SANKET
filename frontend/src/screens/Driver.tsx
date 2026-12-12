import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { LngLatBounds, type GeoJSONSource, type Map as MlMap } from 'maplibre-gl'
import { CircleCheck, CornerUpRight, Hourglass, HelpCircle, Wifi, WifiOff } from 'lucide-react'
import { MumbaiMap } from '@/components/MumbaiMap'
import { Button } from '@/components/ui/button'
import { BASEMAP_SOURCES } from '@/lib/basemap'
import { useScreenSources } from '@/lib/data-sources-context'
import { DEST_SOURCE, ROUTE_SOURCE, fetchDrive, type Chip, type DriveView } from '@/lib/drive'
import { useLive } from '@/lib/handshake'
import type { ScreenSource } from '@/lib/provenance'

const SOURCES: ScreenSource[] = [
  ...BASEMAP_SOURCES,
  { id: 'graphhopper', name: 'GraphHopper 11.1 routes on OpenStreetMap roads', kind: 'computed', url: 'https://www.graphhopper.com/open-source/', licence: 'Apache 2.0 (software); map data ODbL 1.0', usedForKey: 'dataSources.usedFor.routes' },
  { id: 'tomtom_flow', name: 'TomTom Traffic Flow API (flowSegmentData)', kind: 'live', url: 'https://developer.tomtom.com/traffic-api/documentation/traffic-flow/flow-segment-data', usedForKey: 'dataSources.usedFor.traffic' },
  { id: 'sanket_events', name: 'SANKET event log (this system’s database)', kind: 'live', usedForKey: 'dataSources.usedFor.handshake' },
]
const STORE = 'sanket.driver.case'
const CHIP_STYLE: Record<Chip, string> = {
  confirmed: 'bg-green-800 text-white', waiting: 'bg-amber-300 text-black', rerouting: 'bg-red-800 text-white', not_asked: 'bg-slate-200 text-black',
}
const CHIP_ICON = { confirmed: CircleCheck, waiting: Hourglass, rerouting: CornerUpRight, not_asked: HelpCircle }
const ROUTE_COLOUR = '#0b5cad'

function drawRoute(map: MlMap, v: DriveView | null) {
  const line: GeoJSON.FeatureCollection = { type: 'FeatureCollection', features: v?.route?.coordinates?.length
    ? [{ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: v.route.coordinates } }] : [] }
  const dest: GeoJSON.FeatureCollection = { type: 'FeatureCollection', features: v?.destination
    ? [{ type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: [v.destination.lon, v.destination.lat] } }] : [] }
  const rs = map.getSource<GeoJSONSource>(ROUTE_SOURCE)
  if (rs) { rs.setData(line); map.getSource<GeoJSONSource>(DEST_SOURCE)?.setData(dest) } else {
    map.addSource(ROUTE_SOURCE, { type: 'geojson', data: line })
    map.addSource(DEST_SOURCE, { type: 'geojson', data: dest })
    map.addLayer({ id: 'drive-route-casing', type: 'line', source: ROUTE_SOURCE, paint: { 'line-color': '#ffffff', 'line-width': 11 }, layout: { 'line-cap': 'round', 'line-join': 'round' } })
    map.addLayer({ id: 'drive-route', type: 'line', source: ROUTE_SOURCE, paint: { 'line-color': ROUTE_COLOUR, 'line-width': 7 }, layout: { 'line-cap': 'round', 'line-join': 'round' } })
    map.addLayer({ id: 'drive-dest', type: 'circle', source: DEST_SOURCE, paint: { 'circle-radius': 11, 'circle-color': '#b91c1c', 'circle-stroke-color': '#fff', 'circle-stroke-width': 3 } })
  }
  const c = v?.route?.coordinates
  if (c?.length) {
    const b = c.reduce((acc, p) => acc.extend(p), new LngLatBounds(c[0], c[0]))
    map.fitBounds(b, { padding: 60, maxZoom: 16, duration: 0 })
  }
}

function TokenEntry({ onSet }: { onSet: (t: string) => void }) {
  const { t } = useTranslation()
  const [v, setV] = useState('')
  return (
    <form className="mx-auto flex w-full max-w-md flex-col gap-3 p-6" onSubmit={(e) => { e.preventDefault(); if (v.trim()) onSet(v.trim().toUpperCase()) }}>
      <label className="flex flex-col gap-2 text-lg font-medium">{t('driver.enterToken')}
        <input className="min-h-14 rounded-md border px-3 font-mono text-2xl" value={v} onChange={(e) => setV(e.target.value)} placeholder="C-XXXXXX" autoCapitalize="characters" />
      </label>
      <Button type="submit" className="min-h-14 text-lg">{t('driver.open')}</Button>
    </form>
  )
}

export default function Driver() {
  const { t } = useTranslation()
  useScreenSources(SOURCES)
  const [params, setParams] = useSearchParams()
  const token = params.get('case') ?? localStorage.getItem(STORE)
  const [view, setView] = useState<DriveView | null>(null)
  const [err, setErr] = useState(false)
  const mapRef = useRef<MlMap | null>(null)
  const viewRef = useRef<DriveView | null>(null)

  const load = useCallback(() => {
    if (!token) return
    fetchDrive(token, null).then((v) => { setView(v); setErr(false) }).catch((e: unknown) => { console.error(e); setErr(true) })
  }, [token])
  useEffect(load, [load])
  useEffect(() => { viewRef.current = view; if (mapRef.current) drawRoute(mapRef.current, view) }, [view])
  const live = useLive(token ? `/ws/case/${encodeURIComponent(token)}` : null, load)

  if (!token) return <TokenEntry onSet={(tk) => { localStorage.setItem(STORE, tk); setParams({ case: tk }) }} />

  const r = view?.route?.range_min
  const name = view?.destination?.name
  const chip: Chip = view?.hold?.chip ?? 'not_asked'
  const ChipIcon = CHIP_ICON[chip]
  const headline = !view ? t('hospital.loading')
    : !name ? t('driver.noDestination')
    : r ? (r[0] === r[1] ? t('driver.goOne', { name, a: r[0] }) : t('driver.go', { name, a: r[0], b: r[1] }))
    : t('driver.goNoTime', { name })

  return (
    <section className="flex min-h-0 flex-1 flex-col">
      <div className="flex flex-col gap-2 bg-black p-3 text-white sm:p-4">
        <p className="text-2xl font-bold leading-tight sm:text-4xl" aria-live="polite"><span lang={name ? 'en' : undefined}>{headline}</span></p>
        <div className="flex flex-wrap items-center gap-2">
          <span className={`inline-flex min-h-10 items-center gap-2 rounded-full px-4 text-lg font-semibold ${CHIP_STYLE[chip]}`}>
            <ChipIcon aria-hidden className="size-6" />{t(`driver.chip.${chip}`)}
          </span>
          <span className="font-mono text-base">{token}</span>
          <span className={`ms-auto flex items-center gap-1 text-base ${live ? 'text-green-300' : 'text-amber-300'}`}>
            {live ? <Wifi aria-hidden className="size-5" /> : <WifiOff aria-hidden className="size-5" />}{live ? t('hospitalScreen.live') : t('hospitalScreen.offline')}
          </span>
        </div>
        {view?.origin?.basis === 'pickup' ? <p className="text-sm text-slate-300">{t('driver.fromPickup')}</p> : null}
        {err ? <p role="alert" className="text-base text-amber-300">{t('driver.loadError')}</p> : null}
      </div>
      <div className="relative min-h-[50vh] flex-1">
        <div className="absolute inset-0"><MumbaiMap onLoad={(m) => { mapRef.current = m; drawRoute(m, viewRef.current) }} /></div>
      </div>
    </section>
  )
}
