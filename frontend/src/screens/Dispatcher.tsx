import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { Map as MlMap } from 'maplibre-gl'
import { HospitalPanel } from '@/components/HospitalPanel'
import { MapLegend } from '@/components/MapLegend'
import { MumbaiMap } from '@/components/MumbaiMap'
import { addHospitalLayer } from '@/components/hospitalLayer'
import { BASEMAP_SOURCES } from '@/lib/basemap'
import { useScreenSources } from '@/lib/data-sources-context'
import { fetchHospitals, type HospitalCollection } from '@/lib/hospitals'
import type { ScreenSource } from '@/lib/provenance'

const USED_FOR: Record<string, string> = {
  osm: 'dataSources.usedFor.hospitalsOsm',
  living_atlas: 'dataSources.usedFor.hospitalsLivingAtlas',
  curated: 'dataSources.usedFor.hospitalCapabilities',
}

/** Dispatcher / Coordination Desk (plan.md screen 1). S2.1 base map, S2.2 hospitals. */
export default function Dispatcher() {
  const { t } = useTranslation()
  const [map, setMap] = useState<MlMap | null>(null)
  const [hospitals, setHospitals] = useState<HospitalCollection | null>(null)
  const [loadError, setLoadError] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)

  useEffect(() => {
    const ac = new AbortController()
    fetchHospitals(ac.signal)
      .then(setHospitals)
      .catch((e: unknown) => { if (!ac.signal.aborted) { console.error(e); setLoadError(true) } })
    return () => ac.abort()
  }, [])

  useEffect(() => {
    if (!map || !hospitals) return
    return addHospitalLayer(map, hospitals, setSelected)
  }, [map, hospitals])

  const sources = useMemo<ScreenSource[]>(() => [
    ...BASEMAP_SOURCES,
    ...(hospitals?.provenance.inputs ?? []).map((p) => ({ ...p, usedForKey: USED_FOR[p.id] ?? 'dataSources.usedFor.hospitalsOsm' })),
  ], [hospitals])
  useScreenSources(sources)

  const counts = hospitals
    ? { known: hospitals.features.filter((f) => f.properties.n_caps > 0).length,
        unknown: hospitals.features.filter((f) => f.properties.n_caps === 0).length }
    : null

  return (
    <section className="flex flex-1 flex-col">
      <h1 className="px-3 py-2 text-2xl font-semibold">{t('dispatcher.title')}</h1>
      {loadError ? (
        <p role="alert" className="mx-3 mb-2 rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">
          {t('hospital.listError')}
        </p>
      ) : null}
      <div className="relative min-h-[60svh] flex-1">
        {/* wrapper: maplibre-gl.css sets the map container to position:relative */}
        <div className="absolute inset-0">
          <MumbaiMap className="h-full w-full" onLoad={setMap} />
        </div>
        <div className="absolute left-2 top-2 z-10 max-w-[70%]">
          <MapLegend counts={counts} />
        </div>
      </div>
      <HospitalPanel id={selected} onClose={() => setSelected(null)} />
    </section>
  )
}
