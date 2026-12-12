import type { ScreenSource } from '@/lib/provenance'

/** OpenFreeMap public instance: no key, no limits, attribution added by MapLibre (openfreemap.org/quick_start). */
export const BASEMAP_STYLE = 'https://tiles.openfreemap.org/styles/positron'

/** Opening view: Greater Mumbai, Colaba to Dahisar/Mulund ([lng, lat] corners). Fitted to every
 * screen size, so the phone and the laptop both start with the whole city in view. */
export const MUMBAI_VIEW: [[number, number], [number, number]] = [[72.79, 18.89], [72.99, 19.28]]
/** Keep panning inside the MMR box used for the OSM crop (routing/mmr.osm.pbf). */
export const MMR_BOUNDS: [[number, number], [number, number]] = [[72.6, 18.8], [73.4, 19.5]]

export const BASEMAP_SOURCES: ScreenSource[] = [
  {
    id: 'openfreemap',
    name: 'OpenFreeMap (OpenMapTiles schema)',
    kind: 'real',
    url: 'https://openfreemap.org',
    licence: 'MIT (styles); map data ODbL 1.0 (OpenStreetMap contributors)',
    usedForKey: 'dataSources.usedFor.basemap',
  },
]
