import { useEffect, useState } from 'react'

/** S5.2 live device position. 'denied' and 'unsupported' mean the position is unknown; it is never guessed. */
export type GeoStatus = 'waiting' | 'live' | 'denied' | 'unavailable' | 'unsupported'
export type Fix = { lat: number; lon: number; accuracy: number | null; at: number }

export function useGeolocation(enabled: boolean): { status: GeoStatus; fix: Fix | null } {
  const supported = typeof navigator !== 'undefined' && !!navigator.geolocation
  const [state, setState] = useState<{ status: GeoStatus; fix: Fix | null }>({ status: supported ? 'waiting' : 'unsupported', fix: null })
  useEffect(() => {
    if (!enabled || !supported) return
    const geo = navigator.geolocation
    const id = geo.watchPosition(
      (p) => setState({ status: 'live', fix: { lat: p.coords.latitude, lon: p.coords.longitude, accuracy: Number.isFinite(p.coords.accuracy) ? p.coords.accuracy : null, at: p.timestamp } }),
      // PERMISSION_DENIED drops the last fix: an old position must not look live
      (e) => setState((s) => e.code === e.PERMISSION_DENIED ? { status: 'denied', fix: null } : { status: s.fix ? s.status : 'unavailable', fix: s.fix }),
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 20000 },
    )
    return () => geo.clearWatch(id)
  }, [enabled, supported])
  return state
}
