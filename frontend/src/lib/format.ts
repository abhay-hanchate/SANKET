import { useTranslation } from 'react-i18next'
import { LOCALE_TAG, type Language } from '@/i18n'

/** Formats an ISO time in the current language, or "unknown". */
export function useTime() {
  const { t, i18n } = useTranslation()
  const locale = LOCALE_TAG[(i18n.resolvedLanguage ?? 'en') as Language]
  return (iso?: string | null) => {
    if (!iso) return t('dataSources.unknown')
    const d = new Date(iso)
    return Number.isNaN(d.getTime()) ? t('dataSources.unknown') : new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(d)
  }
}

export function useMm() {
  const { t } = useTranslation()
  return (mm: number | null | undefined) => (mm == null ? t('dataSources.unknown') : t('flood.mmPerH', { mm: mm.toFixed(1) }))
}
