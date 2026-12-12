import type { LucideIcon } from 'lucide-react'
import { Ambulance, Building2, Map, MessageSquareText, ShieldCheck, Users } from 'lucide-react'

export type ScreenRoute = {
  path: string
  /** English label; moved to i18n keys in S0.3 */
  label: string
  icon: LucideIcon
  /** Build section that fills this screen */
  section: string
}

export const screenRoutes: ScreenRoute[] = [
  { path: '/dispatcher', label: 'Dispatcher', icon: Map, section: 'S2 / S3' },
  { path: '/hospital', label: 'Hospital', icon: Building2, section: 'S4' },
  { path: '/driver', label: 'Driver', icon: Ambulance, section: 'S5' },
  { path: '/family', label: 'Family', icon: Users, section: 'S7' },
  { path: '/trust', label: 'Trust', icon: ShieldCheck, section: 'S9' },
  { path: '/messages', label: 'Message log', icon: MessageSquareText, section: 'S8' },
]
