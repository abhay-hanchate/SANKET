import { describe, expect, it } from 'vitest'
import { announcement, pickVoice } from '@/lib/voice'
import type { Progress } from '@/lib/progress'

// Voice names as listed by Chrome on Windows (test input).
const V = [{ lang: 'en-US', name: 'Google US English' }, { lang: 'en-IN', name: 'Microsoft Heera - English (India)' }, { lang: 'hi_IN', name: 'Google हिन्दी' }]
const p = (at: number, toNextM: number): Progress => ({ offM: 0, remainingM: 2000, toNextM,
  next: { sign: 2, street_name: 'Lady Jamshedji Road', distance_m: 700, interval: [at, at + 3], exit_number: null } })

describe('voice', () => {
  it('picks the exact region first, then the language, else none', () => {
    expect(pickVoice(V, 'en')?.name).toBe('Microsoft Heera - English (India)')
    expect(pickVoice(V, 'hi')?.name).toBe('Google हिन्दी')
    expect(pickVoice(V, 'mr')).toBeNull()
  })
  it('says a turn once ahead, once at <= 100 m, and again for the next turn', () => {
    let s = { turn: null as number | null, near: false }
    const a = announcement(s, p(45, 380)); expect(a?.kind).toBe('ahead'); s = a!.said
    expect(announcement(s, p(45, 250))).toBeNull()
    const b = announcement(s, p(45, 90)); expect(b?.kind).toBe('now'); s = b!.said
    expect(announcement(s, p(45, 40))).toBeNull()
    expect(announcement(s, p(48, 300))?.kind).toBe('ahead')
  })
})
