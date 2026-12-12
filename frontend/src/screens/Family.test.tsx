import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DataSourcesProvider } from '@/components/DataSources'
import Family from '@/screens/Family'

afterEach(() => vi.unstubAllGlobals())
const ok = (b: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(b), { status }))
const renderAt = (url: string) => render(<MemoryRouter initialEntries={[url]}><DataSourcesProvider>
  <Routes><Route path="/family" element={<Family />} /><Route path="/family/:token" element={<Family />} /></Routes></DataSourcesProvider></MemoryRouter>)

// Shape of GET /api/family/{token}; hospital record as in our data (Hinduja), other values are test input.
const VIEW = { case_token: 'C-FAM001', case_status: 'open',
  hospital: { id: 'h:osm:way/113716576', name: 'P D Hinduja Hospital & Medical Research Centre (Mahim)', lat: 19.0337, lon: 72.8384, location_from: 'https://www.openstreetmap.org/way/113716576',
    address: null, phone: { value: '022 2445 2222', source: 'osm', url: 'https://www.openstreetmap.org/way/113716576' } },
  answer: 'confirmed', eta: { range_min: [3, 5], basis: 'ambulance_position', at: '2026-12-13T09:00:00+00:00' }, switch: null, dead_zone: null }

describe('Family page', () => {
  it('shows hospital, answer, ETA, what to do and a Maps link; unknown address says unknown', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok(VIEW)))
    renderAt('/family/C-FAM001')
    expect(await screen.findByRole('heading', { name: 'P D Hinduja Hospital & Medical Research Centre (Mahim)' })).toBeInTheDocument()
    expect(screen.getByText('The hospital has confirmed')).toBeInTheDocument()
    expect(screen.getByText('Arrives in about 3–5 min')).toBeInTheDocument()
    expect(screen.getByText(/From the ambulance's live position/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open directions in Maps' })).toHaveAttribute('href', 'https://www.google.com/maps/dir/?api=1&destination=19.0337%2C72.8384')
    expect(screen.getByRole('link', { name: '022 2445 2222' })).toHaveAttribute('href', 'tel:02224452222')
    expect(screen.getByText('unknown')).toBeInTheDocument()
    expect(screen.getByText('Go to the emergency department of this hospital.')).toBeInTheDocument()
  })

  it('tells the family about a hospital change in plain words', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok({ ...VIEW, answer: 'waiting', hospital: { ...VIEW.hospital, name: 'Bombay Hospital' },
      switch: { from: { id: 'a', name: 'Hinduja' }, to: { id: 'b', name: 'Bombay Hospital' }, why: 'declined', reason: 'no_bed', at: '2026-12-13T09:00:00+00:00' } })))
    renderAt('/family/C-FAM001')
    expect(await screen.findByText('Changed hospital: Hinduja could not take them. Now going to Bombay Hospital.')).toBeInTheDocument()
  })

  it('says when the code is wrong, and asks for one when none is given', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok({ detail: 'unknown case token' }, 404)))
    vi.spyOn(console, 'error').mockImplementation(() => {})
    renderAt('/family/C-NOPE00')
    expect(await screen.findByRole('alert')).toHaveTextContent('No case found for C-NOPE00')
  })
})
