import type { FeatureCollection, Point } from 'geojson'
import type { Provenance } from '@/lib/provenance'

export type HospitalProps = { id: string; name: string; n_caps: number; capabilities: string }
export type HospitalCollection = FeatureCollection<Point, HospitalProps> & {
  provenance: { built_at: string | null; loaded_at: string | null; sources: string[]; inputs: Provenance[] }
}

export type CapabilityRecord = {
  capability: string
  source_url: string
  evidence_quote: string
  checked_on: string
  note: string | null
  machine_check: 'verified' | 'not_reachable' | null
  machine_checked_at: string | null
}

export type HospitalSourceRecord = {
  source: string
  url: string | null
  name: string | null
  address: string | null
  facility_type: string | null
  phone: string | null
  website: string | null
}

export type HospitalDetail = {
  id: string
  name: string
  lat: number
  lon: number
  location_from: string
  names_seen: string[]
  sources: HospitalSourceRecord[]
  capabilities: CapabilityRecord[]
}

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const r = await fetch(url, { signal })
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`)
  return (await r.json()) as T
}

export const fetchHospitals = (signal?: AbortSignal) => getJson<HospitalCollection>('/api/hospitals', signal)
export const fetchHospital = (id: string, signal?: AbortSignal) =>
  getJson<HospitalDetail>(`/api/hospitals/${encodeURI(id)}`, signal)

/** Map colours. Known = at least one capability confirmed by a quoted source; unknown = none confirmed yet. */
export const HOSPITAL_COLOURS = { known: '#1D3FAF', unknown: '#5b6472' } as const
