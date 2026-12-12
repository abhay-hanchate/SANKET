import { useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { ArrowLeft, Check, CircleAlert, LocateFixed, Send } from 'lucide-react'
import { CaseOptions } from '@/components/CaseOptions'
import { useScreenSources } from '@/lib/data-sources-context'
import { AGE_BANDS, CONDITIONS, createCase, SEXES, STABILISE_FIRST, VITALS, type NewCaseInput, type VitalKey } from '@/lib/cases'
import type { ScreenSource } from '@/lib/provenance'
import { cn } from '@/lib/utils'

const SOURCES: ScreenSource[] = [
  { id: 'crew_input', name: 'Crew / desk input on this screen', kind: 'live', usedForKey: 'dataSources.usedFor.caseInput' },
  { id: 'device_geolocation', name: 'This device’s location (browser geolocation)', kind: 'live', usedForKey: 'dataSources.usedFor.pickup' },
  { id: 'graphhopper', name: 'GraphHopper 11.1 routes on OpenStreetMap roads', kind: 'computed', url: 'https://www.graphhopper.com/open-source/', licence: 'Apache 2.0 (software); map data ODbL 1.0', usedForKey: 'dataSources.usedFor.routes' },
  { id: 'tomtom_flow', name: 'TomTom Traffic Flow API (flowSegmentData)', kind: 'live', url: 'https://developer.tomtom.com/traffic-api/documentation/traffic-flow/flow-segment-data', usedForKey: 'dataSources.usedFor.traffic' },
  { id: 'open_meteo_rain', name: 'Open-Meteo live rain at each flood spot', kind: 'live', url: 'https://open-meteo.com/', licence: 'CC BY 4.0', usedForKey: 'dataSources.usedFor.floodAvoid' },
  { id: 'danna_2026', name: "D'Anna et al., JAHA 2026: 43-min stroke bypass threshold", kind: 'real', url: 'https://doi.org/10.1161/JAHA.125.044364', usedForKey: 'dataSources.usedFor.bypass' },
]

/** Big single-choice buttons: ≥48 px, selected state shown by colour, a tick and aria-pressed. */
function Choice<T extends string>({ value, options, onChange, label, render }: {
  value: T | null
  options: readonly T[]
  onChange: (v: T | null) => void
  label: string
  render: (v: T) => ReactNode
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {options.map((o) => {
        const on = value === o
        return (
          <button key={o} type="button" aria-pressed={on} onClick={() => onChange(on ? null : o)}
            className={cn('flex min-h-12 items-center gap-2 rounded-lg border-2 bg-white px-3 text-base font-medium',
              on ? 'border-[#1D3FAF] bg-[#1D3FAF] text-white' : 'border-slate-300 hover:bg-muted')}>
            {on ? <Check aria-hidden className="size-5" /> : null}
            {render(o)}
          </button>
        )
      })}
    </div>
  )
}

type Geo = { status: 'idle' | 'asking' | 'denied' | 'error' } | { status: 'ok'; lat: number; lon: number; accuracy: number }

export default function NewCase() {
  const { t, i18n } = useTranslation()
  useScreenSources(SOURCES)
  const [condition, setCondition] = useState<NewCaseInput['condition'] | null>(null)
  const [ageBand, setAgeBand] = useState<NewCaseInput['age_band']>(null)
  const [sex, setSex] = useState<NewCaseInput['sex']>(null)
  // S8.1 the family's SMS language: starts as this screen's language, one tap to change
  const [familyLang, setFamilyLang] = useState<'en' | 'hi' | 'mr' | null>((['en', 'hi', 'mr'] as const).find((l) => l === i18n.resolvedLanguage) ?? 'en')
  const [vitals, setVitals] = useState<Partial<Record<VitalKey, string>>>({})
  const [geo, setGeo] = useState<Geo>({ status: 'idle' })
  const [submit, setSubmit] = useState<{ status: 'idle' | 'sending' } | { status: 'error'; message: string } | { status: 'done'; token: string }>({ status: 'idle' })

  const locate = () => {
    if (!('geolocation' in navigator)) { setGeo({ status: 'error' }); return }
    setGeo({ status: 'asking' })
    navigator.geolocation.getCurrentPosition(
      (p) => setGeo({ status: 'ok', lat: p.coords.latitude, lon: p.coords.longitude, accuracy: p.coords.accuracy }),
      (e) => setGeo({ status: e.code === e.PERMISSION_DENIED ? 'denied' : 'error' }),
      { enableHighAccuracy: true, timeout: 15000 },
    )
  }

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!condition) return
    const v: NewCaseInput['vitals'] = {}
    for (const { key } of VITALS) {
      const raw = vitals[key]?.trim()
      if (raw) v[key] = Number(raw)
    }
    setSubmit({ status: 'sending' })
    try {
      const r = await createCase({
        condition, age_band: ageBand, sex, vitals: v,
        pickup_lat: geo.status === 'ok' ? geo.lat : null, pickup_lon: geo.status === 'ok' ? geo.lon : null,
        family_language: familyLang,
      })
      setSubmit({ status: 'done', token: r.case_token })
    } catch (err) {
      setSubmit({ status: 'error', message: err instanceof Error ? err.message : String(err) })
    }
  }

  if (submit.status === 'done') {
    return (
      <section className="mx-auto flex w-full max-w-2xl flex-col gap-4 p-4">
        <h1 className="text-2xl font-semibold">{t('newCase.created')}</h1>
        <p className="text-base">{t('newCase.tokenIs')}</p>
        <p className="rounded-lg border-2 border-[#1D3FAF] p-4 text-center token text-4xl font-bold tracking-widest" lang="en">{submit.token}</p>
        <CaseOptions token={submit.token} />
        <Link to="/dispatcher" className="flex min-h-12 items-center justify-center gap-2 rounded-lg border px-4 text-base font-medium hover:bg-muted">
          <ArrowLeft aria-hidden className="size-5" />{t('newCase.back')}
        </Link>
      </section>
    )
  }

  return (
    <form onSubmit={onSubmit} className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-4" noValidate>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">{t('newCase.title')}</h1>
        <Link to="/dispatcher" className="flex min-h-12 items-center gap-2 rounded-lg border px-3 text-base hover:bg-muted">
          <ArrowLeft aria-hidden className="size-5" />{t('newCase.back')}
        </Link>
      </div>
      <p className="rounded-md border-l-4 border-primary bg-muted p-3 text-base">{t('newCase.noName')}</p>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-2 text-lg font-semibold">{t('newCase.condition')} <span className="text-base font-normal text-muted-foreground">({t('newCase.required')})</span></legend>
        <Choice label={t('newCase.condition')} value={condition} options={CONDITIONS} onChange={setCondition}
          render={(c) => <>{t(`condition.${c}`)}</>} />
        {condition && STABILISE_FIRST.includes(condition) ? (
          <p className="flex items-start gap-2 rounded-md border border-amber-700 bg-amber-50 p-2 text-base text-amber-950">
            <CircleAlert aria-hidden className="mt-0.5 size-5 shrink-0" />{t('newCase.stabiliseFirst')}
          </p>
        ) : null}
      </fieldset>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-2 text-lg font-semibold">{t('newCase.ageBand')}</legend>
        <Choice label={t('newCase.ageBand')} value={ageBand} options={AGE_BANDS} onChange={setAgeBand} render={(a) => <>{t(`ageBand.${a}`)}</>} />
      </fieldset>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-2 text-lg font-semibold">{t('newCase.sex')}</legend>
        <Choice label={t('newCase.sex')} value={sex} options={SEXES} onChange={setSex} render={(s) => <>{t(`sex.${s}`)}</>} />
      </fieldset>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-2 text-lg font-semibold">{t('newCase.familyLanguage')}</legend>
        <Choice label={t('newCase.familyLanguage')} value={familyLang} options={['en', 'hi', 'mr'] as const} onChange={setFamilyLang} render={(l) => <>{t(`language.${l}`)}</>} />
        <p className="text-base text-muted-foreground">{t('newCase.familyLanguageHelp')}</p>
      </fieldset>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-lg font-semibold">{t('newCase.vitals')}</legend>
        <p className="text-sm text-muted-foreground">{t('newCase.vitalsHint')}</p>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {VITALS.map(({ key, min, max }) => {
            const raw = vitals[key] ?? ''
            const n = Number(raw)
            const bad = raw.trim() !== '' && (!Number.isInteger(n) || n < min || n > max)
            return (
              <label key={key} className="flex flex-col gap-1 text-base">
                <span>{t(`vital.${key}`)}</span>
                <input inputMode="numeric" value={raw} aria-invalid={bad}
                  onChange={(e) => setVitals((v) => ({ ...v, [key]: e.target.value.replace(/[^0-9]/g, '') }))}
                  className={cn('min-h-12 rounded-md border-2 bg-white px-3 text-lg', bad ? 'border-red-700' : 'border-slate-300')} />
                {bad ? <span className="text-sm text-red-800">{t('newCase.outOfRange', { min, max })}</span> : null}
              </label>
            )
          })}
        </div>
      </fieldset>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-2 text-lg font-semibold">{t('newCase.pickup')}</legend>
        <button type="button" onClick={locate} className="flex min-h-12 items-center gap-2 self-start rounded-lg border-2 bg-white px-3 text-base font-medium hover:bg-muted">
          <LocateFixed aria-hidden className="size-5" />{t('newCase.useLocation')}
        </button>
        <p role="status" className="text-base">
          {geo.status === 'ok'
            ? t('newCase.locationOk', { lat: geo.lat.toFixed(5), lon: geo.lon.toFixed(5), acc: Math.round(geo.accuracy) })
            : t(`newCase.location.${geo.status}`)}
        </p>
      </fieldset>

      {submit.status === 'error' ? (
        <p role="alert" className="rounded-md border border-red-700 bg-red-50 p-2 text-base text-red-900">{t('newCase.error')}</p>
      ) : null}
      <button type="submit" disabled={!condition || submit.status === 'sending' || VITALS.some(({ key, min, max }) => {
        const raw = vitals[key]?.trim(); if (!raw) return false; const n = Number(raw); return n < min || n > max })}
        className="flex min-h-14 items-center justify-center gap-2 rounded-lg bg-[#1D3FAF] px-4 text-lg font-semibold text-white disabled:opacity-50">
        <Send aria-hidden className="size-5" />{submit.status === 'sending' ? t('newCase.sending') : t('newCase.create')}
      </button>
      {!condition ? <p className="text-sm text-muted-foreground">{t('newCase.pickCondition')}</p> : null}
    </form>
  )
}
