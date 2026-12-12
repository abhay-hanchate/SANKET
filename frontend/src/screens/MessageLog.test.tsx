import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DataSourcesProvider } from '@/components/DataSources'
import MessageLog from '@/screens/MessageLog'

afterEach(() => vi.unstubAllGlobals())
// Rows as written by S8.1 (sms_log) for a live test case on 2026-12-13.
const ROWS = [
  { id: 2, case_token: 'C-BR4N3Q', recipient_role: 'family', phone_masked: 'XXXXXXXXXX', demo_recipient: true, language: 'en', channel: 'sms', trigger: 'arrived', created_at: '2026-12-12T21:03:46+00:00', status: 'logged',
    text: 'Goldline: The ambulance has reached Bombay Hospital & Medical Research Centre. Please go to the emergency department. http://localhost:5173/family/C-BR4N3Q' },
  { id: 1, case_token: 'C-BR4N3Q', recipient_role: 'family', phone_masked: 'XXXXXXXXXX', demo_recipient: true, language: 'hi', channel: 'sms', trigger: 'destination_set', created_at: '2026-12-12T21:03:45+00:00', status: 'logged',
    text: 'Goldline: एम्बुलेंस आपके परिजन को P D Hinduja Hospital & Medical Research Centre (Mahim) ले जा रही है। लाइव जानकारी: http://localhost:5173/family/C-BR4N3Q' },
]
const renderLog = () => render(<MemoryRouter initialEntries={['/messages']}><DataSourcesProvider><Routes>
  <Route path="/messages" element={<MessageLog />} /><Route path="/family/:token" element={<p>family page</p>} /></Routes></DataSourcesProvider></MemoryRouter>)

describe('Message log', () => {
  it('lists every message, labels the demo recipient, previews in a bubble and opens the family link', async () => {
    const f = vi.fn(() => Promise.resolve(new Response(JSON.stringify({ messages: ROWS }), { status: 200 })))
    vi.stubGlobal('fetch', f)
    renderLog()
    expect(await screen.findByRole('list', { name: '2 messages' })).toBeInTheDocument()
    expect(screen.getAllByText(/XXXXXXXXXX — demo: no number collected · logged, not sent/)).toHaveLength(2)
    expect(screen.getByRole('complementary', { name: 'Phone preview' })).toHaveTextContent('The ambulance has reached Bombay Hospital')
    await userEvent.click(screen.getByRole('button', { name: /Destination set/ }))
    expect(screen.getByRole('complementary', { name: 'Phone preview' })).toHaveTextContent('एम्बुलेंस आपके परिजन को')
    await userEvent.click(screen.getByRole('link', { name: 'http://localhost:5173/family/C-BR4N3Q' }))
    expect(await screen.findByText('family page')).toBeInTheDocument()
  })

  it('sends the filters to the API', async () => {
    const f = vi.fn(() => Promise.resolve(new Response(JSON.stringify({ messages: [] }), { status: 200 })))
    vi.stubGlobal('fetch', f)
    renderLog()
    await userEvent.click(await screen.findByRole('button', { name: 'Family' }))
    await userEvent.click(screen.getByRole('button', { name: 'मराठी' }))
    await userEvent.type(screen.getByLabelText('Case code'), 'c-br4n3q')
    await waitFor(() => expect(f).toHaveBeenLastCalledWith('/api/messages?case=C-BR4N3Q&role=family&language=mr'))
    expect(screen.getByText(/No messages yet/)).toBeInTheDocument()
  })
})
