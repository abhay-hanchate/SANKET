type Props = { title: string; section: string }

/** Empty-screen shell used until the screen's build section fills it. Shows no data. */
export function ScreenPlaceholder({ title, section }: Props) {
  return (
    <section className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
      <h1 className="text-3xl font-semibold">{title}</h1>
      <p className="text-lg text-muted-foreground">Built in section {section}</p>
    </section>
  )
}
