import { useTranslation } from 'react-i18next'
import { HOSPITAL_COLOURS } from '@/lib/hospitals'

function Dot({ colour }: { colour: string }) {
  return (
    <span aria-hidden className="inline-flex size-6 shrink-0 items-center justify-center rounded-full border-2 border-white text-xs font-bold text-white shadow"
      style={{ background: colour }}>H</span>
  )
}

/** Key for the map: colour + icon + word for every kind of marker. */
export function MapLegend({ counts }: { counts: { known: number; unknown: number } | null }) {
  const { t } = useTranslation()
  return (
    <section aria-label={t('legend.title')} className="rounded-lg border bg-background/95 p-2 text-sm shadow-md">
      <h2 className="sr-only">{t('legend.title')}</h2>
      <ul className="flex flex-col gap-1.5">
        <li className="flex items-center gap-2"><Dot colour={HOSPITAL_COLOURS.known} />
          {t('legend.hospitalKnown')}{counts ? ` (${counts.known})` : ''}</li>
        <li className="flex items-center gap-2"><Dot colour={HOSPITAL_COLOURS.unknown} />
          {t('legend.hospitalUnknown')}{counts ? ` (${counts.unknown})` : ''}</li>
      </ul>
    </section>
  )
}
