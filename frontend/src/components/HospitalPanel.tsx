import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleCheck, CircleHelp, ExternalLink, Hospital, X } from 'lucide-react'
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { fetchHospital, type HospitalDetail } from '@/lib/hospitals'

type Loaded = { id: string; status: 'error' } | { id: string; status: 'ok'; data: HospitalDetail }
type State = { status: 'loading' } | Loaded

function Link({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noreferrer"
      className="inline-flex min-h-12 items-center gap-1.5 break-all text-base text-primary underline underline-offset-4">
      <ExternalLink aria-hidden className="size-4 shrink-0" />
      {children}
    </a>
  )
}

function Body({ d }: { d: HospitalDetail }) {
  const { t } = useTranslation()
  const unknown = t('dataSources.unknown')
  return (
    <div className="flex flex-col gap-5 px-4 pb-6">
      <section aria-labelledby="h-caps" className="flex flex-col gap-2">
        <h3 id="h-caps" className="text-lg font-semibold">{t('hospital.capabilities')}</h3>
        {d.capabilities.length === 0 ? (
          <p className="flex items-start gap-2 rounded-md border border-slate-500 bg-slate-100 p-3 text-base text-slate-900 dark:bg-slate-800 dark:text-slate-100">
            <CircleHelp aria-hidden className="mt-0.5 size-5 shrink-0" />
            {t('hospital.capsUnknown')}
          </p>
        ) : (
          <>
            <ul className="flex flex-col gap-3">
              {d.capabilities.map((c) => (
                <li key={c.capability} className="flex flex-col gap-1 rounded-lg border p-3">
                  <span className="flex items-center gap-2 text-base font-semibold">
                    <CircleCheck aria-hidden className="size-5 text-[#0b5cad]" />
                    {t(`capability.${c.capability}`, { defaultValue: c.capability })}
                  </span>
                  <blockquote className="border-l-4 pl-3 text-base italic" lang="en">“{c.evidence_quote}”</blockquote>
                  <Link href={c.source_url}>{c.source_url}</Link>
                  <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                    <dt className="text-muted-foreground">{t('hospital.checkedOn')}</dt>
                    <dd>{c.checked_on || unknown}</dd>
                    <dt className="text-muted-foreground">{t('hospital.autoCheck')}</dt>
                    <dd>{t(`hospital.machineCheck.${c.machine_check ?? 'none'}`)}</dd>
                    {c.note ? (<><dt className="text-muted-foreground">{t('hospital.note')}</dt><dd lang="en">{c.note}</dd></>) : null}
                  </dl>
                </li>
              ))}
            </ul>
            <p className="text-sm text-muted-foreground">{t('hospital.othersUnknown')}</p>
          </>
        )}
      </section>

      <section aria-labelledby="h-src" className="flex flex-col gap-2">
        <h3 id="h-src" className="text-lg font-semibold">{t('hospital.records')}</h3>
        <ul className="flex flex-col gap-3">
          {d.sources.map((s, i) => (
            <li key={`${s.source}-${i}`} className="flex flex-col gap-1 rounded-lg border p-3">
              <span className="text-base font-semibold">{t(`hospital.sourceName.${s.source}`, { defaultValue: s.source })}</span>
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-base">
                <dt className="text-muted-foreground">{t('hospital.nameThere')}</dt><dd lang="en">{s.name ?? unknown}</dd>
                <dt className="text-muted-foreground">{t('hospital.address')}</dt><dd lang="en">{s.address ?? unknown}</dd>
                <dt className="text-muted-foreground">{t('hospital.phone')}</dt><dd>{s.phone ?? unknown}</dd>
                {s.facility_type ? (<><dt className="text-muted-foreground">{t('hospital.type')}</dt><dd lang="en">{s.facility_type}</dd></>) : null}
              </dl>
              {s.website ? <Link href={s.website}>{s.website}</Link> : null}
              {s.url ? <Link href={s.url}>{t('hospital.openRecord')}</Link> : null}
            </li>
          ))}
        </ul>
        <p className="text-sm text-muted-foreground">
          {t('hospital.location', { lat: d.lat.toFixed(5), lon: d.lon.toFixed(5) })}{' '}
          <a href={d.location_from} target="_blank" rel="noreferrer" className="underline">{t('hospital.locationFrom')}</a>
        </p>
      </section>
    </div>
  )
}

/** Side panel for one hospital: confirmed capabilities with their quoted source, and every source record. */
export function HospitalPanel({ id, onClose }: { id: string | null; onClose: () => void }) {
  const { t } = useTranslation()
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  // a result for another hospital means this one is still loading
  const state: State = loaded && loaded.id === id ? loaded : { status: 'loading' }

  useEffect(() => {
    if (!id) return
    const ac = new AbortController()
    fetchHospital(id, ac.signal)
      .then((data) => setLoaded({ id, status: 'ok', data }))
      .catch((e: unknown) => { if (!ac.signal.aborted) { console.error(e); setLoaded({ id, status: 'error' }) } })
    return () => ac.abort()
  }, [id])

  return (
    <Sheet open={id !== null} onOpenChange={(o) => { if (!o) onClose() }}>
      <SheetContent side="right" showCloseButton={false} className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-md">
        <SheetHeader className="flex-row items-start justify-between gap-2">
          <div className="flex flex-col gap-1">
            <SheetTitle className="flex items-center gap-2 text-xl">
              <Hospital aria-hidden className="size-6 shrink-0" />
              <span lang="en">{state.status === 'ok' ? state.data.name : t('hospital.loading')}</span>
            </SheetTitle>
            <SheetDescription className="text-base">{t('hospital.description')}</SheetDescription>
          </div>
          <SheetClose className="flex min-h-12 shrink-0 items-center gap-1.5 rounded-md border px-3 text-base hover:bg-muted">
            <X aria-hidden className="size-5" />
            <span>{t('dataSources.close')}</span>
          </SheetClose>
        </SheetHeader>
        {state.status === 'error' ? <p role="alert" className="px-4 text-base">{t('hospital.loadError')}</p> : null}
        {state.status === 'ok' ? <Body d={state.data} /> : null}
      </SheetContent>
    </Sheet>
  )
}
