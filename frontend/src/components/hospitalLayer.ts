import type { Geometry, Point } from 'geojson'
import type { ExpressionSpecification, Map as MlMap, MapLayerMouseEvent } from 'maplibre-gl'
import { HOSPITAL_COLOURS, type HospitalCollection } from '@/lib/hospitals'
import { insertBefore, ownsTap } from '@/components/mapPriority'

export const HOSPITAL_SOURCE = 'hospitals'
export const HOSPITAL_LAYERS = { hit: 'hospitals-hit', dot: 'hospitals-dot', glyph: 'hospitals-glyph', label: 'hospitals-label' } as const

// Positron (OpenFreeMap) ships these fonts; the "H" glyph is the hospital icon inside the coloured dot.
const FONT = ['Noto Sans Bold']
const known: ExpressionSpecification = ['>', ['get', 'n_caps'], 0]

/** Adds the hospitals layer: coloured dot + "H" + name label. Returns a cleanup function. */
export function addHospitalLayer(map: MlMap, data: HospitalCollection, onSelect: (id: string) => void): () => void {
  map.addSource(HOSPITAL_SOURCE, { type: 'geojson', data })
  const before = insertBefore(map, 'hospitals-hit')
  // invisible, larger tap area (tablet-first: about 48 px across) under the visible dot
  map.addLayer({
    id: HOSPITAL_LAYERS.hit, type: 'circle', source: HOSPITAL_SOURCE,
    paint: { 'circle-radius': 22, 'circle-opacity': 0 },
  }, before)
  map.addLayer({
    id: HOSPITAL_LAYERS.dot, type: 'circle', source: HOSPITAL_SOURCE,
    paint: {
      'circle-color': ['case', known, HOSPITAL_COLOURS.known, HOSPITAL_COLOURS.unknown],
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, ['case', known, 7, 4], 14, ['case', known, 12, 9]],
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 1.5,
    },
    // known hospitals drawn on top
    layout: { 'circle-sort-key': ['get', 'n_caps'] },
  }, before)
  map.addLayer({
    id: HOSPITAL_LAYERS.glyph, type: 'symbol', source: HOSPITAL_SOURCE,
    filter: ['any', known, ['>=', ['zoom'], 13]],
    layout: { 'text-field': 'H', 'text-font': FONT, 'text-size': 11, 'text-allow-overlap': true, 'text-ignore-placement': true },
    paint: { 'text-color': '#ffffff' },
  }, before)
  map.addLayer({
    id: HOSPITAL_LAYERS.label, type: 'symbol', source: HOSPITAL_SOURCE,
    // names of confirmed hospitals from zoom 11, all names from zoom 14
    filter: ['any', ['all', known, ['>=', ['zoom'], 11]], ['>=', ['zoom'], 14]],
    layout: {
      'text-field': ['get', 'name'], 'text-font': FONT, 'text-size': 12,
      'text-offset': [0, 1.1], 'text-anchor': 'top', 'text-max-width': 10, 'symbol-sort-key': ['-', 0, ['get', 'n_caps']],
    },
    paint: { 'text-color': '#1f2937', 'text-halo-color': '#ffffff', 'text-halo-width': 1.5 },
  }, before)

  const click = (e: MapLayerMouseEvent) => {
    if (!ownsTap(map, e, 'hospitals-hit')) return
    // several tap areas can overlap: pick the hospital nearest to the tap
    const dist = (g: Geometry) => {
      const p = map.project((g as Point).coordinates as [number, number])
      return Math.hypot(p.x - e.point.x, p.y - e.point.y)
    }
    const f = [...(e.features ?? [])].sort((a, b) => dist(a.geometry) - dist(b.geometry))[0]
    const id = f?.properties?.id
    if (typeof id === 'string') onSelect(id)
  }
  const enter = () => { map.getCanvas().style.cursor = 'pointer' }
  const leave = () => { map.getCanvas().style.cursor = '' }
  map.on('click', HOSPITAL_LAYERS.hit, click)
  map.on('mouseenter', HOSPITAL_LAYERS.hit, enter)
  map.on('mouseleave', HOSPITAL_LAYERS.hit, leave)
  return () => {
    map.off('click', HOSPITAL_LAYERS.hit, click)
    map.off('mouseenter', HOSPITAL_LAYERS.hit, enter)
    map.off('mouseleave', HOSPITAL_LAYERS.hit, leave)
    if (!map.style) return // map already removed
    for (const id of Object.values(HOSPITAL_LAYERS).reverse()) if (map.getLayer(id)) map.removeLayer(id)
    if (map.getSource(HOSPITAL_SOURCE)) map.removeSource(HOSPITAL_SOURCE)
  }
}
