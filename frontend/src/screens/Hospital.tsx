import { useCallback, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { BellRing, Check, Hourglass, Search, Wifi, WifiOff, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { VITALS } from '@/lib/cases'
import { useScreenSources } from '@/lib/data-sources-context'
import { DECLINE_REASONS, fetchInbox, sendHandshake, useLive, useSecondsLeft, type DeclineReason, type InboxItem } from '@/lib/handshake'
import { fetchHospitals, type HospitalProps } from '@/lib/hospitals'
import type { ScreenSource } from '@/lib/provenance'

const SOURCES: ScreenSource[] = [
  { id: 'crew_input', name: 'Ambulance crew input (case form)', kind: 'live', usedForKey: 'dataSources.usedFor.holdCard' },
  { id: 'sanket_events', name: 'SANKET event log (this system’s database)', kind: 'live', usedForKey: 'dataSources.usedFor.handshake' },
  { id: 'osm', name: 'OpenStreetMap hospitals', kind: 'real', url: 'https://www.openstreetmap.org/copyright', licence: 'ODbL 1.0', usedForKey: 'dataSources.usedFor.hospitalsOsm' },
]
const STORE = 'sanket.hospitalScreen'
const MATCHES = 8

/** Pick which hospital this screen belongs to. Kept in the URL (?id=) and on this device. */
function Picker({ onPick }: { onPick: (h: HospitalProps) => void }) {
  const { t } = useTranslation()
  const [all, setAll] = useState<HospitalProps[] | null>(null)
  const [err, setErr] = useState(false)
  const [q, setQ] = useState('')
  useEffect(() => {
    const ac = new AbortController()
    fetchHospitals(ac.signal).then((fc) => setAll(fc.features.map((f) => f.properties)))
      .catch((e: unknown) => { if (!ac.signal.aborted) { console.error(e); setErr(true) } })
    return () => ac.abort()
  }, [])
  const hits = useMemo(() => {
    const s = q.trim().toLowerCase()
    return s.length < 2 || !all ? [] : all.filter((h) => h.name.toLowerCase().includes(s)).slice(0, MATCHES)
  }, [q, all])
  return (
    <div className="flex flex-col gap-3">
      <label className="flex flex-col gap-1 text-base font-medium">
        {t('hospitalScreen.pick')}
        <span className="flex items-center gap-2 rounded-md border px-3">
          <Search aria-hidden className="size-5" />
          <input className="min-h-12 w-full bg-transparent text-base outline-none" value={q} onChange={(e) => setQ(e.target.value)}
            placeholder={t('hospitalScreen.searchHint')} />
        </span>
      </label>
      {err ? <p role="alert" className="text-base text-amber-900">{t('hospital.listError')}</p> : null}
      <ul className="flex flex-col gap-2">
        {hits.map((h) => (
          <li key={h.id}><Button type="button" variant="outline" className="min-h-12 w-full justify-start text-left text-base" onClick={() => onPick(h)}>
            <span lang="en">{h.name}</span></Button></li>
        ))}
      </ul>
    </div>
  )
}

function Countdown({ deadline }: { deadline: string | null }) {
  const { t } = useTranslation()
  const left = useSecondsLeft(deadline)
  if (left == null) return null
  const urgent = left <= 30
  return (
    <p role="timer" aria-live="off" className={`flex items-center gap-2 text-2xl font-bold ${urgent ? 'text-red-800' : ''}`}>
      <Hourglass aria-hidden className="size-6" />
      {left > 0 ? t('hospitalScreen.secondsLeft', { s: left }) : t('hospitalScreen.timeUp')}
    </p>
  )
}

function RequestCard({ r, onAnswer, busy }: { r: InboxItem; onAnswer: (event: 'accepted' | 'declined' | 'cannot_take', reason?: DeclineReason) => void; busy: boolean }) {
  const { t } = useTranslation()
  const [declining, setDeclining] = useState(false)
  const hold = r.state === 'hold_pending'
  const c = r.card
  const unknown = t('dataSources.unknown')
  return (
    <li className={`flex flex-col gap-3 rounded-lg border-2 p-4 ${hold ? 'border-red-800 bg-red-50' : 'border-[#0b5cad] bg-blue-50'}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-2 text-lg font-semibold">
          <BellRing aria-hidden className="size-6" />{hold ? t('hospitalScreen.hold') : t('hospitalScreen.headsUp')}
        </span>
        <span className="font-mono text-base">{c.case_token}</span>
      </div>
      <p className="text-2xl font-bold">{c.condition ? t(`condition.${c.condition}`, { defaultValue: c.condition }) : unknown}</p>
      {hold ? (
        <>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-base sm:grid-cols-3">
            <div><dt className="text-sm text-muted-foreground">{t('newCase.ageBand')}</dt><dd>{c.age_band ? t(`ageBand.${c.age_band}`, { defaultValue: c.age_band }) : unknown}</dd></div>
            <div><dt className="text-sm text-muted-foreground">{t('newCase.sex')}</dt><dd>{c.sex ? t(`sex.${c.sex}`, { defaultValue: c.sex }) : unknown}</dd></div>
            {VITALS.map((v) => (
              <div key={v.key}><dt className="text-sm text-muted-foreground">{t(`vital.${v.key}`)}</dt><dd>{c.vitals?.[v.key] ?? unknown}</dd></div>
            ))}
          </dl>
          <Countdown deadline={r.deadline} />
          <p className="text-sm">{t('hospitalScreen.silenceRule')}</p>
        </>
      ) : <p className="text-base">{t('hospitalScreen.headsUpNote')}</p>}
      {declining ? (
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-1 text-base font-semibold">{t('hospitalScreen.why')}</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {DECLINE_REASONS.map((reason) => (
              <Button key={reason} type="button" variant="outline" className="min-h-12 text-base" disabled={busy}
                onClick={() => onAnswer(hold ? 'declined' : 'cannot_take', reason)}>{t(`declineReason.${reason}`)}</Button>
            ))}
          </div>
          <Button type="button" variant="ghost" className="min-h-12 text-base" onClick={() => setDeclining(false)}>{t('hospitalScreen.back')}</Button>
        </fieldset>
      ) : (
        <div className="flex flex-wrap gap-2">
          {hold ? (
            <Button type="button" className="min-h-14 flex-1 bg-green-800 text-lg hover:bg-green-900" disabled={busy} onClick={() => onAnswer('accepted')}>
              <Check aria-hidden className="size-6" />{t('hospitalScreen.accept')}
            </Button>
          ) : null}
          <Button type="button" variant="outline" className="min-h-14 flex-1 border-red-800 text-lg text-red-900" disabled={busy} onClick={() => setDeclining(true)}>
            <X aria-hidden className="size-6" />{hold ? t('hospitalScreen.decline') : t('hospitalScreen.cannotTake')}
          </Button>
        </div>
      )}
    </li>
  )
}

export default function Hospital() {
  const { t } = useTranslation()
  useScreenSources(SOURCES)
  const [params, setParams] = useSearchParams()
  const id = params.get('id') ?? localStorage.getItem(`${STORE}.id`)
  const name = params.get('name') ?? localStorage.getItem(`${STORE}.name`)
  const [items, setItems] = useState<InboxItem[] | null>(null)
  const [err, setErr] = useState(false)
  const [busy, setBusy] = useState(false)
  const [last, setLast] = useState<string | null>(null)

  const load = useCallback(() => {
    if (!id) return
    fetchInbox(id).then((d) => { setItems(d.requests); setErr(false) }).catch((e: unknown) => { console.error(e); setErr(true) })
  }, [id])
  useEffect(load, [load])
  const live = useLive(id ? `/ws/hospital/${encodeURI(id)}` : null, load)

  const pick = (h: HospitalProps) => {
    localStorage.setItem(`${STORE}.id`, h.id)
    localStorage.setItem(`${STORE}.name`, h.name)
    setItems(null)
    setParams({ id: h.id, name: h.name })
  }
  const answer = (r: InboxItem) => (event: 'accepted' | 'declined' | 'cannot_take', reason?: DeclineReason) => {
    setBusy(true)
    sendHandshake(r.case_token, r.hospital_id, event, reason)
      .then(() => { setLast(t(`hospitalScreen.sent_${event}`, { token: r.case_token })); load() })
      .catch((e: unknown) => { console.error(e); setLast(t('hospitalScreen.sendError')); load() })
      .finally(() => setBusy(false))
  }

  return (
    <section className="mx-auto flex w-full max-w-3xl flex-col gap-4 p-4">
      <h1 className="text-2xl font-semibold">{t('hospitalScreen.title')}</h1>
      {!id ? <Picker onPick={pick} /> : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-lg font-semibold" lang="en">{name ?? id}</p>
            <span className="flex items-center gap-2">
              <span className={`flex items-center gap-1 text-base ${live ? 'text-green-800' : 'text-amber-900'}`}>
                {live ? <Wifi aria-hidden className="size-5" /> : <WifiOff aria-hidden className="size-5" />}
                {live ? t('hospitalScreen.live') : t('hospitalScreen.offline')}
              </span>
              <Button type="button" variant="outline" className="min-h-12 text-base" onClick={() => { localStorage.removeItem(`${STORE}.id`); localStorage.removeItem(`${STORE}.name`); setParams({}) }}>
                {t('hospitalScreen.change')}
              </Button>
            </span>
          </div>
          {last ? <p role="status" className="rounded-md border p-2 text-base">{last}</p> : null}
          {err ? <p role="alert" className="text-base text-amber-900">{t('hospitalScreen.loadError')}</p> : null}
          {items == null && !err ? <p role="status" className="text-base">{t('hospital.loading')}</p> : null}
          {items?.length === 0 ? <p className="text-lg text-muted-foreground">{t('hospitalScreen.none')}</p> : null}
          <ul className="flex flex-col gap-3">
            {items?.map((r) => <RequestCard key={`${r.case_token}-${r.state ?? ''}`} r={r} onAnswer={answer(r)} busy={busy} />)}
          </ul>
        </>
      )}
    </section>
  )
}
