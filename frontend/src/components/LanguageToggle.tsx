import { useTranslation } from 'react-i18next'
import { Languages } from 'lucide-react'
import { SUPPORTED_LANGUAGES } from '@/i18n'
import { cn } from '@/lib/utils'

/** Three always-visible buttons, each labelled in its own script, >=48px tall. */
export function LanguageToggle() {
  const { t, i18n } = useTranslation()
  const current = i18n.resolvedLanguage
  return (
    <div role="group" aria-label={t('language.label')} className="flex items-center gap-1">
      <Languages aria-hidden className="size-5 text-white/70 max-[1439px]:hidden" />
      {SUPPORTED_LANGUAGES.map((lng) => (
        <button
          key={lng}
          type="button"
          lang={lng}
          aria-pressed={current === lng}
          onClick={() => void i18n.changeLanguage(lng)}
          className={cn(
            'min-h-12 min-w-12 rounded-md border border-white/25 px-2 sm:px-3 text-base font-medium text-white hover:bg-white/10',
            current === lng && 'border-white bg-white text-ink hover:bg-white',
          )}
        >
          {t(`language.${lng}`)}
        </button>
      ))}
    </div>
  )
}
