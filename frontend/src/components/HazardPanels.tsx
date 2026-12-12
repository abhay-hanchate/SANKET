import { useTranslation } from 'react-i18next'
import { CloudRain, TrainFrontTunnel } from 'lucide-react'
import { DetailSheet, SourceLink } from '@/components/DetailSheet'
import { useMm, useTime } from '@/lib/format'
import { RAIN_COLOURS, RAIN_TEXT, type FloodSpotRain, type RainLevel, type RainResponse, type TunnelProps } from '@/lib/hazards'

export function LevelBadge({ level }: { level: RainLevel }) {
  const { t } = useTranslation()
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border-2 border-[#13203A] px-2.5 py-1 text-sm font-semibold"
      style={{ background: RAIN_COLOURS[level], color: RAIN_TEXT[level] }}>
      <span aria-hidden>≈</span>{t(`flood.level.${level}`)}
    </span>
  )
}

/** One flood spot: live rain values with times, the threshold rule, and why it is a flood spot. */
export function FloodSpotPanel({ spot, rain, onClose }: { spot: FloodSpotRain | null; rain: RainResponse | null; onClose: () => void }) {
  const { t } = useTranslation()
  const time = useTime()
  const mm = useMm()
  const th = rain?.thresholds_mm_per_h
  return (
    <DetailSheet open={spot !== null} onClose={onClose} icon={CloudRain} title={spot?.name ?? ''} description={t('flood.description')}>
      {spot ? (
        <div className="flex flex-col gap-5 px-4 pb-6">
          <section className="flex flex-col gap-2" aria-labelledby="f-now">
            <h3 id="f-now" className="text-lg font-semibold">{t('flood.now')}</h3>
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-3xl font-bold">{mm(spot.mm_per_h)}</span>
              <LevelBadge level={spot.level} />
            </div>
            {rain?.stale ? <p role="status" className="rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">{t('flood.stale')}</p> : null}
            {rain?.error && !rain.stale ? <p role="alert" className="rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">{t('flood.noData')}</p> : null}
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-base">
              <dt className="text-muted-foreground">{t('flood.previousHour')}</dt>
              <dd>{mm(spot.previous_hour_mm)} · {t('flood.endingAt', { time: time(spot.previous_hour_ending) })}</dd>
              <dt className="text-muted-foreground">{t('flood.currentHour')}</dt>
              <dd>{mm(spot.current_hour_mm)} · {t('flood.endingAt', { time: time(spot.current_hour_ending) })}</dd>
              <dt className="text-muted-foreground">{t('flood.fetched')}</dt>
              <dd>{time(rain?.provenance.fetched_at)}</dd>
              <dt className="text-muted-foreground">{t('flood.gridCell')}</dt>
              <dd>{spot.grid_cell ? `${spot.grid_cell.lat.toFixed(3)}, ${spot.grid_cell.lon.toFixed(3)}` : t('dataSources.unknown')}</dd>
            </dl>
            <p className="text-sm text-muted-foreground">{t('flood.valueRule')}</p>
          </section>

          {th ? (
            <section className="flex flex-col gap-2" aria-labelledby="f-rule">
              <h3 id="f-rule" className="text-lg font-semibold">{t('flood.ruleTitle')}</h3>
              <p className="text-base">{t('flood.rule', { risk: th.flood_risk, severe: th.severe })}</p>
              <p className="text-sm text-muted-foreground">{t('flood.limits')}</p>
              {th.sources.map((u) => <SourceLink key={u} href={u}>{u}</SourceLink>)}
            </section>
          ) : null}

          <section className="flex flex-col gap-2" aria-labelledby="f-why">
            <h3 id="f-why" className="text-lg font-semibold">{t('flood.why')}</h3>
            <ul className="flex flex-col gap-3">
              {spot.sources.map((s) => (
                <li key={s.url} className="flex flex-col gap-1 rounded-lg border p-3">
                  <blockquote className="border-l-4 pl-3 text-base italic" lang="en">“{s.quote}”</blockquote>
                  <SourceLink href={s.url}>{s.url}</SourceLink>
                  <span className="text-sm text-muted-foreground">{t('hospital.checkedOn')}: {s.checked_on ?? t('dataSources.unknown')}</span>
                </li>
              ))}
            </ul>
            {spot.anchor ? <p className="text-sm text-muted-foreground"><span>{t('flood.placedOn')}</span> <span lang="en">{spot.anchor}</span></p> : null}
          </section>
        </div>
      ) : null}
    </DetailSheet>
  )
}

/** One tunnel bore: length, OSM ways, and dated signal reports (signal now: unknown unless reported). */
export function TunnelPanel({ tunnel, onClose }: { tunnel: TunnelProps | null; onClose: () => void }) {
  const { t } = useTranslation()
  return (
    <DetailSheet open={tunnel !== null} onClose={onClose} icon={TrainFrontTunnel}
      title={tunnel?.name || t('tunnel.unnamed')} description={t('tunnel.description')}>
      {tunnel ? (
        <div className="flex flex-col gap-5 px-4 pb-6">
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-base">
            <dt className="text-muted-foreground">{t('tunnel.length')}</dt>
            <dd>{tunnel.length_m == null ? t('dataSources.unknown') : t('tunnel.metres', { m: tunnel.length_m })}</dd>
            <dt className="text-muted-foreground">{t('tunnel.signalNow')}</dt>
            <dd>{tunnel.signal.current === 'unknown' ? t('dataSources.unknown') : tunnel.signal.current}</dd>
          </dl>
          <p className="text-sm text-muted-foreground">{t('tunnel.signalRule')}</p>
          <section className="flex flex-col gap-2" aria-labelledby="t-rep">
            <h3 id="t-rep" className="text-lg font-semibold">{t('tunnel.reports')}</h3>
            {tunnel.signal.reports.length === 0 ? (
              <p className="text-base">{t('tunnel.noReports')}</p>
            ) : (
              <ul className="flex flex-col gap-3">
                {tunnel.signal.reports.map((r) => (
                  <li key={r.source_url} className="flex flex-col gap-1 rounded-lg border p-3">
                    <span className="text-base font-semibold">{t(`tunnel.finding.${r.finding}`, { defaultValue: r.finding })}</span>
                    <blockquote className="border-l-4 pl-3 text-base italic" lang="en">“{r.quote}”</blockquote>
                    <SourceLink href={r.source_url}>{r.source_url}</SourceLink>
                    <span className="text-sm text-muted-foreground">{t('tunnel.reportedOn')}: {r.reported_on ?? t('dataSources.unknown')}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section className="flex flex-col gap-2" aria-labelledby="t-osm">
            <h3 id="t-osm" className="text-lg font-semibold">{t('tunnel.osmWays')}</h3>
            {tunnel.osm_ways.map((w) => <SourceLink key={w.ref} href={w.url}>{w.ref}{w.name ? ` · ${w.name}` : ''}</SourceLink>)}
          </section>
        </div>
      ) : null}
    </DetailSheet>
  )
}
