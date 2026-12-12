import { NavLink, Outlet } from 'react-router'
import { screenRoutes } from '@/routes'
import { cn } from '@/lib/utils'

/** Top bar with one link per screen. Links are >=48px tall touch targets with icon + word. */
export function AppShell() {
  return (
    <div className="flex min-h-svh flex-col bg-background text-foreground">
      <header className="border-b">
        <nav aria-label="Screens" className="flex flex-wrap items-center gap-1 px-3 py-2">
          <NavLink to="/" className="mr-3 flex min-h-12 items-center px-2 text-xl font-bold">
            SANKET
          </NavLink>
          {screenRoutes.map(({ path, label, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              className={({ isActive }) =>
                cn(
                  'flex min-h-12 items-center gap-2 rounded-md px-3 text-base font-medium hover:bg-muted',
                  isActive && 'bg-primary text-primary-foreground hover:bg-primary',
                )
              }
            >
              <Icon aria-hidden className="size-5" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="flex flex-1 flex-col">
        <Outlet />
      </main>
    </div>
  )
}
