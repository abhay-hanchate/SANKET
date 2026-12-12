import type { LucideIcon } from 'lucide-react'
import { Ambulance, Building2, Map, MessageSquareText, ShieldCheck, Users } from 'lucide-react'

export type ScreenKey = 'dispatcher' | 'hospital' | 'driver' | 'family' | 'trust' | 'messages'

export type ScreenRoute = {
  path: string
  /** i18n key under `screens.` */
  key: ScreenKey
  icon: LucideIcon
  /** Build section that fills this screen */
  section: string
}

export const screenRoutes: ScreenRoute[] = [
  { path: '/dispatcher', key: 'dispatcher', icon: Map, section: 'S2 / S3' },
  { path: '/hospital', key: 'hospital', icon: Building2, section: 'S4' },
  { path: '/driver', key: 'driver', icon: Ambulance, section: 'S5' },
  { path: '/family', key: 'family', icon: Users, section: 'S7' },
  { path: '/trust', key: 'trust', icon: ShieldCheck, section: 'S9' },
  { path: '/messages', key: 'messages', icon: MessageSquareText, section: 'S8' },
]
