import type { TFunction } from 'i18next'
import type { Switch } from '@/lib/cases'

/** S6.1 one sentence for a switch: who said no, why, and where to go now (or that there is no standby). */
export function switchText(t: TFunction, sw: Switch): string {
  const from = sw.from.name ?? t('dataSources.unknown')
  const why = sw.why === 'timeout' ? t('switch.why.timeout')
    : sw.why === 'declined' || sw.why === 'cannot_take'
      ? (sw.reason ? t('switch.why.declinedReason', { reason: t(`declineReason.${sw.reason as 'other'}`) }) : t('switch.why.declined'))
      : t('switch.why.unknown')
  return sw.to ? t('switch.to', { from, why, to: sw.to.name ?? t('dataSources.unknown') }) : t('switch.none', { from, why })
}
