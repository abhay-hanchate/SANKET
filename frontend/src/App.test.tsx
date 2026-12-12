import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '@/App'

vi.mock('@/components/MumbaiMap', () => ({ MumbaiMap: () => <div data-testid="map" /> }))
afterEach(() => vi.unstubAllGlobals())

describe('app shell', () => {
  it('family link shows no staff screens, only data sources and language', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify({ detail: 'x' }), { status: 404 }))))
    vi.spyOn(console, 'error').mockImplementation(() => {})
    render(<MemoryRouter initialEntries={['/family/C-FAM001']}><App /></MemoryRouter>)
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Dispatcher' })).toBeNull()
    expect(screen.queryByRole('link', { name: 'Hospital' })).toBeNull()
    expect(screen.getByRole('button', { name: /Data sources/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'हिंदी' })).toBeInTheDocument()
  })

  it('staff screens keep the full menu', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    render(<MemoryRouter initialEntries={['/']}><App /></MemoryRouter>)
    expect(screen.getAllByRole('link', { name: 'Dispatcher' }).length).toBeGreaterThan(0)
  })
})
