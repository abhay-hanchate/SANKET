import { useTranslation } from 'react-i18next'
import { screenRoutes, type ScreenKey } from '@/routes'

/** Empty-screen shell used until the screen's build section fills it. Shows no data. */
export function ScreenPlaceholder({ screen }: { screen: ScreenKey }) {
  const { t } = useTranslation()
  const section = screenRoutes.find((r) => r.key === screen)?.section ?? ''
  return (
    <section className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
      <h1 className="text-3xl font-semibold">{t(`screens.${screen}`)}</h1>
      <p className="text-lg text-muted-foreground">{t('placeholder.builtIn', { section })}</p>
    </section>
  )
}
