import { useCallback, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { Map as MlMap } from 'maplibre-gl'
import { CasesPanel } from '@/components/CasesPanel'
import { FloodSpotPanel, TunnelPanel } from '@/components/HazardPanels'
import { HospitalPanel } from '@/components/HospitalPanel'
import { MapLegend } from '@/components/MapLegend'
import { ALL_LAYERS_ON, type LayerVisibility } from '@/lib/layers'
import { MumbaiMap } from '@/components/MumbaiMap'
import { addFloodLayer, addTunnelLayer } from '@/components/hazardLayers'
import { addHospitalLayer } from '@/components/hospitalLayer'
import { BASEMAP_SOURCES } from '@/lib/basemap'
import { useLive } from '@/lib/handshake'
import { CASES_REFRESH_MS, fetchActiveCases, type ActiveCases } from '@/lib/cases'
import { useScreenSources } from '@/lib/data-sources-context'
import { fetchRain, fetchTunnels, RAIN_REFRESH_MS, type FloodSpotRain, type RainResponse, type TunnelCollection } from '@/lib/hazards'
import { fetchHospitals, type HospitalCollection } from '@/lib/hospitals'
import type { Provenance, ScreenSource } from '@/lib/provenance'

const USED_FOR: Record<string, string> = {
  osm: 'dataSources.usedFor.hospitalsOsm',
  living_atlas: 'dataSources.usedFor.hospitalsLivingAtlas',
  curated: 'dataSources.usedFor.hospitalCapabilities',
  open_meteo: 'dataSources.usedFor.rain',
  osm_tunnels: 'dataSources.usedFor.tunnels',
  tunnel_reports: 'dataSources.usedFor.tunnelReports',
  sanket_cases: 'dataSources.usedFor.cases',
}
const withUse = (p: Provenance): ScreenSource => ({
  id: p.id, name: p.name, kind: p.kind, url: p.url, fetched_at: p.fetched_at, licence: p.licence,
  usedForKey: USED_FOR[p.id] ?? 'dataSources.usedFor.basemap',
})

type Selected = { kind: 'hospital' | 'flood' | 'tunnel'; id: string } | null

/** Loads JSON once on mount (or every `everyMs`); keeps the last good value; reports failure. */
function useLoad<T>(load: (s: AbortSignal) => Promise<T>, everyMs?: number) {
  const [data, setData] = useState<T | null>(null)
  const [failed, setFailed] = useState(false)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    const ac = new AbortController()
    const run = () => load(ac.signal)
      .then((d) => { setData(d); setFailed(false) })
      .catch((e: unknown) => { if (!ac.signal.aborted) { console.error(e); setFailed(true) } })
    void run()
    const timer = everyMs ? window.setInterval(run, everyMs) : undefined
    return () => { ac.abort(); window.clearInterval(timer) }
  }, [load, everyMs, tick])
  return { data, failed, reload: useCallback(() => setTick((n) => n + 1), []) }
}

/** Dispatcher / Coordination Desk (plan.md screen 1). S2.1 base map, S2.2 hospitals, S2.3 flood spots + tunnels. */
export default function Dispatcher() {
  const { t, i18n } = useTranslation()
  const [map, setMap] = useState<MlMap | null>(null)
  const [selected, setSelected] = useState<Selected>(null)
  // display only: starts on every visit; hiding a layer never changes routing
  const [visible, setVisible] = useState<LayerVisibility>(ALL_LAYERS_ON)
  const hospitals = useLoad<HospitalCollection>(fetchHospitals)
  const rain = useLoad<RainResponse>(fetchRain, RAIN_REFRESH_MS)
  const tunnels = useLoad<TunnelCollection>(fetchTunnels)
  const activeCases = useLoad<ActiveCases>(fetchActiveCases, CASES_REFRESH_MS)
  // S6.1: a switch to the standby (or no standby) shows at once, not at the next 15 s refresh
  const reloadCases = activeCases.reload
  useLive('/ws/dispatcher', (m) => { if (m.type === 'destination') reloadCases() })

  const select = useCallback((kind: 'hospital' | 'flood' | 'tunnel') => (id: string) => setSelected({ kind, id }), [])

  useEffect(() => {
    if (!map || !hospitals.data || !visible.hospitals) return
    return addHospitalLayer(map, hospitals.data, select('hospital'))
  }, [map, hospitals.data, visible.hospitals, select])

  useEffect(() => {
    if (!map || !tunnels.data || !visible.tunnels) return
    return addTunnelLayer(map, tunnels.data, select('tunnel'))
  }, [map, tunnels.data, visible.tunnels, select])

  // flood labels are translated, so the layer is rebuilt when rain or the language changes
  const lang = i18n.resolvedLanguage
  useEffect(() => {
    if (!map || !rain.data || !visible.flood) return
    const label = (s: FloodSpotRain) =>
      `${s.name}\n${s.mm_per_h == null ? t('dataSources.unknown') : t('flood.mmPerH', { mm: s.mm_per_h.toFixed(1) })} · ${t(`flood.level.${s.level}`)}`
    return addFloodLayer(map, rain.data.spots, label, select('flood'))
  }, [map, rain.data, visible.flood, lang, t, select])

  const sources = useMemo<ScreenSource[]>(() => [
    ...BASEMAP_SOURCES,
    ...(hospitals.data?.provenance.inputs ?? []).map(withUse),
    ...(rain.data ? [withUse(rain.data.provenance)] : []),
    ...(tunnels.data?.provenance.inputs ?? []).map(withUse),
    ...(activeCases.data ? [withUse(activeCases.data.provenance)] : []),
  ], [hospitals.data, rain.data, tunnels.data, activeCases.data])
  useScreenSources(sources)

  const counts = hospitals.data
    ? { known: hospitals.data.features.filter((f) => f.properties.n_caps > 0).length,
        unknown: hospitals.data.features.filter((f) => f.properties.n_caps === 0).length }
    : null

  const spot = selected?.kind === 'flood' ? rain.data?.spots.find((s) => s.spot_id === selected.id) ?? null : null
  const tunnel = selected?.kind === 'tunnel' ? tunnels.data?.features.find((f) => f.id === selected.id)?.properties ?? null : null
  const errors = [
    hospitals.failed && t('hospital.listError'),
    rain.failed && !rain.data && t('flood.loadError'),
    rain.data?.error && !rain.data.stale && t('flood.noData'),
    rain.data?.stale && t('flood.stale'),
    tunnels.failed && t('tunnel.loadError'),
  ].filter(Boolean) as string[]

  return (
    <section className="flex flex-1 flex-col">
      <h1 className="px-3 py-2 text-2xl font-semibold">{t('dispatcher.title')}</h1>
      {errors.map((e) => (
        <p key={e} role="alert" className="mx-3 mb-2 rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">{e}</p>
      ))}
      {/* map + cases side by side from 1024 px (tablet landscape); cases below the map on smaller screens */}
      <div className="flex flex-1 flex-col lg:flex-row">
        <div className="relative min-h-[60svh] flex-1">
          {/* wrapper: maplibre-gl.css sets the map container to position:relative */}
          <div className="absolute inset-0">
            <MumbaiMap className="h-full w-full" onLoad={setMap} />
          </div>
          <div className="absolute left-2 top-2 z-10 max-w-[75%]">
            <MapLegend counts={counts} rainFetchedAt={rain.data?.provenance.fetched_at ?? null}
              visible={visible} onVisibleChange={setVisible} />
          </div>
        </div>
        <aside className="border-t lg:relative lg:w-80 lg:shrink-0 lg:border-t-0 lg:border-l">
          {/* absolute from 1024 px: a long case list scrolls here and never stretches the map */}
          <div className="lg:absolute lg:inset-0 lg:overflow-y-auto">
            <CasesPanel cases={activeCases.data?.cases ?? null} failed={activeCases.failed} />
          </div>
        </aside>
      </div>
      <HospitalPanel id={selected?.kind === 'hospital' ? selected.id : null} onClose={() => setSelected(null)} />
      <FloodSpotPanel spot={spot} rain={rain.data} onClose={() => setSelected(null)} />
      <TunnelPanel tunnel={tunnel} onClose={() => setSelected(null)} />
    </section>
  )
}
