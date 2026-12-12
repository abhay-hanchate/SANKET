import type { FeatureCollection, MultiLineString } from 'geojson'
import type { Provenance } from '@/lib/provenance'

/** Levels from backend/weather.py (BUILD_SECTIONS.md 1.2): < 25 low, >= 25 flood_risk, >= 50 severe. */
export type RainLevel = 'low' | 'flood_risk' | 'severe' | 'unknown'

export type QuotedSource = {
  role?: string
  url: string
  quote: string
  checked_on?: string
  machine_check?: string | null
}

export type FloodSpotRain = {
  spot_id: string
  name: string
  lat: number
  lon: number
  anchor: string | null
  sources: QuotedSource[]
  previous_hour_mm: number | null
  previous_hour_ending: string | null
  current_hour_mm: number | null
  current_hour_ending: string | null
  mm_per_h: number | null
  level: RainLevel
  grid_cell: { lat: number; lon: number; elevation_m: number | null } | null
}

export type RainResponse = {
  spots: FloodSpotRain[]
  thresholds_mm_per_h: { flood_risk: number; severe: number; sources: string[] }
  cache_age_s: number | null
  stale: boolean
  error: string | null
  provenance: Provenance & { notes?: string[] }
}

export type TunnelReport = {
  finding: string
  reported_on: string | null
  source_url: string
  quote: string
  checked_on: string | null
  note: string | null
}

export type TunnelProps = {
  id: string
  name?: string | null
  length_m: number | null
  n_reports: number
  osm_ways: { ref: string; url: string; name?: string | null; highway?: string }[]
  signal: { current: string; reports: TunnelReport[] }
}

export type TunnelCollection = FeatureCollection<MultiLineString, TunnelProps> & {
  provenance: { built_at: string | null; rule: string | null; inputs: Provenance[] }
}

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const r = await fetch(url, { signal })
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`)
  return (await r.json()) as T
}

export const fetchRain = (signal?: AbortSignal) => getJson<RainResponse>('/api/flood-spots/rain', signal)
export const fetchTunnels = (signal?: AbortSignal) => getJson<TunnelCollection>('/api/tunnels', signal)

/** Backend caches rain for 10 min; asking every 5 min keeps the map at most ~15 min behind Open-Meteo. */
export const RAIN_REFRESH_MS = 5 * 60 * 1000

/** Light blue = low, dark blue = flood risk (avoided in routing), darkest = severe, grey = unknown. */
export const RAIN_COLOURS: Record<RainLevel, string> = {
  low: '#8ec5ea',
  flood_risk: '#1d4ed8',
  severe: '#13203A',
  unknown: '#8a929e',
}
/** Text drawn on the dot: dark on light blue, white on the dark colours. */
export const RAIN_TEXT: Record<RainLevel, string> = { low: '#13203A', flood_risk: '#ffffff', severe: '#ffffff', unknown: '#ffffff' }

export const TUNNEL_COLOUR = '#9a3412'
