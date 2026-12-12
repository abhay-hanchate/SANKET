import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ShieldCheck, ShieldQuestion } from 'lucide-react'
import { useScreenSources } from '@/lib/data-sources-context'
import { useLive } from '@/lib/handshake'
import type { ScreenSource } from '@/lib/provenance'

/** S9.2 Trust dashboard: claim-vs-reality per hospital, from GET /api/trust (S9.1). */
type Counts = { claims: number; matched: number; turned_away: number; score: number | null }
type Row = Counts & { hospital_id: string; name: string; pending: number }
export type TrustData = { hospitals: Row[]; overall: Counts; tried: { cases: number; two_plus: number } }

const SOURCES: ScreenSource[] = [
  { id: 'sanket_events', name: 'Goldline event log (this system’s database)', kind: 'computed', usedForKey: 'dataSources.usedFor.trust' },
]
const REFRESH_MS = 30_000
const LIVE = new Set(['handshake', 'destination', 'arrived', 'turned_away'])

function Score({ c }: { c: Counts }) {
  const { t } = useTranslation()
  if (c.score === null) return <span className="flex items-center gap-1 text-xl font-bold text-slate-700"><ShieldQuestion aria-hidden className="size-6" />{t('trust.unknown')}</span>
  const pct = Math.round(c.score * 100)
  const good = pct >= 80
  return <span className={`flex items-center gap-1 text-xl font-bold ${good ? 'text-green-800' : 'text-amber-800'}`}>
    {good ? <ShieldCheck aria-hidden className="size-6" /> : <ShieldQuestion aria-hidden className="size-6" />}{t('trust.score', { pct })}</span>
}

function CountsLine({ c, pending }: { c: Counts; pending?: number }) {
  const { t } = useTranslation()
  return <span className="text-base">{t('trust.counts', { claims: c.claims, matched: c.matched, away: c.turned_away })}
    {pending !== undefined ? ` · ${t('trust.pending', { n: pending })}` : ''}</span>
}

export default function Trust() {
  const { t } = useTranslation()
  useScreenSources(SOURCES)
  const [data, setData] = useState<TrustData | null>(null)
  const [failed, setFailed] = useState(false)
  const load = useCallback(() => {
    fetch('/api/trust').then((r) => { if (!r.ok) throw new Error(`/api/trust: HTTP ${r.status}`); return r.json() as Promise<TrustData> })
      .then((d) => { setData(d); setFailed(false) }).catch((e: unknown) => { console.error(e); setFailed(true) })
  }, [])
  useEffect(() => { load(); const id = window.setInterval(load, REFRESH_MS); return () => window.clearInterval(id) }, [load])
  useLive('/ws/dispatcher', (m) => { if (LIVE.has(m.type)) load() })

  return (
    <section className="mx-auto flex w-full max-w-5xl flex-col gap-4 p-4">
      <h1 className="flex items-center gap-2 text-2xl font-bold"><ShieldCheck aria-hidden className="size-7" />{t('trust.title')}</h1>
      <p className="text-base text-muted-foreground">{t('trust.rule')}</p>
      {failed ? <p role="alert" className="text-lg text-amber-800">{t('trust.loadError')}</p> : null}
      {data === null ? <p>{t('hospital.loading')}</p> : <>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="flex flex-col gap-1 rounded-md border-2 p-4" aria-label={t('trust.overall')} role="group">
            <span className="text-base font-medium">{t('trust.overall')}</span><Score c={data.overall} /><CountsLine c={data.overall} />
          </div>
          <div className="flex flex-col gap-1 rounded-md border-2 p-4" aria-label={t('trust.triedLabel')} role="group">
            <span className="text-base font-medium">{t('trust.triedLabel')}</span>
            <span className="text-xl font-bold">{t('trust.tried', { n: data.tried.two_plus, total: data.tried.cases })}</span>
          </div>
        </div>
        {data.hospitals.length === 0 ? <p className="text-lg">{t('trust.empty')}</p> : (
          <ul className="flex flex-col gap-2" aria-label={t('trust.list', { n: data.hospitals.length })}>
            {data.hospitals.map((h) => (
              <li key={h.hospital_id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border-2 border-slate-200 p-3">
                <span className="min-w-0 flex-1 text-lg font-semibold">{h.name}</span>
                <span className="flex flex-col items-end gap-1"><Score c={h} /><CountsLine c={h} pending={h.pending} /></span>
              </li>
            ))}
          </ul>
        )}
      </>}
    </section>
  )
}
