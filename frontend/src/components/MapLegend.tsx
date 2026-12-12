import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ChevronDown, EyeOff, Map as MapIcon } from 'lucide-react'
import { useTime } from '@/lib/format'
import { ALL_LAYERS_ON, type LayerKey, type LayerVisibility } from '@/lib/layers'
import { HOSPITAL_COLOURS } from '@/lib/hospitals'
import { RAIN_COLOURS, RAIN_TEXT, TUNNEL_COLOUR, type RainLevel } from '@/lib/hazards'

function Dot({ colour, text, mark }: { colour: string; text: string; mark: string }) {
  return (
    <span aria-hidden className="inline-flex size-6 shrink-0 items-center justify-center rounded-full border-2 border-white text-xs font-bold shadow"
      style={{ background: colour, color: text }}>{mark}</span>
  )
}

const LEVELS: RainLevel[] = ['low', 'flood_risk', 'severe', 'unknown']


/** On/off switch for one map layer: ≥48 px tall, says "On"/"Off" in words, not only by colour. */
function LayerSwitch({ label, on, onChange }: { label: string; on: boolean; onChange: (on: boolean) => void }) {
  const { t } = useTranslation()
  return (
    <button type="button" role="switch" aria-checked={on} onClick={() => onChange(!on)}
      className="flex min-h-12 w-full items-center gap-2 rounded-md px-1 text-left text-sm font-semibold hover:bg-muted">
      <span aria-hidden className={`relative inline-flex h-6 w-11 shrink-0 rounded-full border-2 transition-colors ${on ? 'border-[#0b5cad] bg-[#0b5cad]' : 'border-slate-500 bg-slate-200'}`}>
        <span className={`absolute top-0.5 size-4 rounded-full bg-white shadow transition-all ${on ? 'left-5' : 'left-0.5'}`} />
      </span>
      <span className="flex-1">{label}</span>
      <span className="text-xs font-normal text-muted-foreground">{on ? t('legend.on') : t('legend.off')}</span>
    </button>
  )
}

/** Key for the map: colour + mark + word for every kind of marker. Collapsed by default on phones. */
export function MapLegend({ counts, rainFetchedAt, visible = ALL_LAYERS_ON, onVisibleChange }: {
  counts: { known: number; unknown: number } | null
  rainFetchedAt?: string | null
  visible?: LayerVisibility
  onVisibleChange?: (v: LayerVisibility) => void
}) {
  const { t } = useTranslation()
  const time = useTime()
  const set = (k: LayerKey) => (on: boolean) => onVisibleChange?.({ ...visible, [k]: on })
  const [open, setOpen] = useState(() => typeof window.matchMedia !== 'function' || window.matchMedia('(min-width: 768px)').matches)
  return (
    <section aria-label={t('legend.title')} className="w-80 max-w-full rounded-lg border bg-background/95 text-sm shadow-md">
      <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)}
        className="flex min-h-12 w-full items-center gap-2 px-3 text-base font-semibold">
        <MapIcon aria-hidden className="size-5" />
        {t('legend.title')}
        <ChevronDown aria-hidden className={`ml-auto size-5 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      {!visible.flood ? (
        <p role="status" className="mx-2 mb-2 flex items-start gap-1.5 rounded-md border border-amber-700 bg-amber-50 p-2 text-sm text-amber-950">
          <EyeOff aria-hidden className="mt-0.5 size-4 shrink-0" />{t('legend.floodHidden')}
        </p>
      ) : null}
      {open ? (
        <div className="flex flex-col gap-2 px-2 pb-2">
          {onVisibleChange ? <LayerSwitch label={t('legend.layer.hospitals')} on={visible.hospitals} onChange={set('hospitals')} /> : null}
          <ul className="flex flex-col gap-1.5">
            <li className="flex items-center gap-2"><Dot colour={HOSPITAL_COLOURS.known} text="#fff" mark="H" />
              {t('legend.hospitalKnown')}{counts ? ` (${counts.known})` : ''}</li>
            <li className="flex items-center gap-2"><Dot colour={HOSPITAL_COLOURS.unknown} text="#fff" mark="H" />
              {t('legend.hospitalUnknown')}{counts ? ` (${counts.unknown})` : ''}</li>
          </ul>
          <div>
            {onVisibleChange
              ? <LayerSwitch label={t('legend.floodTitle')} on={visible.flood} onChange={set('flood')} />
              : <h3 className="font-semibold">{t('legend.floodTitle')}</h3>}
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
          {onVisibleChange ? <LayerSwitch label={t('legend.layer.tunnels')} on={visible.tunnels} onChange={set('tunnels')} /> : null}
          <p className="flex items-center gap-2">
            <svg aria-hidden width="24" height="8" className="shrink-0"><line x1="0" y1="4" x2="24" y2="4" stroke={TUNNEL_COLOUR} strokeWidth="4" strokeDasharray="6 4" /></svg>
            {t('legend.tunnel')}
          </p>
        </div>
      ) : null}
    </section>
  )
}
