import type { RouteInfo, Switch } from '@/lib/cases'
import type { Instruction } from '@/lib/progress'

export type SignalReport = { finding: string; reported_on: string; source_url: string; quote?: string }
export type Tunnel = { from: number; to: number; length_m: number; time_s: number | null; source: string
  osm: { id: string; name: string | null; length_m: number | null; signal: { current: string; reports: SignalReport[] } | null } | null }
export type Chip = 'confirmed' | 'waiting' | 'rerouting' | 'not_asked'
export type DriveView = {
  case_token: string
  condition: string | null
  destination: { id: string; name: string; lat: number; lon: number } | null
  origin?: { lat: number; lon: number; basis: 'device' | 'pickup' } | null
  route: (RouteInfo & { coordinates?: [number, number][]; instructions?: Instruction[]; tunnels?: Tunnel[] }) | null
  hold: { state: string | null; chip: Chip; deadline: string | null } | null
  switch?: Switch | null
}

export async function fetchDrive(token: string, pos: { lat: number; lon: number; accuracy?: number | null } | null, signal?: AbortSignal): Promise<DriveView> {
  const q = pos ? `?lat=${pos.lat}&lon=${pos.lon}${pos.accuracy != null ? `&acc=${Math.round(pos.accuracy)}` : ''}` : ''
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/drive${q}`, { signal })
  if (!r.ok) throw new Error(`/drive: HTTP ${r.status}`)
  return (await r.json()) as DriveView
}

export async function sendDeadZone(token: string, body: { tunnel_id: string | null; name: string | null; length_m: number; entry_in_s: number | null; time_in_s: number | null }) {
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/dead-zone`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok) throw new Error(`/dead-zone: HTTP ${r.status}`)
}

/** S5.6 3-tap crew condition update. */
export type Trend = 'better' | 'same' | 'worse'
export async function sendCrewUpdate(token: string, condition: string, trend: Trend): Promise<{ at: string }> {
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/update`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ condition, trend }) })
  if (!r.ok) throw new Error(`/update: HTTP ${r.status}`)
  return (await r.json()) as { at: string }
}

/** S8.1 crew taps Arrived: the case closes as arrived and the family message is logged. */
export async function sendArrived(token: string): Promise<{ at: string }> {
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/arrived`, { method: 'POST' })
  if (!r.ok) throw new Error(`/arrived: HTTP ${r.status}`)
  return (await r.json()) as { at: string }
}

/** S9.1 refused at the door: logged for the trust score; the case re-routes to the standby at once. */
export async function sendTurnedAway(token: string): Promise<{ at: string }> {
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/turned-away`, { method: 'POST' })
  if (!r.ok) throw new Error(`/turned-away: HTTP ${r.status}`)
  return (await r.json()) as { at: string }
}

/** Map source ids for the driver route line and destination dot. */
export const ROUTE_SOURCE = 'drive-route'
export const DEST_SOURCE = 'drive-dest'
export const ME_SOURCE = 'drive-me'
