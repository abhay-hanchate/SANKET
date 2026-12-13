import { useEffect, useRef, useState } from 'react'

export type HsState = 'heads_up' | 'cannot_take' | 'hold_pending' | 'accepted' | 'declined' | 'timeout'
export const DECLINE_REASONS = ['no_bed', 'team_unavailable', 'equipment_down', 'on_diversion', 'other'] as const
export type DeclineReason = (typeof DECLINE_REASONS)[number]

export type HsStatus = {
  case_token: string
  hospital_id: string
  state: HsState | null
  deadline: string | null
  reason: DeclineReason | null
  updated_at: string | null
}
export type HoldCard = {
  case_token: string
  condition: string | null
  age_band?: string | null
  sex?: string | null
  vitals?: Record<string, number> | null
}
export type InboxItem = HsStatus & { card: HoldCard }
export type Incoming = {
  case_token: string; condition: string | null; age_band: string | null; sex: string | null
  eta: { range_min: [number, number] | null; free_flow_min: number | null; error: string | null; basis: string; position_at?: string | null; at: string } | null
  team_ready: { checklist: string[]; eta_fast_min: number; at: string } | null
  crew_update?: { condition: string; previous_condition: string | null; trend: 'better' | 'same' | 'worse'; condition_changed: boolean; at: string } | null
  dead_zone?: { name: string | null; length_m: number; expected_back_at: string | null; at: string } | null
}
export type Inbox = { hospital_id: string; requests: InboxItem[]; incoming: Incoming[]; team_ready_min: number; heartbeat_s: number; hold_timeout_s: number; decline_reasons: string[] }

export async function fetchInbox(hospitalId: string, signal?: AbortSignal): Promise<Inbox> {
  const r = await fetch(`/api/inbox/${encodeURI(hospitalId)}`, { signal })
  if (!r.ok) throw new Error(`/api/inbox: HTTP ${r.status}`)
  return (await r.json()) as Inbox
}

export async function sendHandshake(token: string, hospital_id: string, event: 'heads_up_sent' | 'hold_sent' | 'accepted' | 'declined' | 'cannot_take',
  reason?: DeclineReason): Promise<HsStatus> {
  const r = await fetch(`/api/cases/${encodeURIComponent(token)}/handshake`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ hospital_id, event, reason: reason ?? null }),
  })
  if (!r.ok) throw new Error(`handshake ${event}: HTTP ${r.status}`)
  return (await r.json()) as HsStatus
}

export type DestinationMsg = { type: 'destination'; case_token: string; from: string; to: string | null; at: string }
export type LiveMsg = (HsStatus & { type: 'handshake' }) | DestinationMsg | { type: 'eta' | 'team_ready' | 'dead_zone' | 'crew_update' | 'arrived' | 'turned_away'; case_token: string; hospital_id: string }

export const RECONNECT_MS = 3000

/** Listen on a backend WebSocket channel; reconnects after a drop. Returns whether it is connected now. */
export function useLive(path: string | null, onMessage: (m: LiveMsg) => void): boolean {
  const [live, setLive] = useState(false)
  const cb = useRef(onMessage)
  useEffect(() => { cb.current = onMessage })
  useEffect(() => {
    if (!path || typeof WebSocket === 'undefined') return
    let ws: WebSocket | null = null
    let timer: ReturnType<typeof setTimeout> | undefined
    let stopped = false
    const open = () => {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      ws = new WebSocket(`${import.meta.env.VITE_WS_ORIGIN || `${proto}://${location.host}`}${path}`)
      ws.onopen = () => setLive(true)
      ws.onmessage = (e) => { try { cb.current(JSON.parse(String(e.data))) } catch (err) { console.error(err) } }
      ws.onclose = () => { setLive(false); if (!stopped) timer = setTimeout(open, RECONNECT_MS) }
    }
    open()
    return () => { stopped = true; clearTimeout(timer); ws?.close() }
  }, [path])
  return live
}

/** Whole seconds left until an ISO deadline (never below 0), ticking every second. */
export function useSecondsLeft(deadline: string | null): number | null {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!deadline) return
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [deadline])
  if (!deadline) return null
  return Math.max(0, Math.ceil((Date.parse(deadline) - now) / 1000))
}
