import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DataSourcesProvider } from '@/components/DataSources'
import NewCase from '@/screens/NewCase'

afterEach(() => vi.unstubAllGlobals())

const renderForm = () => render(<MemoryRouter><DataSourcesProvider><NewCase /></DataSourcesProvider></MemoryRouter>)

describe('NewCase form', () => {
  it('needs a condition, sends only what was entered, and shows the token', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(new Response(JSON.stringify({ case_token: 'C-7F3K2Q', created_at: '2026-12-12T14:40:00+00:00' }), { status: 201 })))
    vi.stubGlobal('fetch', fetchMock)
    renderForm()
    const create = screen.getByRole('button', { name: /Create case/ })
    expect(create).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Stroke' }))
    await userEvent.click(screen.getByRole('button', { name: '60+' }))
    await userEvent.type(screen.getByLabelText(/Heart rate/), '96')
    expect(screen.getByText(/Unknown: location not shared yet/)).toBeInTheDocument()
    await userEvent.click(create)
    expect(await screen.findByText('C-7F3K2Q')).toBeInTheDocument()
    const body = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string)
    expect(body).toEqual({ condition: 'stroke', age_band: '60_plus', sex: null, vitals: { heart_rate: 96 }, pickup_lat: null, pickup_lon: null, family_language: 'en' })
    expect(Object.keys(body)).not.toContain('name')
  })

  it('blocks impossible vitals and shows the stabilise-first note', async () => {
    vi.stubGlobal('fetch', vi.fn())
    renderForm()
    await userEvent.click(screen.getByRole('button', { name: 'Cardiac arrest' }))
    expect(screen.getByText(/Stabilise first/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(/SpO₂/), '190')
    expect(screen.getByText(/between 50 and 100/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Create case/ })).toBeDisabled()
  })
})
