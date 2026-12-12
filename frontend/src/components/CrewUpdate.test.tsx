import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CrewUpdate } from '@/components/CrewUpdate'

afterEach(() => vi.unstubAllGlobals())

describe('3-tap condition update', () => {
  it('sends condition + trend in 3 taps with the current condition pre-selected', async () => {
    const f = vi.fn(() => Promise.resolve(new Response(JSON.stringify({ at: '2026-12-13T09:00:00+00:00' }), { status: 200 })))
    vi.stubGlobal('fetch', f)
    render(<CrewUpdate token="C-GVX5EW" current="stroke" />)
    await userEvent.click(screen.getByRole('button', { name: 'Update condition' }))
    expect(screen.getByRole('button', { name: 'Stroke' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: '3. Send to hospital' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Worse' }))
    await userEvent.click(screen.getByRole('button', { name: '3. Send to hospital' }))
    expect(await screen.findByText(/Sent to the hospital at/)).toBeInTheDocument()
    expect(f).toHaveBeenCalledWith('/api/cases/C-GVX5EW/update', expect.objectContaining({ body: JSON.stringify({ condition: 'stroke', trend: 'worse' }) }))
  })

  it('Arrived records the arrival once and says the family was told', async () => {
    const f = vi.fn(() => Promise.resolve(new Response(JSON.stringify({ at: '2026-12-13T09:30:00+00:00' }), { status: 200 })))
    vi.stubGlobal('fetch', f)
    render(<CrewUpdate token="C-GVX5EW" current="stroke" />)
    await userEvent.click(screen.getByRole('button', { name: 'Arrived' }))
    expect(await screen.findByText(/Arrival recorded at .* The family has been told\./)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Arrived' })).toBeDisabled()
    expect(f).toHaveBeenCalledWith('/api/cases/C-GVX5EW/arrived', { method: 'POST' })
  })

  it('Turned away needs a confirming tap, then reports the re-route', async () => {
    const f = vi.fn(() => Promise.resolve(new Response(JSON.stringify({ at: '2026-12-13T09:40:00+00:00' }), { status: 200 })))
    vi.stubGlobal('fetch', f)
    render(<CrewUpdate token="C-GVX5EW" current="stroke" />)
    await userEvent.click(screen.getByRole('button', { name: 'Turned away at the door' }))
    expect(f).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Yes, we were turned away' }))
    expect(await screen.findByText('Recorded. Re-routing to the backup hospital.')).toBeInTheDocument()
    expect(f).toHaveBeenCalledWith('/api/cases/C-GVX5EW/turned-away', { method: 'POST' })
  })

  it('says when the update was not sent', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))))
    vi.spyOn(console, 'error').mockImplementation(() => {})
    render(<CrewUpdate token="C-GVX5EW" current={null} />)
    await userEvent.click(screen.getByRole('button', { name: 'Update condition' }))
    await userEvent.click(screen.getByRole('button', { name: 'Heart attack (STEMI)' }))
    await userEvent.click(screen.getByRole('button', { name: 'Same' }))
    await userEvent.click(screen.getByRole('button', { name: '3. Send to hospital' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Not sent (no connection). Try again.')
  })
})
