import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ArrowDownRight, ArrowRight, ArrowUpRight, Ban, Check, ClipboardPen, Flag, Send, X } from 'lucide-react'
import { CONDITIONS } from '@/lib/cases'
import { sendArrived, sendCrewUpdate, sendTurnedAway, type Trend } from '@/lib/drive'
import { useTime } from '@/lib/format'

/** S5.6 condition update in 3 taps: condition (current one pre-selected) → trend → send. */
type Condition = (typeof CONDITIONS)[number]

const TREND: Record<Trend, { icon: typeof ArrowUpRight; style: string }> = {
  better: { icon: ArrowUpRight, style: 'border-green-800 bg-green-50 text-green-950' },
  same: { icon: ArrowRight, style: 'border-slate-700 bg-slate-50 text-slate-950' },
  worse: { icon: ArrowDownRight, style: 'border-red-800 bg-red-50 text-red-950' },
}

export function CrewUpdate({ token, current }: { token: string; current: string | null }) {
  const { t } = useTranslation()
  const time = useTime()
  const [open, setOpen] = useState(false)
  const [condition, setCondition] = useState<Condition | null>(null)
  const [trend, setTrend] = useState<Trend | null>(null)
  const [state, setState] = useState<{ kind: 'idle' | 'sending' | 'error' } | { kind: 'sent'; at: string }>({ kind: 'idle' })
  const [arrived, setArrived] = useState<{ kind: 'idle' | 'sending' | 'error' } | { kind: 'done'; at: string }>({ kind: 'idle' })
  const arrive = () => {
    setArrived({ kind: 'sending' })
    sendArrived(token).then((r) => setArrived({ kind: 'done', at: r.at })).catch((e: unknown) => { console.error(e); setArrived({ kind: 'error' }) })
  }
  const [refused, setRefused] = useState<'idle' | 'confirm' | 'sending' | 'done' | 'error'>('idle')
  const turnAway = () => {
    setRefused('sending')
    sendTurnedAway(token).then(() => { setRefused('done'); setArrived({ kind: 'idle' }) }).catch((e: unknown) => { console.error(e); setRefused('error') })
  }
  const chosen = condition ?? (CONDITIONS.includes(current as Condition) ? (current as Condition) : null)

  if (!open) {
    return (
      <div className="flex flex-wrap items-center gap-3 border-t bg-white p-3">
        <button type="button" onClick={() => { setOpen(true); setTrend(null); setCondition(null); setState({ kind: 'idle' }) }}
          className="inline-flex min-h-14 items-center gap-2 rounded-md bg-black px-5 text-xl font-semibold text-white">
          <ClipboardPen aria-hidden className="size-6" />{t('crewUpdate.open')}
        </button>
        <button type="button" onClick={arrive} disabled={arrived.kind === 'sending' || arrived.kind === 'done'}
          className="inline-flex min-h-14 items-center gap-2 rounded-md border-2 border-green-800 bg-green-50 px-5 text-xl font-semibold text-green-950 disabled:opacity-60">
          <Flag aria-hidden className="size-6" />{t('driver.arrived.button')}
        </button>
        {refused === 'confirm' ? (
          <span className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={turnAway} className="inline-flex min-h-14 items-center gap-2 rounded-md bg-red-800 px-5 text-xl font-bold text-white">
              <Ban aria-hidden className="size-6" />{t('driver.refused.confirm')}
            </button>
            <button type="button" onClick={() => setRefused('idle')} className="min-h-14 rounded-md border px-4 text-lg">{t('crewUpdate.close')}</button>
          </span>
        ) : (
          <button type="button" onClick={() => setRefused('confirm')} disabled={refused === 'sending'}
            className="inline-flex min-h-14 items-center gap-2 rounded-md border-2 border-red-800 px-5 text-xl font-semibold text-red-900 disabled:opacity-60">
            <Ban aria-hidden className="size-6" />{t('driver.refused.button')}
          </button>
        )}
        {refused === 'done' ? <p role="status" className="text-lg font-semibold text-red-900">{t('driver.refused.done')}</p> : null}
        {refused === 'error' ? <p role="alert" className="text-lg font-semibold text-red-800">{t('driver.refused.error')}</p> : null}
        {arrived.kind === 'done' ? <p role="status" className="flex items-center gap-2 text-lg text-green-900"><Check aria-hidden className="size-6" />{t('driver.arrived.done', { time: time(arrived.at) })}</p> : null}
        {arrived.kind === 'error' ? <p role="alert" className="text-lg font-semibold text-red-800">{t('driver.arrived.error')}</p> : null}
        {state.kind === 'sent' ? <p role="status" className="flex items-center gap-2 text-lg text-green-900"><Check aria-hidden className="size-6" />{t('crewUpdate.sent', { time: time(state.at) })}</p> : null}
      </div>
    )
  }
  const send = () => {
    if (!chosen || !trend) return
    setState({ kind: 'sending' })
    sendCrewUpdate(token, chosen, trend).then((r) => { setState({ kind: 'sent', at: r.at }); setOpen(false) })
      .catch((e: unknown) => { console.error(e); setState({ kind: 'error' }) })
  }
  return (
    <section aria-label={t('crewUpdate.title')} className="flex flex-col gap-3 border-t-4 border-black bg-white p-3">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">{t('crewUpdate.title')}</h2>
        <button type="button" onClick={() => setOpen(false)} className="inline-flex min-h-12 items-center gap-1 rounded-md border px-3 text-lg">
          <X aria-hidden className="size-5" />{t('crewUpdate.close')}
        </button>
      </div>
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-lg font-semibold">{t('crewUpdate.step1')}</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {CONDITIONS.map((c) => (
            <button key={c} type="button" aria-pressed={chosen === c} onClick={() => setCondition(c)}
              className={`min-h-14 rounded-md border-2 px-3 text-start text-lg font-medium ${chosen === c ? 'border-black bg-black text-white' : 'border-slate-300'}`}>
              {chosen === c ? <Check aria-hidden className="me-1 inline size-5" /> : null}{t(`condition.${c}`)}
            </button>
          ))}
        </div>
      </fieldset>
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-lg font-semibold">{t('crewUpdate.step2')}</legend>
        <div className="grid grid-cols-3 gap-2">
          {(Object.keys(TREND) as Trend[]).map((k) => {
            const I = TREND[k].icon
            return (
              <button key={k} type="button" aria-pressed={trend === k} onClick={() => setTrend(k)}
                className={`flex min-h-16 items-center justify-center gap-2 rounded-md border-2 text-xl font-semibold ${TREND[k].style} ${trend === k ? 'ring-4 ring-black' : ''}`}>
                <I aria-hidden className="size-7" />{t(`crewUpdate.trend.${k}`)}
              </button>
            )
          })}
        </div>
      </fieldset>
      <button type="button" disabled={!chosen || !trend || state.kind === 'sending'} onClick={send}
        className="inline-flex min-h-16 items-center justify-center gap-2 rounded-md bg-blue-800 text-2xl font-bold text-white disabled:bg-slate-300 disabled:text-slate-700">
        <Send aria-hidden className="size-7" />{t('crewUpdate.send')}
      </button>
      {state.kind === 'error' ? <p role="alert" className="text-lg font-semibold text-red-800">{t('crewUpdate.error')}</p> : null}
    </section>
  )
}
