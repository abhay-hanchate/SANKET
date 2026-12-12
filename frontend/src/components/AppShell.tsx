import { NavLink, Outlet } from 'react-router'
import { useTranslation } from 'react-i18next'
import { Activity } from 'lucide-react'
import { LanguageToggle } from '@/components/LanguageToggle'
import { DataSourcesButton, DataSourcesProvider } from '@/components/DataSources'
import { screenRoutes } from '@/routes'
import { cn } from '@/lib/utils'

function Brand() {
  const { t } = useTranslation()
  return (
    <span className="flex items-center gap-2">
      <span aria-hidden className="grid size-9 place-items-center rounded-md bg-gold text-ink"><Activity className="size-5" strokeWidth={2.75} /></span>
      <span className="text-2xl font-bold tracking-wide [font-stretch:80%] max-[430px]:sr-only">{t('app.name')}</span>
    </span>
  )
}

/** Navy top bar with one link per screen (>=48 px, icon + word). The active screen gets a golden marker.
 * `minimal` (family page, S7.2): no staff screen links, only the name, data sources and language. */
export function AppShell({ minimal = false }: { minimal?: boolean }) {
  const { t } = useTranslation()
  return (
    <DataSourcesProvider>
      <div className="flex min-h-svh flex-col bg-background text-foreground">
        <header className="bg-ink text-white">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-0 px-3 py-1.5">
            {minimal ? <span className="flex min-h-12 items-center px-1"><Brand /></span> : (
              <NavLink to="/" aria-label={t('app.name')} className="flex min-h-12 items-center rounded-md px-1"><Brand /></NavLink>)}
            {!minimal && (
              <nav aria-label={t('nav.label')}
                className="order-last -mx-3 flex w-[calc(100%+1.5rem)] flex-nowrap items-center gap-1 overflow-x-auto px-3 pb-1 [scrollbar-width:none] xl:order-none xl:mx-0 xl:w-auto xl:flex-wrap xl:overflow-visible xl:px-0 xl:pb-0">
                {screenRoutes.map(({ path, key, icon: Icon }) => (
                  <NavLink key={path} to={path}
                    className={({ isActive }) => cn(
                      'relative flex min-h-12 shrink-0 items-center gap-2 rounded-md px-3 text-base font-medium text-white/80 hover:bg-white/10 hover:text-white',
                      isActive && 'bg-white/10 text-white after:absolute after:inset-x-3 after:bottom-0.5 after:h-1 after:rounded-full after:bg-gold',
                    )}>
                    <Icon aria-hidden className="size-5" />
                    <span>{t(`screens.${key}`)}</span>
                  </NavLink>
                ))}
              </nav>
            )}
            <div className="ms-auto flex items-center gap-1.5 sm:gap-2">
              <DataSourcesButton />
              <LanguageToggle />
            </div>
          </div>
        </header>
        <main className="flex flex-1 flex-col">
          <Outlet />
        </main>
      </div>
    </DataSourcesProvider>
  )
}
