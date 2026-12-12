import type { Provenance } from '@/lib/provenance'

/** One open case from GET /api/cases/active. A token, never a patient name; null = unknown. */
export type ActiveCase = {
  case_token: string
  created_at: string
  updated_at: string | null
  status: 'open'
  condition: string | null
  age_band: string | null
  sex: string | null
  destination_hospital_id: string | null
  destination_name: string | null
  standby_hospital_id: string | null
  standby_name: string | null
  switch?: Switch | null
}
/** S6.1 latest automatic switch: who said no and the new destination (null = no standby). */
export type Switch = { from: { id: string; name: string | null }; to: { id: string; name: string | null } | null
  why: 'declined' | 'timeout' | 'cannot_take' | string | null; reason: string | null; at: string }

export type ActiveCases = { cases: ActiveCase[]; provenance: Provenance }

export async function fetchActiveCases(signal?: AbortSignal): Promise<ActiveCases> {
  const r = await fetch('/api/cases/active', { signal })
  if (!r.ok) throw new Error(`/api/cases/active: HTTP ${r.status}`)
  return (await r.json()) as ActiveCases
}

/** Cases change while a dispatcher watches: ask every 15 s (no push channel yet). */
export const CASES_REFRESH_MS = 15_000

/** Mirrors backend/cases.py. The first three use the stabilise-first rule (BUILD_SECTIONS.md 1.1). */
export const CONDITIONS = ['cardiac_arrest', 'airway', 'imminent_delivery', 'stemi', 'stroke', 'major_trauma', 'obstetric', 'burns', 'other'] as const
export const STABILISE_FIRST: readonly string[] = ['cardiac_arrest', 'airway', 'imminent_delivery']
export const AGE_BANDS = ['under_1', '1_12', '13_17', '18_39', '40_59', '60_plus'] as const
export const SEXES = ['female', 'male', 'other'] as const

/** Bounds only catch typing mistakes (backend rejects the same); they are not clinical cut-offs. */
export const VITALS = [
  { key: 'heart_rate', min: 20, max: 250 },
  { key: 'systolic_bp', min: 40, max: 300 },
  { key: 'diastolic_bp', min: 20, max: 200 },
  { key: 'spo2', min: 50, max: 100 },
  { key: 'resp_rate', min: 4, max: 60 },
  { key: 'gcs', min: 3, max: 15 },
] as const
export type VitalKey = (typeof VITALS)[number]['key']

export type NewCaseInput = {
  condition: (typeof CONDITIONS)[number]
  age_band: (typeof AGE_BANDS)[number] | null
  sex: (typeof SEXES)[number] | null
  vitals: Partial<Record<VitalKey, number>>
  pickup_lat: number | null
  pickup_lon: number | null
  family_language?: 'en' | 'hi' | 'mr' | null
}

export async function createCase(input: NewCaseInput): Promise<{ case_token: string; created_at: string }> {
  const r = await fetch('/api/cases', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) })
  if (!r.ok) throw new Error(`/api/cases: HTTP ${r.status}`)
  return (await r.json()) as { case_token: string; created_at: string }
}

export type RouteInfo = {
  free_flow_min: number | null
  range_min: [number, number] | null
  distance_km?: number
  samples_used?: number
  road_closure_reported?: boolean
  traffic_errors?: string[]
  flood_avoided?: string[]
  flood_not_avoided?: string[]
  error: string | null
}

export type RoutedCandidate = {
  hospital_id: string
  name: string
  gate: 'confirmed' | 'unconfirmed'
  required: string[]
  confirmed: string[]
  missing: string[]
  straight_line_m: number
  within_limit: boolean | null
  route: RouteInfo
  tier?: 1 | 2 | 3
  rank?: number
  reason?: { tier: number; stabilise_first: boolean; confirmed: string[]; missing: string[]; range_min: [number, number] | null; fastest_in_tier: boolean; flood_avoided: string[] }
}

export type Bypass = {
  recommended_id: string; nearest_id: string; nearest_name: string; nearest_gate: string; extra_min: number
  threshold: { minutes: number; source: string; url: string; note: string } | null; within_threshold: boolean | null
}

export type CaseRoutes = {
  case_token: string
  condition: string
  error?: 'pickup_unknown'
  stabilise_first?: boolean
  required?: string[]
  requirement_note?: string | null
  confirmed?: RoutedCandidate[]
  unconfirmed?: RoutedCandidate[]
  over_limit?: RoutedCandidate[]
  time_limit_min?: number
  ranked?: RoutedCandidate[]
  top?: RoutedCandidate[]
  bypass?: Bypass | null
  flood?: { active: { spot_id: string; name: string; mm_per_h: number | null }[]; block_radius_m: number; threshold_mm_per_h: number; rain_error: string | null }
}

export async function fetchCaseRoutes(token: string, signal?: AbortSignal): Promise<CaseRoutes> {
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/routes`, { signal })
  if (!r.ok) throw new Error(`/api/cases/${token}/routes: HTTP ${r.status}`)
  return (await r.json()) as CaseRoutes
}

export type Chosen = { case_token: string; destination_hospital_id: string; standby_hospital_id?: string | null; override: boolean; chosen_at: string }

export async function chooseDestination(token: string, hospital_id: string, recommended_id: string | null, standby_id: string | null = null): Promise<Chosen> {
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/destination`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ hospital_id, recommended_id, standby_id }),
  })
  if (!r.ok) throw new Error(`/api/cases/${token}/destination: HTTP ${r.status}`)
  return (await r.json()) as Chosen
}
