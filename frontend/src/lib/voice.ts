import { useCallback, useEffect, useState } from 'react'
import type { Progress } from '@/lib/progress'

/** S5.3 voice prompts with the Web Speech API (speechSynthesis). Text on screen is always the fallback:
 * if the device has no voice for the chosen language we do not speak, rather than read Hindi/Marathi with a wrong voice. */
export type VoiceStatus = 'unsupported' | 'loading' | 'no_voice' | 'ready'
export const SPEECH_LANG: Record<string, string> = { en: 'en-IN', hi: 'hi-IN', mr: 'mr-IN' }
const STORE = 'sanket.driver.voice'
export const VOICE_WAIT_MS = 3000  // getVoices() can be empty until 'voiceschanged'; after this, empty means none
export const NEAR_M = 100  // "Now: …" when the turn is this close (our choice: ~7 s at 50 km/h)

type V = { lang: string; name: string; default?: boolean }
/** Exact region first (hi-IN), then any voice of the language (hi). */
export function pickVoice<T extends V>(voices: T[], lang: string): T | null {
  const want = (SPEECH_LANG[lang] ?? lang).toLowerCase()
  const norm = (v: V) => v.lang.toLowerCase().replace('_', '-')
  return voices.find((v) => norm(v) === want) ?? voices.find((v) => norm(v).split('-')[0] === want.split('-')[0]) ?? null
}

export function useVoice(lang: string) {
  const synth = typeof window !== 'undefined' && 'speechSynthesis' in window ? window.speechSynthesis : null
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>(() => synth?.getVoices() ?? [])
  const [waited, setWaited] = useState(false)
  const [enabled, setEnabledState] = useState(() => localStorage.getItem(STORE) === 'on')
  useEffect(() => {
    if (!synth) return
    const on = () => setVoices(synth.getVoices())
    synth.addEventListener('voiceschanged', on)
    on()
    const timer = setTimeout(() => setWaited(true), VOICE_WAIT_MS)
    return () => { synth.removeEventListener('voiceschanged', on); clearTimeout(timer) }
  }, [synth])
  const voice = pickVoice(voices, lang)
  const status: VoiceStatus = !synth ? 'unsupported' : voices.length === 0 && !waited ? 'loading' : voice ? 'ready' : 'no_voice'
  const speak = useCallback((text: string, interrupt = false) => {
    if (!synth || !voice) return false
    if (interrupt) synth.cancel()  // "Now, …" must not wait behind an older prompt
    const u = new SpeechSynthesisUtterance(text)
    u.voice = voice; u.lang = voice.lang
    synth.speak(u)
    return true
  }, [synth, voice])
  const setEnabled = useCallback((v: boolean) => {
    localStorage.setItem(STORE, v ? 'on' : 'off'); setEnabledState(v)
    if (!v) synth?.cancel()
  }, [synth])
  return { status, enabled, setEnabled, speak, voiceName: voice?.name ?? null }
}

/** What to say for this progress update, given what was already said. Pure, so it is unit-tested. */
export type Said = { turn: number | null; near: boolean }
export function announcement(said: Said, p: Progress | null): { kind: 'ahead' | 'now'; said: Said } | null {
  if (!p?.next || p.toNextM == null) return null
  const id = p.next.interval[0]
  if (id !== said.turn) return { kind: p.toNextM <= NEAR_M ? 'now' : 'ahead', said: { turn: id, near: p.toNextM <= NEAR_M } }
  if (!said.near && p.toNextM <= NEAR_M) return { kind: 'now', said: { turn: id, near: true } }
  return null
}
