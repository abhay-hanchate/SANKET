import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const ctor = vi.fn()
const remove = vi.fn()
const addControl = vi.fn()
const on = vi.fn()
vi.mock('maplibre-gl', () => ({
  Map: vi.fn().mockImplementation(function (opts: unknown) {
    ctor(opts)
    return { addControl, on, remove, resize: vi.fn() }
  }),
  NavigationControl: vi.fn(),
  setWorkerUrl: vi.fn(),
}))
vi.mock('maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url', () => ({ default: 'worker.js' }))
vi.mock('maplibre-gl/dist/maplibre-gl.css', () => ({}))

globalThis.ResizeObserver = class {
  observe() {}
  disconnect() {}
} as unknown as typeof ResizeObserver

import { MumbaiMap } from '@/components/MumbaiMap'
import { DataSourcesButton, DataSourcesProvider } from '@/components/DataSources'
import Dispatcher from '@/screens/Dispatcher'
import { BASEMAP_STYLE, MUMBAI_VIEW } from '@/lib/basemap'
import userEvent from '@testing-library/user-event'

describe('MumbaiMap', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // the dispatcher also asks the backend for hospitals; here the backend is down
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')))
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  it('creates an OpenFreeMap map centred on Mumbai and removes it on unmount', () => {
    const { unmount } = render(<MumbaiMap />)
    expect(ctor).toHaveBeenCalledWith(expect.objectContaining({ style: BASEMAP_STYLE, bounds: MUMBAI_VIEW }))
    expect(screen.getByRole('region', { name: 'Map of Mumbai' })).toBeInTheDocument()
    unmount()
    expect(remove).toHaveBeenCalledOnce()
  })

  it('dispatcher lists the base map in the data sources panel', async () => {
    render(
      <MemoryRouter>
        <DataSourcesProvider>
          <DataSourcesButton />
          <Dispatcher />
        </DataSourcesProvider>
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { name: 'Dispatcher desk' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /data sources/i }))
    expect(await screen.findByText('OpenFreeMap (OpenMapTiles schema)')).toBeInTheDocument()
  })
})
