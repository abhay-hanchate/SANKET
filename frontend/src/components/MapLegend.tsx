import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ChevronDown, Map as MapIcon } from 'lucide-react'
import { useTime } from '@/lib/format'
import { HOSPITAL_COLOURS } from '@/lib/hospitals'
import { RAIN_COLOURS, RAIN_TEXT, TUNNEL_COLOUR, type RainLevel } from '@/lib/hazards'

function Dot({ colour, text, mark }: { colour: string; text: string; mark: string }) {
  return (
    <span aria-hidden className="inline-flex size-6 shrink-0 items-center justify-center rounded-full border-2 border-white text-xs font-bold shadow"
      style={{ background: colour, color: text }}>{mark}</span>
  )
}

const LEVELS: RainLevel[] = ['low', 'flood_risk', 'severe', 'unknown']

/** Key for the map: colour + mark + word for every kind of marker. Collapsed by default on phones. */
export function MapLegend({ counts, rainFetchedAt }: { counts: { known: number; unknown: number } | null; rainFetchedAt?: string | null }) {
  const { t } = useTranslation()
  const time = useTime()
  const [open, setOpen] = useState(() => typeof window.matchMedia !== 'function' || window.matchMedia('(min-width: 768px)').matches)
  return (
    <section aria-label={t('legend.title')} className="rounded-lg border bg-background/95 text-sm shadow-md">
      <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)}
        className="flex min-h-12 w-full items-center gap-2 px-3 text-base font-semibold">
        <MapIcon aria-hidden className="size-5" />
        {t('legend.title')}
        <ChevronDown aria-hidden className={`ml-auto size-5 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      {open ? (
        <div className="flex flex-col gap-2 px-2 pb-2">
          <ul className="flex flex-col gap-1.5">
            <li className="flex items-center gap-2"><Dot colour={HOSPITAL_COLOURS.known} text="#fff" mark="H" />
              {t('legend.hospitalKnown')}{counts ? ` (${counts.known})` : ''}</li>
            <li className="flex items-center gap-2"><Dot colour={HOSPITAL_COLOURS.unknown} text="#fff" mark="H" />
              {t('legend.hospitalUnknown')}{counts ? ` (${counts.unknown})` : ''}</li>
          </ul>
          <div>
            <h3 className="font-semibold">{t('legend.floodTitle')}</h3>
            <ul className="flex flex-col gap-1.5">
              {LEVELS.map((l) => (
                <li key={l} className="flex items-center gap-2">
                  <Dot colour={RAIN_COLOURS[l]} text={RAIN_TEXT[l]} mark="≈" />
                  {t(`legend.flood.${l}`)}
                </li>
              ))}
            </ul>
            <p className="text-xs text-muted-foreground">{t('legend.rainAt', { time: time(rainFetchedAt) })}</p>
          </div>
          <p className="flex items-center gap-2">
            <svg aria-hidden width="24" height="8" className="shrink-0"><line x1="0" y1="4" x2="24" y2="4" stroke={TUNNEL_COLOUR} strokeWidth="4" strokeDasharray="6 4" /></svg>
            {t('legend.tunnel')}
          </p>
        </div>
      ) : null}
    </section>
  )
}
