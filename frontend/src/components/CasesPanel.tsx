import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Ambulance, ClipboardList, CornerUpRight, Inbox, Plus } from 'lucide-react'
import type { ActiveCase } from '@/lib/cases'
import { useTime } from '@/lib/format'
import { switchText } from '@/lib/switch'

/** Side panel listing every open case. Empty state until cases are created (S3). */
export function CasesPanel({ cases, failed }: { cases: ActiveCase[] | null; failed: boolean }) {
  const { t } = useTranslation()
  const time = useTime()
  const unknown = t('dataSources.unknown')
  return (
    <section aria-labelledby="cases-title" className="flex flex-col gap-3 p-3">
      <h2 id="cases-title" className="flex items-center gap-2 text-xl font-semibold">
        <ClipboardList aria-hidden className="size-6" />
        {t('cases.title')}
        {cases ? <span className="text-base font-normal text-muted-foreground">({cases.length})</span> : null}
      </h2>
      <Link to="/dispatcher/new" className="flex min-h-12 items-center justify-center gap-2 rounded-lg bg-[#1D3FAF] px-4 text-base font-semibold text-white">
        <Plus aria-hidden className="size-5" />{t('cases.new')}
      </Link>
      {failed ? (
        <p role="alert" className="rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">{t('cases.loadError')}</p>
      ) : null}
      {cases === null && !failed ? <p className="text-base text-muted-foreground">{t('hospital.loading')}</p> : null}
      {cases && cases.length === 0 ? (
        <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed p-6 text-center">
          <Inbox aria-hidden className="size-10 text-muted-foreground" />
          <p className="text-lg font-semibold">{t('cases.empty')}</p>
          <p className="text-base text-muted-foreground">{t('cases.emptyHint')}</p>
        </div>
      ) : null}
      {cases && cases.length > 0 ? (
        <ul className="flex flex-col gap-2">
          {cases.map((c) => (
            <li key={c.case_token} className="flex flex-col gap-1 rounded-lg border p-3">
              <span className="flex items-center gap-2 text-base font-semibold">
                <Ambulance aria-hidden className="size-5" />
                <span lang="en">{c.case_token}</span>
              </span>
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-base">
                <dt className="text-muted-foreground">{t('cases.condition')}</dt><dd>{c.condition ? t(`condition.${c.condition}`, { defaultValue: c.condition }) : unknown}</dd>
                <dt className="text-muted-foreground">{t('cases.destination')}</dt><dd lang="en">{c.destination_name ?? unknown}</dd>
                <dt className="text-muted-foreground">{t('cases.started')}</dt><dd>{time(c.created_at)}</dd>
              </dl>
              {c.switch ? (
                <p className="mt-1 flex items-start gap-2 rounded-md border-2 border-red-800 bg-red-50 p-2 text-base font-semibold text-red-950">
                  <CornerUpRight aria-hidden className="size-5 shrink-0" />{switchText(t, c.switch)} · {time(c.switch.at)}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  )
}
