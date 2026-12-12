import i18n from 'i18next'
import LanguageDetector from 'i18next-browser-languagedetector'
import { initReactI18next } from 'react-i18next'
import en from './en.json'
import hi from './hi.json'
import mr from './mr.json'

export const SUPPORTED_LANGUAGES = ['en', 'hi', 'mr'] as const
export type Language = (typeof SUPPORTED_LANGUAGES)[number]

/** BCP-47 tags for India-specific formatting and speech (en-IN, hi-IN, mr-IN). */
export const LOCALE_TAG: Record<Language, string> = { en: 'en-IN', hi: 'hi-IN', mr: 'mr-IN' }

// Translations are bundled (not fetched) so screens work offline (driver PWA, S5.5).
i18n
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources: { en: { translation: en }, hi: { translation: hi }, mr: { translation: mr } },
    supportedLngs: SUPPORTED_LANGUAGES,
    nonExplicitSupportedLngs: true, // hi-IN -> hi, mr-IN -> mr
    load: 'languageOnly',
    fallbackLng: 'en',
    detection: {
      order: ['localStorage', 'navigator'], // remembered choice first, then phone language
      lookupLocalStorage: 'sanket.lang',
      caches: ['localStorage'],
    },
    interpolation: { escapeValue: false }, // React escapes rendered text
  })

// Keep <html lang> in sync for screen readers and correct font shaping.
const syncHtmlLang = (lng: string) => {
  document.documentElement.lang = lng.split('-')[0]
}
syncHtmlLang(i18n.resolvedLanguage ?? 'en')
i18n.on('languageChanged', syncHtmlLang)

export default i18n
