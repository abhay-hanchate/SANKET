import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { TFunction } from 'i18next'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { LngLatBounds, type GeoJSONSource, type Map as MlMap } from 'maplibre-gl'
import { CircleCheck, CornerUpRight, Hourglass, TriangleAlert, HelpCircle, LocateFixed, LocateOff, Navigation, Volume2, VolumeX, Wifi, WifiOff } from 'lucide-react'
import { CrewUpdate } from '@/components/CrewUpdate'
import { MumbaiMap } from '@/components/MumbaiMap'
import { Button } from '@/components/ui/button'
import { BASEMAP_SOURCES } from '@/lib/basemap'
import { useScreenSources } from '@/lib/data-sources-context'
import { DEST_SOURCE, ME_SOURCE, ROUTE_SOURCE, fetchDrive, sendDeadZone, type Chip, type DriveView, type Tunnel } from '@/lib/drive'
import { useGeolocation, type Fix, type GeoStatus } from '@/lib/geo'
import { distanceTo, offRoute, progress, segmentOf, signKey, type Instruction } from '@/lib/progress'
import { announcement, useVoice, type Said } from '@/lib/voice'
import { switchText } from '@/lib/switch'
import { useLive } from '@/lib/handshake'
import type { ScreenSource } from '@/lib/provenance'

const SOURCES: ScreenSource[] = [
  ...BASEMAP_SOURCES,
  { id: 'graphhopper', name: 'GraphHopper 11.1 routes on OpenStreetMap roads', kind: 'computed', url: 'https://www.graphhopper.com/open-source/', licence: 'Apache 2.0 (software); map data ODbL 1.0', usedForKey: 'dataSources.usedFor.routes' },
  { id: 'tomtom_flow', name: 'TomTom Traffic Flow API (flowSegmentData)', kind: 'live', url: 'https://developer.tomtom.com/traffic-api/documentation/traffic-flow/flow-segment-data', usedForKey: 'dataSources.usedFor.traffic' },
  { id: 'osm_tunnels', name: 'OpenStreetMap road tunnels (GraphHopper road_environment + SANKET tunnel file)', kind: 'real', url: 'https://www.openstreetmap.org/copyright', licence: 'ODbL 1.0', usedForKey: 'dataSources.usedFor.tunnels' },
  { id: 'tunnel_reports', name: 'SANKET tunnel signal reports (news, quoted)', kind: 'real', usedForKey: 'dataSources.usedFor.tunnelReports' },
  { id: 'device_geolocation', name: 'This device’s location (browser Geolocation API)', kind: 'live', usedForKey: 'dataSources.usedFor.devicePosition' },
  { id: 'sanket_events', name: 'SANKET event log (this system’s database)', kind: 'live', usedForKey: 'dataSources.usedFor.handshake' },
]
const STORE = 'sanket.driver.case'
const CHIP_STYLE: Record<Chip, string> = {
  confirmed: 'bg-green-800 text-white', waiting: 'bg-amber-300 text-black', rerouting: 'bg-red-800 text-white', not_asked: 'bg-slate-200 text-black',
}
const CHIP_ICON = { confirmed: CircleCheck, waiting: Hourglass, rerouting: CornerUpRight, not_asked: HelpCircle }
const ROUTE_COLOUR = '#0b5cad'
const REFRESH_MS = 60_000   // fresh route + traffic from the live position, in step with the 60 s ETA heartbeat
const TUNNEL_WARN_M = 1000   // our choice: warn (and tell the hospital) this far before a tunnel
const REROUTE_MIN_MS = 15_000  // off the route: ask again, but not more often than this

function drawMe(map: MlMap, fix: Fix | null) {
  const data: GeoJSON.FeatureCollection = { type: 'FeatureCollection', features: fix
    ? [{ type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: [fix.lon, fix.lat] } }] : [] }
  const src = map.getSource<GeoJSONSource>(ME_SOURCE)
  if (src) { src.setData(data); return }
  map.addSource(ME_SOURCE, { type: 'geojson', data })
  map.addLayer({ id: 'drive-me', type: 'circle', source: ME_SOURCE, paint: { 'circle-radius': 10, 'circle-color': '#15803d', 'circle-stroke-color': '#fff', 'circle-stroke-width': 3 } })
}

const LOC_STYLE: Record<GeoStatus, string> = { live: 'text-green-300', waiting: 'text-amber-300', denied: 'text-red-300', unavailable: 'text-red-300', unsupported: 'text-red-300' }

function useDistance() {
  const { t, i18n } = useTranslation()
  return (m: number) => m < 1000
    ? t('driver.m', { n: new Intl.NumberFormat(i18n.language).format(Math.round(m / 10) * 10) })
    : t('driver.km', { n: new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 1 }).format(m / 1000) })
}

/** S5.4: the next tunnel on the route within TUNNEL_WARN_M (inM = metres to its entry), or the one we are in (inM = null). */
function tunnelAhead(fix: Fix | null, view: DriveView | null): { t: Tunnel; inM: number | null } | null {
  const c = view?.route?.coordinates, ts = view?.route?.tunnels
  if (!fix || !c?.length || !ts?.length) return null
  const seg = segmentOf(fix, c)
  const tn = ts.find((x) => seg < x.to)
  if (!tn) return null
  if (seg >= tn.from) return { t: tn, inM: null }
  const d = distanceTo(fix, c, tn.from)
  return d != null && d <= TUNNEL_WARN_M ? { t: tn, inM: d } : null
}

function turnText(t: TFunction, i: Instruction): string {
  const action = t(signKey(i.sign) as 'driver.sign.other', { n: i.exit_number ?? '?' })
  return i.street_name && i.sign !== 4 ? t('driver.onto', { action, street: i.street_name }) : action
}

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

/** Distances for speech: words, not unit symbols ("380 metres", not "380 m"). */
function useSpokenDistance() {
  const { t } = useTranslation()
  return (m: number) => m < 1000 ? t('driver.say.m', { n: Math.round(m / 10) * 10 }) : t('driver.say.km', { n: Math.round(m / 100) / 10 })
}

export default function Driver() {
  const { t, i18n } = useTranslation()
  useScreenSources(SOURCES)
  const [params, setParams] = useSearchParams()
  const token = params.get('case') ?? localStorage.getItem(STORE)
  const [view, setView] = useState<DriveView | null>(null)
  const [err, setErr] = useState(false)
  const mapRef = useRef<MlMap | null>(null)
  const viewRef = useRef<DriveView | null>(null)

  const geo = useGeolocation(!!token)
  const fixRef = useRef<Fix | null>(null)
  const lastAsked = useRef(0)
  const seq = useRef(0)
  useEffect(() => { fixRef.current = geo.status === 'live' ? geo.fix : null }, [geo])

  const load = useCallback(() => {
    if (!token) return
    lastAsked.current = Date.now()
    const n = ++seq.current  // only the newest answer counts: an older pickup-based answer must not replace a live one
    fetchDrive(token, fixRef.current).then((v) => { if (n === seq.current) { setView(v); setErr(false) } }).catch((e: unknown) => { console.error(e); setErr(true) })
  }, [token])
  useEffect(load, [load])
  useEffect(() => { viewRef.current = view; if (mapRef.current) drawRoute(mapRef.current, view) }, [view])
  const prog = useMemo(() => geo.status === 'live' && geo.fix && view?.route?.coordinates?.length
    ? progress(geo.fix, view.route.coordinates, view.route.instructions ?? []) : null, [geo, view])
  const isOff = !!prog && offRoute(prog.offM, geo.fix?.accuracy ?? null)
  // first live fix, every REFRESH_MS, and when off the route: ask /drive again from the live position
  const hadDeviceView = view?.origin?.basis === 'device'
  useEffect(() => {
    if (geo.status !== 'live') return
    const since = Date.now() - lastAsked.current
    if (!hadDeviceView || since >= REFRESH_MS || (isOff && since >= REROUTE_MIN_MS)) load()
  }, [geo, hadDeviceView, isOff, load])
  useEffect(() => { if (mapRef.current) drawMe(mapRef.current, fixRef.current) }, [geo])
  const dist = useDistance()
  const sayDist = useSpokenDistance()
  const voice = useVoice(i18n.language)
  const said = useRef<Said>({ turn: null, near: false })
  const saidDest = useRef<string | null>(null)
  const { enabled: voiceOn, status: voiceStatus, speak } = voice
  // S5.4 tunnel ahead (or inside one): warn, say it once, tell the hospital once per tunnel (02 §6 pre-flush)
  const tunnel = useMemo(() => (geo.status === 'live' ? tunnelAhead(geo.fix, view) : null), [geo, view])
  const toldTunnel = useRef<Set<string>>(new Set())
  const [toldOk, setToldOk] = useState<Record<string, boolean>>({})
  useEffect(() => {
    if (!tunnel || !token) return
    const key = `${tunnel.t.from}`
    if (toldTunnel.current.has(key)) return
    toldTunnel.current.add(key)
    const rt = view?.route
    // seconds to the entry at this route's free-flow average speed (labelled an estimate on the hospital screen)
    const v = rt?.distance_km && rt.free_flow_min ? (rt.distance_km * 1000) / (rt.free_flow_min * 60) : null
    sendDeadZone(token, { tunnel_id: tunnel.t.osm?.id ?? null, name: tunnel.t.osm?.name ?? null, length_m: tunnel.t.length_m,
      entry_in_s: tunnel.inM == null ? 0 : v ? Math.round(tunnel.inM / v) : null, time_in_s: tunnel.t.time_s })
      .then(() => setToldOk((o) => ({ ...o, [key]: true })))
      .catch((e: unknown) => { console.error(e); setToldOk((o) => ({ ...o, [key]: false })) })
    if (voiceOn) speak(tunnel.inM == null ? t('driver.tunnel.sayIn') : t('driver.tunnel.sayAhead', { d: sayDist(tunnel.inM) }))
  }, [tunnel, token, view, voiceOn, speak, t, sayDist])

  // S6.1 re-routed to the standby (or no standby): say it once per switch
  // undefined = no answer from /drive yet; an old switch already there at load is shown, not spoken
  const saidSwitch = useRef<string | null | undefined>(undefined)
  useEffect(() => {
    if (!view) return
    const at = view.switch?.at ?? null
    if (saidSwitch.current === undefined) { saidSwitch.current = at; return }
    if (!view.switch || at === saidSwitch.current) return
    saidSwitch.current = at
    if (voiceOn) speak(switchText(t, view.switch), true)
  }, [view, voiceOn, speak, t])

  // destination first: it resets the turn memory, and is said before the first turn
  useEffect(() => {
    const d = view?.destination?.name ?? null
    if (!d || d === saidDest.current) return
    saidDest.current = d
    said.current = { turn: null, near: false }  // new destination: new turns
    if (voiceOn) speak(t('driver.say.goTo', { name: d }))
  }, [view, voiceOn, speak, t])
  useEffect(() => {
    const a = announcement(said.current, prog)
    if (!a || !prog?.next) return
    said.current = a.said
    if (!voiceOn) return
    const turn = turnText(t, prog.next)
    if (a.kind === 'now') speak(t('driver.say.now', { turn }), true)
    else speak(t('driver.say.ahead', { d: sayDist(prog.toNextM ?? 0), turn }))
  }, [prog, voiceOn, speak, t, sayDist])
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
          <button type="button" aria-pressed={voiceOn} onClick={() => {
              const on = !voiceOn
              if (on) { said.current = { turn: null, near: false }; saidDest.current = null; speak(t('driver.say.on')) }  // say the destination and current turn again
              voice.setEnabled(on)
            }}
            className={`inline-flex min-h-12 items-center gap-2 rounded-md border-2 px-4 text-lg font-semibold ${voiceOn ? 'border-white bg-white text-black' : 'border-slate-400 text-white'}`}>
            {voiceOn ? <Volume2 aria-hidden className="size-6" /> : <VolumeX aria-hidden className="size-6" />}{voiceOn ? t('driver.voice.on') : t('driver.voice.off')}
          </button>
          <span className={`ms-auto flex items-center gap-1 text-base ${live ? 'text-green-300' : 'text-amber-300'}`}>
            {live ? <Wifi aria-hidden className="size-5" /> : <WifiOff aria-hidden className="size-5" />}{live ? t('hospitalScreen.live') : t('hospitalScreen.offline')}
          </span>
        </div>
        <p className={`flex items-center gap-2 text-base ${LOC_STYLE[geo.status]}`} aria-live="polite">
          {geo.status === 'live' ? <LocateFixed aria-hidden className="size-5" /> : <LocateOff aria-hidden className="size-5" />}
          {geo.status === 'live' ? (geo.fix?.accuracy != null ? t('driver.loc.live', { m: Math.round(geo.fix.accuracy) }) : t('driver.loc.liveNoAcc')) : t(`driver.loc.${geo.status}`)}
          {prog ? <span className="ms-auto font-semibold text-white">{t('driver.left', { d: dist(prog.remainingM) })}</span> : null}
        </p>
        {voiceOn && voiceStatus !== 'ready' ? <p role="status" className="text-base text-amber-300">{t(`driver.voice.${voiceStatus}`, { lang: t(`language.${i18n.language as 'en'}`) })}</p> : null}
        {view?.origin?.basis === 'pickup' ? <p className="text-sm text-slate-300">{t('driver.fromPickup')}</p> : null}
        {err ? <p role="alert" className="text-base text-amber-300">{t('driver.loadError')}</p> : null}
      </div>
      {view?.switch && view.hold?.chip !== 'confirmed' ? (
        <div role="alert" className="flex items-start gap-3 border-b-4 border-black bg-red-800 p-3 text-white sm:p-4">
          <CornerUpRight aria-hidden className="size-9 shrink-0" />
          <p className="text-2xl font-bold leading-tight">{switchText(t, view.switch)}</p>
        </div>
      ) : null}
      {prog?.next ? (
        <div className="flex items-center gap-3 border-b-4 border-black bg-white p-3 sm:p-4" aria-live="polite">
          <Navigation aria-hidden className="size-10 shrink-0" />
          <p className="text-2xl font-bold leading-tight sm:text-3xl">
            <span className="me-2 text-blue-900">{t('driver.inDist', { d: dist(prog.toNextM ?? 0) })}</span>
            <span>{turnText(t, prog.next)}</span>
            <span className="block text-sm font-normal text-slate-600">{t('driver.turnSource')}</span>
          </p>
        </div>
      ) : null}
      {tunnel ? (
        <div role="alert" className="flex items-start gap-3 border-b-4 border-black bg-amber-300 p-3 text-black sm:p-4">
          <TriangleAlert aria-hidden className="size-9 shrink-0" />
          <div className="flex flex-col gap-1">
            <p className="text-2xl font-bold leading-tight">
              {tunnel.inM == null ? t('driver.tunnel.inside') : t('driver.tunnel.ahead', { d: dist(tunnel.inM) })}
              {' '}<span>{tunnel.t.osm?.name ?? t('driver.tunnel.unnamed')} · {dist(tunnel.t.length_m)}</span>
            </p>
            <p className="text-lg">{(() => {
              const rep = tunnel.t.osm?.signal?.reports?.find((r) => r.finding === 'no_signal_reported')
              return rep ? t('driver.tunnel.noSignalReported', { date: rep.reported_on }) : t('driver.tunnel.signalUnknown')
            })()}</p>
            <p className="text-lg font-semibold">{toldOk[`${tunnel.t.from}`] === true ? t('driver.tunnel.told') : toldOk[`${tunnel.t.from}`] === false ? t('driver.tunnel.notTold') : t('driver.tunnel.telling')}</p>
          </div>
        </div>
      ) : null}
      <CrewUpdate token={token} current={view?.condition ?? null} />
      {isOff ? <p role="status" className="bg-amber-300 p-2 text-lg font-semibold text-black">{t('driver.offRoute')}</p> : null}
      <div className="relative min-h-[50vh] flex-1">
        <div className="absolute inset-0"><MumbaiMap onLoad={(m) => { mapRef.current = m; drawRoute(m, viewRef.current); drawMe(m, fixRef.current) }} /></div>
      </div>
    </section>
  )
}
