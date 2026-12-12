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
}

export type ActiveCases = { cases: ActiveCase[]; provenance: Provenance }

export async function fetchActiveCases(signal?: AbortSignal): Promise<ActiveCases> {
  const r = await fetch('/api/cases/active', { signal })
  if (!r.ok) throw new Error(`/api/cases/active: HTTP ${r.status}`)
  return (await r.json()) as ActiveCases
}

/** Cases change while a dispatcher watches: ask every 15 s (no push channel yet). */
export const CASES_REFRESH_MS = 15_000
