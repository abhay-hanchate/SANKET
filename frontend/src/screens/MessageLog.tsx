import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { MessageSquareText, Smartphone } from 'lucide-react'
import { useScreenSources } from '@/lib/data-sources-context'
import { useTime } from '@/lib/format'
import { useLive } from '@/lib/handshake'
import type { ScreenSource } from '@/lib/provenance'

/** S8.2 Message log (plan.md §5, screen 8): every SMS Goldline would send. No SMS provider. */
type Role = 'family' | 'hospital' | 'crew'
type Lang = 'en' | 'hi' | 'mr'
type Msg = { id: number; case_token: string; recipient_role: Role; phone_masked: string; demo_recipient: boolean; language: Lang
  text: string; channel: 'sms' | 'voice'; trigger: string; created_at: string; status: string }

const SOURCES: ScreenSource[] = [
  { id: 'sanket_sms_log', name: 'Goldline message log (this system’s database)', kind: 'live', usedForKey: 'dataSources.usedFor.messages' },
]
const REFRESH_MS = 15_000
const ROLES: Role[] = ['family', 'hospital', 'crew']
const LANGS: Lang[] = ['en', 'hi', 'mr']
const URL_RE = /(https?:\/\/\S+)/

async function fetchMessages(f: { case: string; role: Role | null; language: Lang | null }): Promise<Msg[]> {
  const q = new URLSearchParams()
  if (f.case.trim()) q.set('case', f.case.trim())
  if (f.role) q.set('role', f.role)
  if (f.language) q.set('language', f.language)
  const r = await fetch(`/api/messages?${q.toString()}`)
  if (!r.ok) throw new Error(`/api/messages: HTTP ${r.status}`)
  return ((await r.json()) as { messages: Msg[] }).messages
}

/** The message text with its link made tappable; a /family/<token> link opens inside this app. */
function MessageText({ text }: { text: string }) {
  return <>{text.split(URL_RE).map((part, i) => {
    if (!URL_RE.test(part)) return <span key={i}>{part}</span>
    const path = (() => { try { return new URL(part).pathname } catch { return null } })()
    return path?.startsWith('/family/')
      ? <Link key={i} to={path} className="break-all font-semibold text-blue-800 underline">{part}</Link>
      : <a key={i} href={part} className="break-all text-blue-800 underline">{part}</a>
  })}</>
}

function Chips<T extends string>({ label, value, options, onChange, render }: { label: string; value: T | null; options: T[]; onChange: (v: T | null) => void; render: (v: T) => string }) {
  const { t } = useTranslation()
  return (
    <div role="group" aria-label={label} className="flex flex-wrap items-center gap-2">
      <span aria-hidden className="w-full text-base font-medium">{label}</span>
      {[null, ...options].map((o) => (
        <button key={o ?? 'all'} type="button" aria-pressed={value === o} onClick={() => onChange(o)}
          className={`min-h-12 rounded-md border-2 px-4 text-base font-medium ${value === o ? 'border-black bg-black text-white' : 'border-slate-300 bg-white'}`}>
          {o === null ? t('messages.all') : render(o)}
        </button>
      ))}
    </div>
  )
}

export default function MessageLog() {
  const { t } = useTranslation()
  const time = useTime()
  useScreenSources(SOURCES)
  const [caseQ, setCaseQ] = useState('')
  const [role, setRole] = useState<Role | null>(null)
  const [language, setLanguage] = useState<Lang | null>(null)
  const [msgs, setMsgs] = useState<Msg[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [selected, setSelected] = useState<number | null>(null)

  const load = useCallback(() => {
    fetchMessages({ case: caseQ, role, language }).then((m) => { setMsgs(m); setFailed(false) })
      .catch((e: unknown) => { console.error(e); setFailed(true) })
  }, [caseQ, role, language])
  useEffect(() => { load(); const id = window.setInterval(load, REFRESH_MS); return () => window.clearInterval(id) }, [load])
  // new messages come with destination changes and arrivals: reload at once
  useLive('/ws/dispatcher', (m) => { if (m.type === 'destination' || m.type === 'arrived') load() })

  const shown = msgs?.find((m) => m.id === selected) ?? msgs?.[0] ?? null
  return (
    <section className="mx-auto grid w-full max-w-6xl gap-4 p-4 lg:grid-cols-[1fr_360px]">
      <div className="flex min-w-0 flex-col gap-3">
        <h1 className="flex items-center gap-2 text-2xl font-bold"><MessageSquareText aria-hidden className="size-7" />{t('messages.title')}</h1>
        <p className="text-base text-muted-foreground">{t('messages.rule')}</p>
        <label className="flex flex-col gap-1 text-base font-medium">{t('messages.case')}
          <input value={caseQ} onChange={(e) => setCaseQ(e.target.value.toUpperCase())} placeholder="C-XXXXXX" className="min-h-12 max-w-xs rounded-md border px-3 token text-lg" />
        </label>
        <Chips label={t('messages.role')} value={role} options={ROLES} onChange={setRole} render={(r) => t(`messages.roles.${r}`)} />
        <Chips label={t('messages.language')} value={language} options={LANGS} onChange={setLanguage} render={(l) => t(`language.${l}`)} />
        {failed ? <p role="alert" className="text-lg text-amber-800">{t('messages.loadError')}</p> : null}
        {msgs === null ? <p>{t('hospital.loading')}</p> : msgs.length === 0 ? <p className="text-lg">{t('messages.empty')}</p> : (
          <ul className="flex flex-col gap-2" aria-label={t('messages.list', { n: msgs.length })}>
            {msgs.map((m) => (
              <li key={m.id}>
                <button type="button" onClick={() => setSelected(m.id)} aria-pressed={shown?.id === m.id}
                  className={`flex w-full flex-col gap-1 rounded-md border-2 p-3 text-start ${shown?.id === m.id ? 'border-black' : 'border-slate-200'}`}>
                  <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-base">
                    <span className="token font-semibold">{m.case_token}</span>
                    <span>{t(`messages.triggers.${m.trigger}`, { defaultValue: m.trigger })}</span>
                    <span>{t(`messages.roles.${m.recipient_role}`)} · {t(`language.${m.language}`)} · {m.channel.toUpperCase()}</span>
                    <span className="text-muted-foreground">{time(m.created_at)}</span>
                  </span>
                  <span className="token text-sm">{m.phone_masked}{m.demo_recipient ? ` — ${t('messages.demo')}` : ''} · {t(`messages.status.${m.status}`, { defaultValue: m.status })}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <aside aria-label={t('messages.preview')} className="lg:sticky lg:top-4 lg:self-start">
        <div className="mx-auto flex w-full max-w-[340px] flex-col gap-3 rounded-[2rem] border-8 border-slate-900 bg-slate-100 p-4">
          <p className="flex items-center justify-center gap-2 text-sm text-slate-700"><Smartphone aria-hidden className="size-4" />
            {shown ? <>{shown.phone_masked}{shown.demo_recipient ? ` (${t('messages.demo')})` : ''}</> : t('messages.preview')}</p>
          {shown ? (
            <div lang={shown.language} className="max-w-[90%] self-start rounded-2xl rounded-bl-sm bg-white p-3 text-base leading-relaxed shadow">
              <MessageText text={shown.text} />
              <p className="mt-1 text-end text-xs text-slate-500">{time(shown.created_at)}</p>
            </div>
          ) : <p className="py-10 text-center text-slate-600">{t('messages.noPreview')}</p>}
        </div>
      </aside>
    </section>
  )
}
