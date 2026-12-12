import type { Feature, FeatureCollection, Point } from 'geojson'
import type { ExpressionSpecification, Map as MlMap, MapLayerMouseEvent } from 'maplibre-gl'
import { RAIN_COLOURS, RAIN_TEXT, TUNNEL_COLOUR, type FloodSpotRain, type RainLevel, type TunnelCollection } from '@/lib/hazards'
import { insertBefore, ownsTap, type TAP_PRIORITY } from '@/components/mapPriority'

const FONT = ['Noto Sans Bold']

const byLevel = (table: Record<RainLevel, string>): ExpressionSpecification =>
  ['match', ['get', 'level'], 'low', table.low, 'flood_risk', table.flood_risk, 'severe', table.severe, table.unknown]

function bindClick(map: MlMap, layer: (typeof TAP_PRIORITY)[number], onSelect: (id: string) => void) {
  const click = (e: MapLayerMouseEvent) => {
    if (!ownsTap(map, e, layer)) return
    const id = e.features?.[0]?.properties?.id
    if (typeof id === 'string') onSelect(id)
  }
  const enter = () => { map.getCanvas().style.cursor = 'pointer' }
  const leave = () => { map.getCanvas().style.cursor = '' }
  map.on('click', layer, click)
  map.on('mouseenter', layer, enter)
  map.on('mouseleave', layer, leave)
  return () => {
    map.off('click', layer, click)
    map.off('mouseenter', layer, enter)
    map.off('mouseleave', layer, leave)
  }
}

function removeAll(map: MlMap, layers: string[], source: string) {
  if (!map.style) return // map already removed
  for (const id of [...layers].reverse()) if (map.getLayer(id)) map.removeLayer(id)
  if (map.getSource(source)) map.removeSource(source)
}

export const TUNNEL_SOURCE = 'tunnels'
export const TUNNEL_LAYERS = { hit: 'tunnels-hit', casing: 'tunnels-casing', line: 'tunnels-line', label: 'tunnels-label' } as const

/** Tunnels: thick dashed brown line (colour + dash pattern), named bores labelled. */
export function addTunnelLayer(map: MlMap, data: TunnelCollection, onSelect: (id: string) => void): () => void {
  map.addSource(TUNNEL_SOURCE, { type: 'geojson', data })
  const before = insertBefore(map, 'tunnels-hit')
  map.addLayer({ id: TUNNEL_LAYERS.hit, type: 'line', source: TUNNEL_SOURCE, paint: { 'line-width': 24, 'line-opacity': 0 } }, before)
  map.addLayer({ id: TUNNEL_LAYERS.casing, type: 'line', source: TUNNEL_SOURCE,
    layout: { 'line-cap': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': 7 } }, before)
  map.addLayer({ id: TUNNEL_LAYERS.line, type: 'line', source: TUNNEL_SOURCE,
    paint: { 'line-color': TUNNEL_COLOUR, 'line-width': 4, 'line-dasharray': [1.5, 1] } }, before)
  map.addLayer({ id: TUNNEL_LAYERS.label, type: 'symbol', source: TUNNEL_SOURCE,
    filter: ['all', ['has', 'name'], ['>=', ['zoom'], 12]],
    layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 12 },
    paint: { 'text-color': TUNNEL_COLOUR, 'text-halo-color': '#ffffff', 'text-halo-width': 2 } }, before)
  const off = bindClick(map, TUNNEL_LAYERS.hit, onSelect)
  return () => { off(); removeAll(map, Object.values(TUNNEL_LAYERS), TUNNEL_SOURCE) }
}

export const FLOOD_SOURCE = 'flood-spots'
export const FLOOD_LAYERS = { hit: 'flood-hit', dot: 'flood-dot', glyph: 'flood-glyph', label: 'flood-label' } as const

type FloodProps = { id: string; name: string; level: RainLevel; label: string }

/**
 * Flood spots, always shown (CLAUDE.md): dot coloured by live rain level with a "≈" water mark,
 * and a label "name / 12.3 mm/h · Flood risk" (or "unknown"). `labelFor` supplies translated text.
 */
export function addFloodLayer(map: MlMap, spots: FloodSpotRain[], labelFor: (s: FloodSpotRain) => string,
  onSelect: (id: string) => void): () => void {
  const data: FeatureCollection<Point, FloodProps> = {
    type: 'FeatureCollection',
    features: spots.map((s): Feature<Point, FloodProps> => ({
      type: 'Feature', id: s.spot_id,
      geometry: { type: 'Point', coordinates: [s.lon, s.lat] },
      properties: { id: s.spot_id, name: s.name, level: s.level, label: labelFor(s) },
    })),
  }
  map.addSource(FLOOD_SOURCE, { type: 'geojson', data })
  // flood spots go on top of everything: there are only 10 and they matter for routing
  const before = insertBefore(map, 'flood-hit')
  map.addLayer({ id: FLOOD_LAYERS.hit, type: 'circle', source: FLOOD_SOURCE, paint: { 'circle-radius': 24, 'circle-opacity': 0 } }, before)
  map.addLayer({ id: FLOOD_LAYERS.dot, type: 'circle', source: FLOOD_SOURCE,
    paint: { 'circle-color': byLevel(RAIN_COLOURS), 'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 10, 14, 15],
      'circle-stroke-color': '#13203A', 'circle-stroke-width': 2 } }, before)
  map.addLayer({ id: FLOOD_LAYERS.glyph, type: 'symbol', source: FLOOD_SOURCE,
    layout: { 'text-field': '≈', 'text-font': FONT, 'text-size': 16, 'text-allow-overlap': true, 'text-ignore-placement': true },
    paint: { 'text-color': byLevel(RAIN_TEXT) } }, before)
  map.addLayer({ id: FLOOD_LAYERS.label, type: 'symbol', source: FLOOD_SOURCE,
    layout: { 'text-field': ['get', 'label'], 'text-font': FONT, 'text-size': 12, 'text-offset': [0, 1.4],
      'text-anchor': 'top', 'text-max-width': 12, 'text-optional': true },
    paint: { 'text-color': '#13203A', 'text-halo-color': '#ffffff', 'text-halo-width': 2 } }, before)
  const off = bindClick(map, FLOOD_LAYERS.hit, onSelect)
  return () => { off(); removeAll(map, Object.values(FLOOD_LAYERS), FLOOD_SOURCE) }
}
