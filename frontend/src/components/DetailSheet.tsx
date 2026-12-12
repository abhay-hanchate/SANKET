import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ExternalLink, X, type LucideIcon } from 'lucide-react'
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'

/** External link with a ≥48 px tap height; long URLs wrap. */
export function SourceLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer"
      className="inline-flex min-h-12 items-center gap-1.5 break-all text-base text-primary underline underline-offset-4">
      <ExternalLink aria-hidden className="size-4 shrink-0" />
      {children}
    </a>
  )
}

/** Right-side panel for one thing tapped on the map (hospital, flood spot, tunnel). */
export function DetailSheet({ open, onClose, icon: Icon, title, description, children }: {
  open: boolean
  onClose: () => void
  icon: LucideIcon
  title: ReactNode
  description: string
  children: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <Sheet open={open} onOpenChange={(o) => { if (!o) onClose() }}>
      <SheetContent side="right" showCloseButton={false} className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-md">
        <SheetHeader className="flex-row items-start justify-between gap-2">
          <div className="flex flex-col gap-1">
            <SheetTitle className="flex items-center gap-2 text-xl">
              <Icon aria-hidden className="size-6 shrink-0" />
              <span lang="en">{title}</span>
            </SheetTitle>
            <SheetDescription className="text-base">{description}</SheetDescription>
          </div>
          <SheetClose className="flex min-h-12 shrink-0 items-center gap-1.5 rounded-md border px-3 text-base hover:bg-muted">
            <X aria-hidden className="size-5" />
            <span>{t('dataSources.close')}</span>
          </SheetClose>
        </SheetHeader>
        {children}
      </SheetContent>
    </Sheet>
  )
}
