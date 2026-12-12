/** S5.2 route progress: where the ambulance is on the route line, what is left, and the next manoeuvre.
 * Pure functions over the GraphHopper route (coordinates [lon, lat] + instruction intervals). */

export type Instruction = { sign: number; street_name: string | null; distance_m: number; interval: [number, number]; exit_number: number | null }
export type Pos = { lat: number; lon: number }
export type Snap = { seg: number; t: number; offM: number }
export type Progress = { offM: number; remainingM: number; next: Instruction | null; toNextM: number | null }

const R = 6371008.8
const rad = (d: number) => (d * Math.PI) / 180

export function distM(a: [number, number], b: [number, number]): number {
  const dLat = rad(b[1] - a[1]), dLon = rad(b[0] - a[0])
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dLon / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(h))
}

/** Nearest point on the line: segment index, fraction along it, and distance off the line (local flat projection; fine at city scale). */
export function snap(p: Pos, coords: [number, number][]): Snap {
  const kx = Math.cos(rad(p.lat)) * R * (Math.PI / 180), ky = R * (Math.PI / 180)
  let best: Snap = { seg: 0, t: 0, offM: Infinity }
  for (let i = 0; i < coords.length - 1; i++) {
    const ax = (coords[i][0] - p.lon) * kx, ay = (coords[i][1] - p.lat) * ky
    const bx = (coords[i + 1][0] - p.lon) * kx, by = (coords[i + 1][1] - p.lat) * ky
    const dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy
    const t = len2 === 0 ? 0 : Math.min(1, Math.max(0, -(ax * dx + ay * dy) / len2))
    const d = Math.hypot(ax + t * dx, ay + t * dy)
    if (d < best.offM) best = { seg: i, t, offM: d }
  }
  if (coords.length === 1) best = { seg: 0, t: 0, offM: distM([p.lon, p.lat], coords[0]) }
  return best
}

/** Distance along the line from the snapped point to coordinate index `to` (0 if already past it). */
function along(s: Snap, coords: [number, number][], to: number): number {
  if (to <= s.seg) return 0
  let d = (1 - s.t) * distM(coords[s.seg], coords[s.seg + 1])
  for (let i = s.seg + 1; i < to; i++) d += distM(coords[i], coords[i + 1])
  return d
}

/** S5.4: along-route distance from the position to coordinate index `to`; null once the position is past it. */
export function distanceTo(p: Pos, coords: [number, number][], to: number): number | null {
  const s = snap(p, coords)
  return s.seg >= to ? null : along(s, coords, to)
}

/** Index of the route segment the position is on. */
export const segmentOf = (p: Pos, coords: [number, number][]) => snap(p, coords).seg

export function progress(p: Pos, coords: [number, number][], instructions: Instruction[]): Progress | null {
  if (coords.length === 0) return null
  const s = snap(p, coords)
  const remainingM = along(s, coords, coords.length - 1)
  // the next manoeuvre is the first instruction that starts after the segment we are on
  const next = instructions.find((i) => i.interval[0] > s.seg) ?? null
  return { offM: s.offM, remainingM, next, toNextM: next ? along(s, coords, next.interval[0]) : null }
}

/** Off the route by more than 50 m, or by more than the reported accuracy if that is worse. */
export const offRoute = (offM: number, accuracyM: number | null) => offM > Math.max(50, accuracyM ?? 0)

/** i18n key for a GraphHopper sign (docs/web/api-doc.md, 11.1); unknown signs fall back to "follow the route". */
export function signKey(sign: number): string {
  const known = [-98, -8, -7, -6, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8]
  return known.includes(sign) ? `driver.sign.${sign === -98 ? 'u' : sign === -8 ? 'u' : sign}` : 'driver.sign.other'
}
