import { describe, expect, it } from 'vitest'
import i18n from '@/i18n'
import { switchText } from '@/lib/switch'

const A = { id: 'h:osm:way/113716576', name: 'P D Hinduja Hospital & Medical Research Centre (Mahim)' }
const B = { id: 'h:osm:way/1', name: 'Bombay Hospital' }  // test input

describe('switch sentence', () => {
  it('names who said no, why, and where to go now', () => {
    const t = i18n.getFixedT('en')
    expect(switchText(t, { from: A, to: B, why: 'declined', reason: 'no_bed', at: '' }))
      .toBe('Re-routed: P D Hinduja Hospital & Medical Research Centre (Mahim) said no (No bed). Now go to Bombay Hospital.')
    expect(switchText(t, { from: A, to: B, why: 'timeout', reason: null, at: '' })).toContain('did not answer in 90 s')
    expect(switchText(t, { from: A, to: null, why: 'timeout', reason: null, at: '' })).toContain('there is no backup yet. Keep driving')
  })
  it('is translated', () => {
    expect(switchText(i18n.getFixedT('hi'), { from: A, to: B, why: 'timeout', reason: null, at: '' })).toContain('अब Bombay Hospital जाएँ')
  })
})
