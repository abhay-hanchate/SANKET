import { describe, expect, it } from 'vitest'
import { distM, offRoute, progress, signKey, type Instruction } from '@/lib/progress'

// Points and instructions copied from the live GraphHopper route Hindmata -> Hinduja (2026-12-13), shortened.
const C: [number, number][] = [[72.842, 19.0096], [72.842, 19.0106], [72.842, 19.0116], [72.843, 19.0116]]
const I: Instruction[] = [
  { sign: 0, street_name: 'Dr Babasaheb Ambedkar Marg (Vincent Road)', distance_m: 222, interval: [0, 2], exit_number: null },
  { sign: 2, street_name: 'Lady Jamshedji Road', distance_m: 105, interval: [2, 3], exit_number: null },
  { sign: 4, street_name: null, distance_m: 0, interval: [3, 3], exit_number: null },
]

describe('route progress', () => {
  it('measures distance like haversine (0.001° lat ≈ 111 m)', () => {
    expect(distM(C[0], C[1])).toBeCloseTo(111.2, 0)
  })
  it('finds the next turn and the distance to it from a point on the line', () => {
    const p = progress({ lat: 19.0101, lon: 72.842 }, C, I)!
    expect(p.offM).toBeLessThan(1)
    expect(p.next?.street_name).toBe('Lady Jamshedji Road')
    expect(p.toNextM).toBeCloseTo(166.8, 0)
    expect(p.remainingM).toBeCloseTo(166.8 + 105.1, 0)
  })
  it('flags off-route beyond 50 m or the GPS accuracy', () => {
    const p = progress({ lat: 19.0101, lon: 72.8435 }, C, I)!
    expect(offRoute(p.offM, 10)).toBe(true)
    expect(offRoute(p.offM, 500)).toBe(false)
  })
  it('maps unknown signs to "follow the route"', () => {
    expect(signKey(2)).toBe('driver.sign.2')
    expect(signKey(-98)).toBe('driver.sign.u')
    expect(signKey(42)).toBe('driver.sign.other')
  })
})
