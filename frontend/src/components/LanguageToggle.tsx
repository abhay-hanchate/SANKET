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
      <Languages aria-hidden className="size-5 text-muted-foreground" />
      {SUPPORTED_LANGUAGES.map((lng) => (
        <button
          key={lng}
          type="button"
          lang={lng}
          aria-pressed={current === lng}
          onClick={() => void i18n.changeLanguage(lng)}
          className={cn(
            'min-h-12 min-w-12 rounded-md border px-3 text-base font-medium hover:bg-muted',
            current === lng && 'border-primary bg-primary text-primary-foreground hover:bg-primary',
          )}
        >
          {t(`language.${lng}`)}
        </button>
      ))}
    </div>
  )
}
