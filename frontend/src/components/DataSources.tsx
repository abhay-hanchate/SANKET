import { useContext, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Calculator, Database, ExternalLink, Hand, Info, X, type LucideIcon } from 'lucide-react'
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { LOCALE_TAG, type Language } from '@/i18n'
import type { ScreenSource, SourceKind } from '@/lib/provenance'
import { cn } from '@/lib/utils'
import { DataSourcesContext } from '@/lib/data-sources-context'

/** Holds the current screen's sources so the shell can show one ⓘ button on every screen. */
export function DataSourcesProvider({ children }: { children: ReactNode }) {
  const [sources, setSources] = useState<ScreenSource[]>([])
  return <DataSourcesContext.Provider value={{ sources, setSources }}>{children}</DataSourcesContext.Provider>
}

const KIND: Record<SourceKind, { icon: LucideIcon; className: string }> = {
  real: { icon: Database, className: 'border-emerald-700 bg-emerald-50 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-100' },
  live: { icon: Hand, className: 'border-violet-700 bg-violet-50 text-violet-900 dark:bg-violet-950 dark:text-violet-100' },
  computed: { icon: Calculator, className: 'border-slate-700 bg-slate-100 text-slate-900 dark:bg-slate-800 dark:text-slate-100' },
}

function KindBadge({ kind }: { kind: SourceKind }) {
  const { t } = useTranslation()
  const { icon: Icon, className } = KIND[kind]
  return (
    <span className={cn('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-sm font-medium', className)}>
      <Icon aria-hidden className="size-4" />
      {t(`dataSources.kind.${kind}`)}
    </span>
  )
}

/** ⓘ button + side panel listing every source behind the current screen. */
export function DataSourcesButton() {
  const { t, i18n } = useTranslation()
  const ctx = useContext(DataSourcesContext)
  const sources = ctx?.sources ?? []
  const locale = LOCALE_TAG[(i18n.resolvedLanguage ?? 'en') as Language]
  const fmt = (iso?: string | null) => {
    if (!iso) return t('dataSources.unknown')
    const d = new Date(iso)
    return Number.isNaN(d.getTime())
      ? t('dataSources.unknown')
      : new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(d)
  }

  return (
    <Sheet>
      <SheetTrigger className="flex min-h-12 min-w-12 items-center justify-center gap-2 rounded-md border border-white/25 px-3 text-base font-medium text-white hover:bg-white/10">
        <Info aria-hidden className="size-5" />
        <span className="max-[1439px]:sr-only">{t('dataSources.button')}</span>
      </SheetTrigger>
      <SheetContent side="right" showCloseButton={false} className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-md">
        <SheetHeader className="flex-row items-start justify-between gap-2">
          <div className="flex flex-col gap-1">
            <SheetTitle className="text-xl">{t('dataSources.title')}</SheetTitle>
            <SheetDescription className="text-base">{t('dataSources.description')}</SheetDescription>
          </div>
          <SheetClose className="flex min-h-12 shrink-0 items-center gap-1.5 rounded-md border px-3 text-base hover:bg-muted">
            <X aria-hidden className="size-5" />
            <span>{t('dataSources.close')}</span>
          </SheetClose>
        </SheetHeader>
        <div className="flex flex-col gap-4 px-4 pb-6">
          <p className="rounded-md border-l-4 border-primary bg-muted p-3 text-base">{t('dataSources.rule')}</p>
          {sources.length === 0 ? (
            <p className="text-base text-muted-foreground">{t('dataSources.empty')}</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {sources.map((s) => (
                <li key={s.id} className="flex flex-col gap-2 rounded-lg border p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-base font-semibold" lang="en">{s.name}</span>
                    <KindBadge kind={s.kind} />
                  </div>
                  <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-base">
                    <dt className="text-muted-foreground">{t('dataSources.usedForLabel')}</dt>
                    <dd>{t(s.usedForKey as never)}</dd>
                    <dt className="text-muted-foreground">{t('dataSources.fetchedAt')}</dt>
                    <dd>{fmt(s.fetched_at)}</dd>
                    <dt className="text-muted-foreground">{t('dataSources.licence')}</dt>
                    {s.licence ? <dd lang="en">{s.licence}</dd> : <dd>{t('dataSources.unknown')}</dd>}
                  </dl>
                  {s.url && (
                    <a
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex min-h-12 items-center gap-2 self-start rounded-md px-2 text-base font-medium text-primary underline underline-offset-4 hover:bg-muted"
                    >
                      <ExternalLink aria-hidden className="size-4" />
                      {t('dataSources.openSource')}
                    </a>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}
