import { useTranslation } from 'react-i18next'
import { MumbaiMap } from '@/components/MumbaiMap'
import { BASEMAP_SOURCES } from '@/lib/basemap'
import { useScreenSources } from '@/lib/data-sources-context'

/** Dispatcher / Coordination Desk (plan.md screen 1). S2.1: base map of Mumbai. */
export default function Dispatcher() {
  const { t } = useTranslation()
  useScreenSources(BASEMAP_SOURCES)
  return (
    <section className="flex flex-1 flex-col">
      <h1 className="px-3 py-2 text-2xl font-semibold">{t('dispatcher.title')}</h1>
      <div className="relative min-h-[60svh] flex-1">
        {/* wrapper: maplibre-gl.css sets the map container to position:relative */}
        <div className="absolute inset-0">
          <MumbaiMap className="h-full w-full" />
        </div>
      </div>
    </section>
  )
}
