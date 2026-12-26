import Applications from '../components/Applications'
import { Link } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import Brand from '../components/Brand'
import type { User } from '../services/auth'

export default function Dashboard({ token, user, onLogout }: { token: string; user: User; onLogout: () => void }) {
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
        <details className="mt-3 text-xs text-zinc-400"><summary className="cursor-pointer">Account settings</summary>
          <p className="mt-2">User ID for API access · <code>{user.id}</code></p>
        </details>
        <Applications token={token} canManage={user.role === 'admin' || user.role === 'super_admin'} />
        {user.role === "super_admin" && <Link className="mt-6 inline-block text-sm text-violet-300" to="/admin">Admin dashboard →</Link>}
      </main>
    </div>
  )
}
