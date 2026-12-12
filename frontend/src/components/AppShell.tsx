import { NavLink, Outlet } from 'react-router'
import { useTranslation } from 'react-i18next'
import { LanguageToggle } from '@/components/LanguageToggle'
import { DataSourcesButton, DataSourcesProvider } from '@/components/DataSources'
import { screenRoutes } from '@/routes'
import { cn } from '@/lib/utils'

/** Top bar with one link per screen. Links are >=48px tall touch targets with icon + word.
 * `minimal` (family page, S7.2): no staff screen links, only the name, data sources and language. */
export function AppShell({ minimal = false }: { minimal?: boolean }) {
  const { t } = useTranslation()
  return (
    <DataSourcesProvider>
      <div className="flex min-h-svh flex-col bg-background text-foreground">
        <header className="border-b">
          <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
            <nav aria-label={t('nav.label')} className="flex flex-wrap items-center gap-1">
              {minimal ? <span className="mr-3 flex min-h-12 items-center px-2 text-xl font-bold">{t('app.name')}</span> : (
              <NavLink to="/" className="mr-3 flex min-h-12 items-center px-2 text-xl font-bold">
                {t('app.name')}
              </NavLink>)}
              {!minimal && screenRoutes.map(({ path, key, icon: Icon }) => (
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
                  <span>{t(`screens.${key}`)}</span>
                </NavLink>
              ))}
            </nav>
            <div className="flex flex-wrap items-center gap-2">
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
