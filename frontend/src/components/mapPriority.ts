import type { Map as MlMap, MapLayerMouseEvent } from 'maplibre-gl'

/**
 * Tap areas of different layers overlap. Each layer has its own click handler, so a tap is handled
 * only by the highest-priority layer under the finger: flood spot, then hospital, then tunnel.
 */
export const TAP_PRIORITY = ['flood-hit', 'hospitals-hit', 'tunnels-hit'] as const

export function ownsTap(map: MlMap, e: MapLayerMouseEvent, layer: (typeof TAP_PRIORITY)[number]): boolean {
  for (const l of TAP_PRIORITY) {
    if (l === layer) return true
    if (map.getLayer(l) && map.queryRenderedFeatures(e.point, { layers: [l] }).length > 0) return false
  }
  return true
}

/** Layer id to insert a new layer under, so the draw order follows TAP_PRIORITY whatever loads first. */
export function insertBefore(map: MlMap, layer: (typeof TAP_PRIORITY)[number]): string | undefined {
  const higher = TAP_PRIORITY.slice(0, TAP_PRIORITY.indexOf(layer))
  // the lowest of the higher-priority layers already on the map
  for (const l of [...higher].reverse()) if (map.getLayer(l)) return l
  return undefined
}
