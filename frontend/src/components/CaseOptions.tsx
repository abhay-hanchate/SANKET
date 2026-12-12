import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleCheck, CircleHelp, Clock, CloudRain, Navigation, ShieldCheck, TriangleAlert } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { sendHandshake, useLive, useSecondsLeft, type DestinationMsg, type HsStatus } from '@/lib/handshake'
import { chooseDestination, fetchCaseRoutes, type Bypass, type CaseRoutes, type Chosen, type RoutedCandidate } from '@/lib/cases'

/** Drive time as a range ("14–19 min"); free-flow only when traffic is unknown, labelled as such. */
export function DriveTime({ r }: { r: RoutedCandidate['route'] }) {
  const { t } = useTranslation()
  if (r.error) return <span>{t('options.noRoute')}</span>
  if (r.range_min) {
    const [a, b] = r.range_min
    return <span className="font-semibold">{a === b ? t('options.single', { a }) : t('options.range', { a, b })}</span>
  }
  return <span>{t('options.trafficUnknown', { m: r.free_flow_min == null ? '?' : Math.round(r.free_flow_min) })}</span>
}

type Pick = (c: RoutedCandidate) => void

function Reason({ c }: { c: RoutedCandidate }) {
  const { t } = useTranslation()
  const r = c.reason
  if (!r) return null
  const caps = (l: string[]) => l.map((m) => t(`capability.${m}`, { defaultValue: m })).join(', ')
  const main = r.tier === 1 ? t('options.reason1') : r.tier === 2 ? (r.stabilise_first ? t('options.reasonStab') : t('options.reason2', { caps: caps(r.confirmed) || '—' })) : t('options.reason3', { caps: caps(r.missing) })
  return <span className="block text-sm">{main}{r.fastest_in_tier && r.range_min ? ` · ${t('options.fastest')}` : ''}</span>
}

const TIER_STYLE = { 1: 'border-green-800 bg-green-50 text-green-950', 2: 'border-[#1D3FAF] bg-blue-50 text-blue-950', 3: 'border-slate-600 bg-slate-100 text-slate-900' } as const

function Row({ c, onPick, busy, card }: { c: RoutedCandidate; onPick?: Pick; busy?: boolean; card?: boolean }) {
  const { t } = useTranslation()
  const ok = c.gate === 'confirmed'
  return (
    <li className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 ${card ? 'border-2 shadow-sm' : ''}`}>
      {c.tier ? (
        <span className="flex w-full items-center gap-2">
          {c.rank && card ? <span className="text-lg font-bold">#{c.rank}</span> : null}
          <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-sm font-semibold ${TIER_STYLE[c.tier]}`}>
            <ShieldCheck aria-hidden className="size-4" />{t(`options.tier${c.tier}`)}
          </span>
        </span>
      ) : null}
      <span className="flex min-w-0 items-center gap-2">
        {ok ? <CircleCheck aria-hidden className="size-5 shrink-0 text-[#1D3FAF]" /> : <CircleHelp aria-hidden className="size-5 shrink-0 text-slate-600" />}
        <span className="min-w-0">
          <span className="block text-base font-semibold" lang="en">{c.name}</span>
          <span className="block text-sm text-muted-foreground">
            {c.reason ? '' : ok ? t('options.confirmed') : t('options.unconfirmed', { caps: c.missing.map((m) => t(`capability.${m}`, { defaultValue: m })).join(', ') })}
            {c.route.distance_km != null ? `${c.reason ? '' : ' · '}${t('options.km', { km: c.route.distance_km })}` : ''}
          </span>
          <Reason c={c} />
        </span>
      </span>
      <span className="flex items-center gap-1.5 text-base"><Clock aria-hidden className="size-5" /><DriveTime r={c.route} /></span>
      {c.route.flood_avoided?.length ? (
        <span className="flex w-full items-center gap-1.5 text-sm text-[#1D3FAF]"><CloudRain aria-hidden className="size-4 shrink-0" />{t('options.floodAvoided', { spots: c.route.flood_avoided.join(', ') })}</span>
      ) : null}
      {c.route.flood_not_avoided?.length ? (
        <span className="flex w-full items-center gap-1.5 text-sm font-semibold text-amber-900"><TriangleAlert aria-hidden className="size-4 shrink-0" />{t('options.floodNotAvoided', { spots: c.route.flood_not_avoided.join(', ') })}</span>
      ) : null}
      {onPick ? (
        <Button type="button" className="min-h-12 w-full text-base sm:w-auto" variant={card && c.rank === 1 ? 'default' : 'outline'} disabled={busy} onClick={() => onPick(c)}>
          <Navigation aria-hidden className="size-5" />{t('options.sendHere')}
        </Button>
      ) : null}
    </li>
  )
}

function BypassNote({ b }: { b: Bypass }) {
  const { t } = useTranslation()
  return (
    <div className="rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">
      <p className="flex items-start gap-2"><TriangleAlert aria-hidden className="mt-0.5 size-5 shrink-0" />
        {b.nearest_gate === 'confirmed' ? t('options.bypassClosed', { name: b.nearest_name, extra: b.extra_min })
          : t('options.bypass', { name: b.nearest_name, extra: b.extra_min, gate: t(`options.gate_${b.nearest_gate}`, { defaultValue: b.nearest_gate }) })}
      </p>
      <p className="text-sm">{b.threshold
        ? t('options.bypassThreshold', { m: b.threshold.minutes, source: b.threshold.source, verdict: t(b.within_threshold ? 'options.within' : 'options.over') })
        : t('options.bypassNoThreshold')}</p>
    </div>
  )
}

function HoldStatus({ h, name }: { h: HsStatus | 'error'; name: string }) {
  const { t } = useTranslation()
  const left = useSecondsLeft(h !== 'error' && h.state === 'hold_pending' ? h.deadline : null)
  if (h === 'error') return <p role="alert" className="text-base text-amber-900">{t('hold.error')}</p>
  const style = h.state === 'accepted' ? 'border-green-800 bg-green-50 text-green-950' : h.state === 'hold_pending' ? 'border-[#1D3FAF] bg-blue-50 text-blue-950' : 'border-red-800 bg-red-50 text-red-950'
  const Icon = h.state === 'accepted' ? CircleCheck : h.state === 'hold_pending' ? Clock : TriangleAlert
  const text = h.state === 'accepted' ? t('hold.accepted', { name }) : h.state === 'declined' ? t('hold.declined', { name, reason: t(`declineReason.${h.reason ?? 'other'}`) })
    : h.state === 'timeout' ? t('hold.timeout', { name }) : t('hold.sent', { name })
  return (
    <p role="status" aria-live="polite" className={`flex items-center gap-2 rounded-md border-2 p-2 text-base font-semibold ${style}`}>
      <Icon aria-hidden className="size-5 shrink-0" />{text}{left != null ? ` · ${t('hospitalScreen.secondsLeft', { s: left })}` : ''}
    </p>
  )
}

/** S3.3: every shortlisted hospital with its live drive-time range. S3.5: tiered top-3 cards with reasons, bypass check, one-tap override. */
export function CaseOptions({ token }: { token: string }) {
  const { t } = useTranslation()
  const [state, setState] = useState<{ status: 'loading' } | { status: 'error' } | { status: 'ok'; data: CaseRoutes }>({ status: 'loading' })
  useEffect(() => {
    const ac = new AbortController()
    fetchCaseRoutes(token, ac.signal)
      .then((data) => setState({ status: 'ok', data }))
      .catch((e: unknown) => { if (!ac.signal.aborted) { console.error(e); setState({ status: 'error' }) } })
    return () => ac.abort()
  }, [token])
  const [chosen, setChosen] = useState<Chosen | null>(null)
  const chosenRef = useRef<string | null>(null)
  useEffect(() => { chosenRef.current = chosen?.destination_hospital_id ?? null }, [chosen])
  const [busy, setBusy] = useState(false)
  const [chooseErr, setChooseErr] = useState(false)
  const [hold, setHold] = useState<HsStatus | 'error' | null>(null)
  const [reroute, setReroute] = useState<DestinationMsg | null>(null)
  useLive(`/ws/case/${encodeURIComponent(token)}`, (m) => {
    if (m.type === 'destination') {
      // decline/timeout: the server already moved the case to the standby (Never-Wait); follow it here
      setReroute(m)
      if (m.to) { const to = m.to; setChosen((c) => (c ? { ...c, destination_hospital_id: to, standby_hospital_id: null } : c)); setHold(null) }
      return
    }
    if (m.type !== 'handshake') return
    setHold((h) => (h === 'error' ? h : h == null || h.hospital_id === m.hospital_id || (chosenRef.current === m.hospital_id) ? m : h))
  })

  if (state.status === 'loading') return <p role="status" className="text-base">{t('options.loading')}</p>
  if (state.status === 'error') return <p role="alert" className="rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">{t('options.error')}</p>
  const d = state.data
  const nameOf = (id: string) => [...(d.ranked ?? []), ...(d.over_limit ?? [])].find((c) => c.hospital_id === id)?.name ?? id
  const pick = (c: RoutedCandidate) => {
    setBusy(true); setChooseErr(false)
    // warm standby = the best-ranked other hospital (S4.3)
    const standby = d.ranked?.find((x) => x.hospital_id !== c.hospital_id)?.hospital_id ?? null
    chooseDestination(token, c.hospital_id, d.top?.[0]?.hospital_id ?? null, standby)
      .then((ch) => {
        setChosen(ch); setReroute(null)
        // Never-Wait: the destination is already set; the hold request runs alongside and never blocks it
        setHold(null)
        return sendHandshake(token, c.hospital_id, 'hold_sent').then(setHold).catch((e: unknown) => { console.error(e); setHold('error') })
      })
      .catch((e: unknown) => { console.error(e); setChooseErr(true) })
      .finally(() => setBusy(false))
  }
  if (d.error === 'pickup_unknown') return <p role="alert" className="rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">{t('options.pickupUnknown')}</p>
  return (
    <section aria-labelledby="opt-title" className="flex flex-col gap-3">
      <h2 id="opt-title" className="text-xl font-semibold">{t('options.title')}</h2>
      <p className="text-sm text-muted-foreground">{t('options.how', { limit: d.time_limit_min })}</p>
      {d.flood?.active.length ? (
        <p role="status" className="flex items-start gap-2 rounded-md border border-[#1D3FAF] bg-blue-50 p-2 text-base text-blue-950">
          <CloudRain aria-hidden className="mt-0.5 size-5 shrink-0" />
          {t('options.floodBanner', { spots: d.flood.active.map((a) => a.name).join(', '), mm: d.flood.threshold_mm_per_h, r: d.flood.block_radius_m })}
        </p>
      ) : null}
      {d.flood?.rain_error ? <p className="text-sm text-amber-900">{t('options.floodRainUnknown')}</p> : null}
      {d.requirement_note ? <p className="text-sm text-muted-foreground" lang="en">{d.requirement_note}</p> : null}
      {chosen ? (
        <p role="status" ref={(el) => el?.scrollIntoView?.({ block: 'center' })} className="flex items-center gap-2 rounded-md border-2 border-green-800 bg-green-50 p-2 text-base font-semibold text-green-950">
          <CircleCheck aria-hidden className="size-5 shrink-0" />
          {t(chosen.override ? 'options.chosenOverride' : 'options.chosen', { name: nameOf(chosen.destination_hospital_id) })}
        </p>
      ) : null}
      {reroute ? (
        <p role="alert" className="flex items-start gap-2 rounded-md border-2 border-red-800 bg-red-50 p-2 text-base font-semibold text-red-950">
          <TriangleAlert aria-hidden className="mt-0.5 size-5 shrink-0" />
          {reroute.to ? t('hold.rerouted', { from: nameOf(reroute.from), to: nameOf(reroute.to) }) : t('hold.noStandby', { from: nameOf(reroute.from) })}
        </p>
      ) : null}
      {chosen?.standby_hospital_id ? <p className="text-base">{t('hold.standby', { name: nameOf(chosen.standby_hospital_id) })}</p> : null}
      {chosen && hold ? <HoldStatus h={hold} name={nameOf(chosen.destination_hospital_id)} /> : null}
      {chooseErr ? <p role="alert" className="text-base text-amber-900">{t('options.chooseError')}</p> : null}
      {d.bypass ? <BypassNote b={d.bypass} /> : null}
      <h3 className="text-lg font-semibold">{t('options.topTitle')}</h3>
      {!d.top?.some((c) => c.tier !== 3) ? <p className="text-base">{t('options.noneConfirmed')}</p> : null}
      <ul className="flex flex-col gap-2">{d.top?.map((c) => <Row key={c.hospital_id} c={c} onPick={pick} busy={busy} card />)}</ul>
      {(d.ranked?.length ?? 0) > (d.top?.length ?? 0) ? (
        <>
          <h3 className="text-lg font-semibold">{t('options.othersTitle')}</h3>
          <ul className="flex flex-col gap-2">{d.ranked?.slice(d.top?.length).map((c) => <Row key={c.hospital_id} c={c} onPick={pick} busy={busy} />)}</ul>
        </>
      ) : null}
      {d.over_limit?.length ? (
        <>
          <h3 className="text-lg font-semibold">{t('options.overLimit', { limit: d.time_limit_min })}</h3>
          <ul className="flex flex-col gap-2">{d.over_limit.map((c) => <Row key={c.hospital_id} c={c} onPick={pick} busy={busy} />)}</ul>
        </>
      ) : null}
    </section>
  )
}
