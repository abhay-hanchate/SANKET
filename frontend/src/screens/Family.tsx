import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'
import { CircleCheck, CornerUpRight, Hourglass, HelpCircle, MapPinned, Phone, TriangleAlert, Wifi, WifiOff } from 'lucide-react'
import { Button } from '@/components/ui/button'
import type { Switch } from '@/lib/cases'
import { useScreenSources } from '@/lib/data-sources-context'
import { useTime } from '@/lib/format'
import { useLive } from '@/lib/handshake'
import type { ScreenSource } from '@/lib/provenance'

/** S7.1 family page (plan.md screen 4): opened from the SMS link /family/<token>. No diagnosis, no payment text. */
type Sourced = { value: string; source: string; url: string | null } | null
type Answer = 'confirmed' | 'waiting' | 'rerouting' | 'not_asked'
type FamilyView = {
  case_token: string
  case_status: string
  hospital: { id: string; name: string; lat: number; lon: number; location_from: string; address: Sourced; phone: Sourced } | null
  answer: Answer | null
  eta: { range_min: [number, number] | null; basis: string | null; at: string } | null
  switch: Switch | null
  dead_zone: { expected_back_at: string } | null
}

const SOURCES: ScreenSource[] = [
  { id: 'osm', name: 'Hospital record (OpenStreetMap and public hospital lists, linked per value)', kind: 'real', url: 'https://www.openstreetmap.org/copyright', licence: 'ODbL 1.0', usedForKey: 'dataSources.usedFor.hospitalsOsm' },
  { id: 'sanket_events', name: 'Goldline event log (this system’s database)', kind: 'live', usedForKey: 'dataSources.usedFor.handshake' },
  { id: 'graphhopper', name: 'GraphHopper 11.1 routes on OpenStreetMap roads', kind: 'computed', url: 'https://www.graphhopper.com/open-source/', licence: 'Apache 2.0 (software); map data ODbL 1.0', usedForKey: 'dataSources.usedFor.eta' },
  { id: 'tomtom_flow', name: 'TomTom Traffic Flow API (flowSegmentData)', kind: 'live', url: 'https://developer.tomtom.com/traffic-api/documentation/traffic-flow/flow-segment-data', usedForKey: 'dataSources.usedFor.traffic' },
]
const STYLE: Record<Answer, string> = { confirmed: 'bg-green-800 text-white', waiting: 'bg-amber-300 text-black', rerouting: 'bg-red-800 text-white', not_asked: 'bg-slate-200 text-black' }
const ICON = { confirmed: CircleCheck, waiting: Hourglass, rerouting: CornerUpRight, not_asked: HelpCircle }
const STEPS = ['emergency', 'documents', 'noFollow', 'keepOpen'] as const

async function fetchFamily(token: string): Promise<FamilyView> {
  const r = await fetch(`/api/family/${encodeURIComponent(token)}`)
  if (r.status === 404) throw new Error('not_found')
  if (!r.ok) throw new Error(`/api/family: HTTP ${r.status}`)
  return (await r.json()) as FamilyView
}

/** Google Maps URLs, directions action (no API key): developers.google.com/maps/documentation/urls/get-started */
const mapsUrl = (lat: number, lon: number) => `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(`${lat},${lon}`)}`

function TokenEntry() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const [v, setV] = useState('')
  return (
    <form className="mx-auto flex w-full max-w-md flex-col gap-3 p-6" onSubmit={(e) => { e.preventDefault(); if (v.trim()) void nav(`/family/${v.trim().toUpperCase()}`) }}>
      <label className="flex flex-col gap-2 text-lg font-medium">{t('family.enterToken')}
        <input className="min-h-14 rounded-md border px-3 token text-2xl" value={v} onChange={(e) => setV(e.target.value)} placeholder="C-XXXXXX" autoCapitalize="characters" />
      </label>
      <Button type="submit" className="min-h-14 text-lg">{t('family.open')}</Button>
    </form>
  )
}

function SourceLink({ s }: { s: Sourced }) {
  const { t } = useTranslation()
  if (!s) return null
  return s.url ? <a className="inline-flex min-h-12 items-center text-sm text-blue-800 underline" href={s.url} target="_blank" rel="noreferrer">{t('family.source', { source: s.source })}</a>
    : <span className="text-sm text-muted-foreground">{t('family.source', { source: s.source })}</span>
}

export default function Family() {
  const { t } = useTranslation()
  const time = useTime()
  useScreenSources(SOURCES)
  const { token } = useParams()
  const [v, setV] = useState<FamilyView | null>(null)
  const [err, setErr] = useState<'not_found' | 'load' | null>(null)
  const load = useCallback(() => {
    if (!token) return
    fetchFamily(token).then((d) => { setV(d); setErr(null) })
      .catch((e: unknown) => { console.error(e); setErr(e instanceof Error && e.message === 'not_found' ? 'not_found' : 'load') })
  }, [token])
  useEffect(load, [load])
  const live = useLive(token ? `/ws/case/${encodeURIComponent(token)}` : null, load)

  if (!token) return <TokenEntry />
  if (err === 'not_found') return <p role="alert" className="p-6 text-xl">{t('family.notFound', { token })}</p>

  const h = v?.hospital
  const answer: Answer = v?.answer ?? 'not_asked'
  const Icon = ICON[answer]
  const r = v?.eta?.range_min
  return (
    <section className="mx-auto flex w-full max-w-2xl flex-col gap-4 p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="token text-base">{token}</span>
        <span className={`flex items-center gap-1 text-base ${live ? 'text-green-800' : 'text-amber-800'}`}>
          {live ? <Wifi aria-hidden className="size-5" /> : <WifiOff aria-hidden className="size-5" />}{live ? t('hospitalScreen.live') : t('hospitalScreen.offline')}
        </span>
      </div>
      {err === 'load' ? <p role="alert" className="text-lg text-amber-800">{t('family.loadError')}</p> : null}
      {!v ? <p className="text-xl">{t('hospital.loading')}</p> : !h ? <p className="text-2xl font-bold">{t('family.noHospital')}</p> : (
        <>
          <div className="flex flex-col gap-2">
            <p className="text-lg">{t('family.takenTo')}</p>
            <h1 className="text-3xl font-bold leading-tight">{h.name}</h1>
            <span className={`inline-flex min-h-11 w-fit items-center gap-2 rounded-full px-4 text-lg font-semibold ${STYLE[answer]}`}>
              <Icon aria-hidden className="size-6" />{t(`family.answer.${answer}`)}
            </span>
          </div>
          {v.switch ? (
            <p className="flex items-start gap-2 rounded-md border-2 border-red-800 bg-red-50 p-3 text-lg font-semibold text-red-950">
              <CornerUpRight aria-hidden className="size-6 shrink-0" />
              {v.switch.to ? t('family.switched', { from: v.switch.from.name ?? t('dataSources.unknown'), to: v.switch.to.name ?? t('dataSources.unknown') })
                : t('family.switchPending', { from: v.switch.from.name ?? t('dataSources.unknown') })}
            </p>
          ) : null}
          <div className="rounded-md border p-3">
            <p className="text-2xl font-bold">
              {r ? (r[0] === r[1] ? t('family.etaOne', { a: r[0] }) : t('family.eta', { a: r[0], b: r[1] })) : t('family.etaUnknown')}
            </p>
            {v.eta ? <p className="text-base text-muted-foreground">
              {t(v.eta.basis === 'ambulance_position' ? 'family.basisLive' : 'family.basisPickup')} · {t('incoming.updated', { time: time(v.eta.at) })}
            </p> : <p className="text-base text-muted-foreground">{t('family.etaWhen')}</p>}
            {v.dead_zone ? <p className="mt-2 flex items-center gap-2 text-lg text-amber-900"><TriangleAlert aria-hidden className="size-6" />{t('family.tunnel', { time: time(v.dead_zone.expected_back_at) })}</p> : null}
          </div>
          <a href={mapsUrl(h.lat, h.lon)} target="_blank" rel="noreferrer"
            className="inline-flex min-h-14 items-center justify-center gap-2 rounded-md bg-blue-800 px-5 text-xl font-bold text-white">
            <MapPinned aria-hidden className="size-7" />{t('family.openMaps')}
          </a>
          <dl className="flex flex-col gap-3 text-lg">
            <div><dt className="font-semibold">{t('family.address')}</dt>
              <dd lang={h.address ? 'en' : undefined}>{h.address?.value ?? t('dataSources.unknown')} <SourceLink s={h.address} /></dd></div>
            <div><dt className="font-semibold">{t('family.phone')}</dt>
              <dd>{h.phone ? <a className="inline-flex min-h-12 items-center gap-2 font-semibold text-blue-800 underline" href={`tel:${h.phone.value.replace(/[^\d+]/g, '')}`}><Phone aria-hidden className="size-5" />{h.phone.value}</a> : t('dataSources.unknown')} <SourceLink s={h.phone} /></dd></div>
          </dl>
          <div>
            <h2 className="mb-2 text-xl font-bold">{t('family.whatToDo')}</h2>
            <ol className="list-decimal space-y-2 ps-6 text-lg">{STEPS.map((s) => <li key={s}>{t(`family.steps.${s}`)}</li>)}</ol>
          </div>
        </>
      )}
    </section>
  )
}
