import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { ArrowUpRight, Plus } from 'lucide-react'
import { screenRoutes } from '@/routes'
import { useScreenSources } from '@/lib/data-sources-context'
import type { ScreenSource } from '@/lib/provenance'

/** Landing: the brand moment (one pulse line drawn once) with three live numbers, then one tile per role. */
const SOURCES: ScreenSource[] = [
  { id: 'sanket_cases', name: 'Goldline case log (this system’s database)', kind: 'live', usedForKey: 'dataSources.usedFor.homeCases' },
  { id: 'hospitals', name: 'Hospital list (OpenStreetMap + Living Atlas, see the dispatcher screen)', kind: 'real', usedForKey: 'dataSources.usedFor.homeHospitals' },
  { id: 'sanket_events', name: 'Goldline event log (this system’s database)', kind: 'computed', usedForKey: 'dataSources.usedFor.trust' },
]
type Stats = { cases: number | null; hospitals: number | null; kept: number | null }

async function count(url: string, pick: (j: unknown) => number | null): Promise<number | null> {
  try { const r = await fetch(url); return r.ok ? pick(await r.json()) : null } catch { return null }
}

function useStats(): Stats {
  const [s, setS] = useState<Stats>({ cases: null, hospitals: null, kept: null })
  useEffect(() => {
    let live = true
    void Promise.all([
      count('/api/cases/active', (j) => (j as { cases: unknown[] }).cases.length),
      count('/api/hospitals', (j) => (j as { features: unknown[] }).features.length),
      count('/api/trust', (j) => { const sc = (j as { overall: { score: number | null } }).overall.score; return sc === null ? null : Math.round(sc * 100) }),
    ]).then(([cases, hospitals, kept]) => { if (live) setS({ cases, hospitals, kept }) })
    return () => { live = false }
  }, [])
  return s
}

/** One heartbeat across the hero: flat line, a spike, flat again. Drawn once on load. */
function Pulse() {
  return (
    <svg aria-hidden viewBox="0 0 1200 160" preserveAspectRatio="none" className="pointer-events-none absolute inset-x-0 bottom-10 h-28 w-full sm:h-36">
      <path className="pulse-line" pathLength={1} fill="none" stroke="var(--color-gold)" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round"
        d="M0 100 H520 L548 100 L566 70 L584 100 L604 100 L622 18 L648 150 L668 100 L700 100 L716 84 L732 100 H1200" />
    </svg>
  )
}

function Stat({ value, label, suffix = '' }: { value: number | null; label: string; suffix?: string }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-1 border-s-2 border-white/15 ps-4">
      <dd className="nums text-4xl font-bold leading-none [font-stretch:80%] sm:text-5xl">{value === null ? <span className="text-2xl text-white/60">{t('dataSources.unknown')}</span> : `${value}${suffix}`}</dd>
      <dt className="text-base text-white/70">{label}</dt>
    </div>
  )
}

export default function Home() {
  const { t } = useTranslation()
  useScreenSources(SOURCES)
  const s = useStats()
  const [first, ...rest] = screenRoutes
  return (
    <div className="flex flex-col">
      <section className="relative isolate overflow-hidden bg-ink pb-36 text-white sm:pb-44">
        <div aria-hidden className="absolute inset-0 -z-10 bg-[radial-gradient(60%_80%_at_85%_10%,oklch(0.45_0.12_265/0.55),transparent_70%)]" />
        <div className="mx-auto grid max-w-6xl gap-8 px-5 pt-8 sm:px-8 sm:pt-12 lg:grid-cols-[1.5fr_1fr] lg:items-end">
          <div className="flex flex-col gap-8">
          <div className="flex flex-col gap-4">
            <p className="hero-word text-[clamp(4.5rem,15vw,11rem)] font-bold leading-[0.85] tracking-[-0.03em] text-gold [font-stretch:75%]">Goldline</p>
            <h1 className="max-w-3xl text-[clamp(2rem,4.6vw,3.6rem)] leading-[1.02] tracking-[-0.02em] [font-stretch:80%]">{t('home.tagline')}</h1>
            <p className="max-w-2xl text-lg text-white/75 sm:text-xl">{t('home.sub')}</p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Link to="/dispatcher/new" className="flex min-h-14 items-center gap-2 rounded-full bg-gold px-6 text-lg font-semibold text-ink transition-transform hover:-translate-y-0.5">
              <Plus aria-hidden className="size-5" strokeWidth={2.5} />{t('home.start')}
            </Link>
            <Link to="/dispatcher" className="flex min-h-14 items-center gap-2 rounded-full border border-white/30 px-6 text-lg font-medium hover:bg-white/10">{t('home.openDesk')}</Link>
          </div>
          </div>
          <dl className="grid grid-cols-1 gap-6 sm:grid-cols-3 lg:grid-cols-1 lg:pb-2">
            <Stat value={s.cases} label={t('home.stats.cases')} />
            <Stat value={s.hospitals} label={t('home.stats.hospitals')} />
            <Stat value={s.kept} suffix="%" label={t('home.stats.kept')} />
          </dl>
        </div>
        <Pulse />
      </section>

      <section aria-labelledby="roles" className="mx-auto -mt-24 grid w-full max-w-6xl grid-cols-1 gap-3 px-5 pb-12 sm:grid-cols-2 sm:px-8 lg:grid-cols-4">
        <h2 id="roles" className="sr-only">{t('home.title')}</h2>
        <Link to={first.path} className="role-tile group relative flex min-h-56 flex-col justify-between gap-6 rounded-2xl bg-blue-700 p-6 text-white shadow-[0_24px_60px_-24px_oklch(0.3_0.15_265/0.7)] sm:col-span-2 lg:row-span-2">
          <first.icon aria-hidden className="size-10" />
          <span className="flex flex-col gap-2">
            <span className="text-3xl font-bold [font-stretch:80%] sm:text-4xl">{t(`screens.${first.key}`)}</span>
            <span className="max-w-sm text-lg text-white/85">{t(`home.for.${first.key}`)}</span>
          </span>
          <ArrowUpRight aria-hidden className="absolute end-5 top-5 size-7 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
        </Link>
        {rest.map(({ path, key, icon: Icon }, i) => (
          <Link key={path} to={path} className={`role-tile group relative flex min-h-40 ${i === rest.length - 1 ? 'sm:col-span-2 lg:col-span-4 lg:min-h-0 lg:flex-row lg:items-center lg:justify-start lg:gap-5' : ''} flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_12px_30px_-20px_oklch(0.25_0.05_265/0.5)] hover:border-blue-700`}>
            <Icon aria-hidden className="size-7 text-blue-700" />
            <span className="flex flex-col gap-1">
              <span className="text-xl font-semibold">{t(`screens.${key}`)}</span>
              <span className="text-base text-slate-600">{t(`home.for.${key}`)}</span>
            </span>
            <ArrowUpRight aria-hidden className="absolute end-4 top-4 size-5 text-slate-400 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-blue-700" />
          </Link>
        ))}
      </section>
    </div>
  )
}
