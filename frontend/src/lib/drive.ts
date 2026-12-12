import type { RouteInfo } from '@/lib/cases'

export type Chip = 'confirmed' | 'waiting' | 'rerouting' | 'not_asked'
export type DriveView = {
  case_token: string
  condition: string | null
  destination: { id: string; name: string; lat: number; lon: number } | null
  origin?: { lat: number; lon: number; basis: 'device' | 'pickup' } | null
  route: (RouteInfo & { coordinates?: [number, number][] }) | null
  hold: { state: string | null; chip: Chip; deadline: string | null } | null
}

export async function fetchDrive(token: string, pos: { lat: number; lon: number } | null, signal?: AbortSignal): Promise<DriveView> {
  const q = pos ? `?lat=${pos.lat}&lon=${pos.lon}` : ''
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/drive${q}`, { signal })
  if (!r.ok) throw new Error(`/drive: HTTP ${r.status}`)
  return (await r.json()) as DriveView
}

/** Map source ids for the driver route line and destination dot. */
export const ROUTE_SOURCE = 'drive-route'
export const DEST_SOURCE = 'drive-dest'
