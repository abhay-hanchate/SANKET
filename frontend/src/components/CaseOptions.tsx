import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleCheck, CircleHelp, Clock, CloudRain, TriangleAlert } from 'lucide-react'
import { fetchCaseRoutes, type CaseRoutes, type RoutedCandidate } from '@/lib/cases'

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

function Row({ c }: { c: RoutedCandidate }) {
  const { t } = useTranslation()
  const ok = c.gate === 'confirmed'
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3">
      <span className="flex min-w-0 items-center gap-2">
        {ok ? <CircleCheck aria-hidden className="size-5 shrink-0 text-[#0b5cad]" /> : <CircleHelp aria-hidden className="size-5 shrink-0 text-slate-600" />}
        <span className="min-w-0">
          <span className="block text-base font-semibold" lang="en">{c.name}</span>
          <span className="block text-sm text-muted-foreground">
            {ok ? t('options.confirmed') : t('options.unconfirmed', { caps: c.missing.map((m) => t(`capability.${m}`, { defaultValue: m })).join(', ') })}
            {c.route.distance_km != null ? ` · ${t('options.km', { km: c.route.distance_km })}` : ''}
          </span>
        </span>
      </span>
      <span className="flex items-center gap-1.5 text-base"><Clock aria-hidden className="size-5" /><DriveTime r={c.route} /></span>
      {c.route.flood_avoided?.length ? (
        <span className="flex w-full items-center gap-1.5 text-sm text-[#0b5cad]"><CloudRain aria-hidden className="size-4 shrink-0" />{t('options.floodAvoided', { spots: c.route.flood_avoided.join(', ') })}</span>
      ) : null}
      {c.route.flood_not_avoided?.length ? (
        <span className="flex w-full items-center gap-1.5 text-sm font-semibold text-amber-900"><TriangleAlert aria-hidden className="size-4 shrink-0" />{t('options.floodNotAvoided', { spots: c.route.flood_not_avoided.join(', ') })}</span>
      ) : null}
    </li>
  )
}

/** S3.3: every shortlisted hospital with its live drive-time range. S3.5 turns this into ranked top-3 cards. */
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

  if (state.status === 'loading') return <p role="status" className="text-base">{t('options.loading')}</p>
  if (state.status === 'error') return <p role="alert" className="rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">{t('options.error')}</p>
  const d = state.data
  if (d.error === 'pickup_unknown') return <p role="alert" className="rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">{t('options.pickupUnknown')}</p>
  return (
    <section aria-labelledby="opt-title" className="flex flex-col gap-3">
      <h2 id="opt-title" className="text-xl font-semibold">{t('options.title')}</h2>
      <p className="text-sm text-muted-foreground">{t('options.how', { limit: d.time_limit_min })}</p>
      {d.flood?.active.length ? (
        <p role="status" className="flex items-start gap-2 rounded-md border border-[#0b5cad] bg-blue-50 p-2 text-base text-blue-950">
          <CloudRain aria-hidden className="mt-0.5 size-5 shrink-0" />
          {t('options.floodBanner', { spots: d.flood.active.map((a) => a.name).join(', '), mm: d.flood.threshold_mm_per_h, r: d.flood.block_radius_m })}
        </p>
      ) : null}
      {d.flood?.rain_error ? <p className="text-sm text-amber-900">{t('options.floodRainUnknown')}</p> : null}
      {d.requirement_note ? <p className="text-sm text-muted-foreground" lang="en">{d.requirement_note}</p> : null}
      <h3 className="text-lg font-semibold">{t('options.confirmedTitle')}</h3>
      {d.confirmed?.length ? <ul className="flex flex-col gap-2">{d.confirmed.map((c) => <Row key={c.hospital_id} c={c} />)}</ul>
        : <p className="text-base">{t('options.noneConfirmed')}</p>}
      <h3 className="text-lg font-semibold">{t('options.unconfirmedTitle')}</h3>
      <ul className="flex flex-col gap-2">{d.unconfirmed?.map((c) => <Row key={c.hospital_id} c={c} />)}</ul>
      {d.over_limit?.length ? (
        <>
          <h3 className="text-lg font-semibold">{t('options.overLimit', { limit: d.time_limit_min })}</h3>
          <ul className="flex flex-col gap-2">{d.over_limit.map((c) => <Row key={c.hospital_id} c={c} />)}</ul>
        </>
      ) : null}
    </section>
  )
}
