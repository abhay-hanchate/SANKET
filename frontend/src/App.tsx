import { Navigate, Route, Routes } from 'react-router'
import { AppShell } from '@/components/AppShell'
import Home from '@/screens/Home'
import Dispatcher from '@/screens/Dispatcher'
import NewCase from '@/screens/NewCase'
import Hospital from '@/screens/Hospital'
import Driver from '@/screens/Driver'
import Family from '@/screens/Family'
import Trust from '@/screens/Trust'
import MessageLog from '@/screens/MessageLog'

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Home />} />
        <Route path="dispatcher" element={<Dispatcher />} />
        <Route path="dispatcher/new" element={<NewCase />} />
        <Route path="hospital" element={<Hospital />} />
        <Route path="driver" element={<Driver />} />
        <Route path="trust" element={<Trust />} />
        <Route path="messages" element={<MessageLog />} />
        {/* a mistyped address lands on home, not on a blank page */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
      {/* Family link from the logged SMS (S7): the family sees no staff screens */}
      <Route element={<AppShell minimal />}>
        <Route path="family" element={<Family />} />
        <Route path="family/:token" element={<Family />} />
      </Route>
    </Routes>
  )
}
