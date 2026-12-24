import { Link } from 'react-router-dom'
import { LogOut, RadioTower } from 'lucide-react'
import Brand from '../components/Brand'
import type { User } from '../services/auth'

export default function Dashboard({ user, onLogout }: { user: User; onLogout: () => void }) {
  return (
    <div className="min-h-dvh">
      <header className="border-b border-zinc-800">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-6 py-5">
          <Brand />
          <button onClick={onLogout} className="flex items-center gap-2 text-sm text-zinc-300 hover:text-white">
            <LogOut size={16} /> Sign out
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-6 py-12">
        <h1 className="text-3xl font-semibold tracking-tight">Overview</h1>
        <p className="mt-2 text-sm wrap-anywhere text-zinc-400">
          {user.name} · {user.email} · <span className="capitalize">{user.role}</span>
        </p>
        <section className="mt-9 rounded-2xl border border-zinc-800 bg-zinc-900/40 px-6 py-20 text-center">
          <RadioTower className="mx-auto mb-5 text-violet-400" size={36} />
          <h2 className="text-xl font-medium">No applications connected</h2>
          <p className="mx-auto mt-2 max-w-sm text-sm leading-6 text-zinc-400">
            Application health and recent incidents will appear here once monitoring starts.
          </p>
        </section>
        {user.role === "super_admin" && <Link className="mt-6 inline-block text-sm text-violet-300" to="/admin">Admin dashboard →</Link>}
      </main>
    </div>
  )
}
