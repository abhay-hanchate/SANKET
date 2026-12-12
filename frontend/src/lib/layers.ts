/** Map layers the dispatcher can hide. Display only: hiding a layer never changes routing. */
export type LayerKey = 'hospitals' | 'flood' | 'tunnels'
export type LayerVisibility = Record<LayerKey, boolean>
export const ALL_LAYERS_ON: LayerVisibility = { hospitals: true, flood: true, tunnels: true }
