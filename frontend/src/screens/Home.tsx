import { Link } from 'react-router'
import { screenRoutes } from '@/routes'

/** Launcher: one big tile per screen, so each tablet/phone can open its own role. */
export default function Home() {
  return (
    <section className="mx-auto grid w-full max-w-5xl grid-cols-1 gap-4 p-6 sm:grid-cols-2 lg:grid-cols-3">
      <h1 className="sr-only">SANKET screens</h1>
      {screenRoutes.map(({ path, label, icon: Icon }) => (
        <Link
          key={path}
          to={path}
          className="flex min-h-28 items-center gap-4 rounded-xl border p-5 text-xl font-semibold hover:bg-muted"
        >
          <Icon aria-hidden className="size-8" />
          <span>{label}</span>
        </Link>
      ))}
    </section>
  )
}
