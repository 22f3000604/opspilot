import { Link } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { Building2, Boxes, LogOut, Mail, RefreshCw, Search, ShieldCheck, Users } from 'lucide-react'
import Brand from '../components/Brand'

type Overview = {
  organizations: { id: string; name: string; company_url: string | null; created_at: string }[]
  members: { id: string; organization_id: string; created_at: string; name: string; email: string; role: string; is_active: boolean }[]
  applications: { id: string; organization_id: string; name: string; base_url: string; is_active: boolean }[]
  invitations: { id: string; organization_id: string; email: string; expires_at: string }[]
}

const panels = [
  { key: 'organizations', label: 'Organizations', icon: Building2 },
  { key: 'members', label: 'People', icon: Users },
  { key: 'applications', label: 'Applications', icon: Boxes },
  { key: 'invitations', label: 'Invitations', icon: Mail },
] as const

export default function Admin({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [data, setData] = useState<Overview>()
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const [panel, setPanel] = useState<(typeof panels)[number]>(panels[0])
  const [scope, setScope] = useState('')
  const [query, setQuery] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      const response = await fetch('/api/v1/admin/overview', {
        headers: { Authorization: 'Bearer ' + token },
        signal: controller.signal,
      })
      if (!response.ok) throw new Error()
      const overview = await response.json()
      if (!controller.signal.aborted) setData(overview)
    }
    load().catch(() => {
      if (!controller.signal.aborted) setError('Unable to load platform data. Retry or sign in again.')
    })
    return () => controller.abort()
  }, [token, revision])

  const organizations = new Map(data?.organizations.map(org => [org.id, org.name]))
  const rows = data?.[panel.key].map(item => {
    if ('company_url' in item) {
      const people = data.members.filter(person => person.organization_id === item.id)
      const admins = people.filter(person => ['admin', 'super_admin'].includes(person.role))
      const contacts = admins.map(person => person.name + ' (' + person.email + ')').join(', ')
      const apps = data.applications.filter(app => app.organization_id === item.id)
      return {
        id: item.id, org: item.id, name: item.name,
        detail: [item.company_url || 'Website not provided', 'Created ' + new Date(item.created_at).toLocaleDateString(),
          'Admins: ' + (contacts || 'None')].join(' · '),
        status: people.length + ' users · ' + apps.length + ' apps',
      }
    }
    const org = item.organization_id
    const company = organizations.get(org)
    if ('expires_at' in item) return {
      id: item.id, org, name: item.email,
      detail: company + ' · Expires ' + new Date(item.expires_at).toLocaleString(), status: 'Pending',
    }
    const info = 'email' in item
      ? item.email + ' · ' + item.role + ' · Joined ' + new Date(item.created_at).toLocaleDateString()
      : item.base_url
    return {
      id: item.id, org, name: item.name, detail: company + ' · ' + info,
      status: item.is_active ? 'Active' : 'Disabled',
    }
  }).filter(row => (!scope || scope === row.org) &&
    (row.name + ' ' + row.detail).toLowerCase().includes(query.trim().toLowerCase()))

  return (
    <div className="min-h-dvh">
      <header className="border-b border-zinc-800">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-5">
          <Brand />
          <button onClick={onLogout} className="flex items-center gap-2 text-sm text-zinc-300 hover:text-white">
            <LogOut size={16} /> Sign out
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-5 py-10">
        <div className="flex items-center gap-2 text-sm text-violet-300">
          <ShieldCheck size={17} /> Super admin
        </div>
        <div className="mt-2 mb-8 flex items-center justify-between gap-3">
          <h1 className="text-3xl font-semibold tracking-tight wrap-anywhere">Platform overview</h1>
          <button className="flex items-center gap-2 rounded-lg border border-zinc-700 px-3 py-2 text-sm hover:bg-zinc-800"
            disabled={!error && !data} onClick={() => {
              setData(undefined)
              setError('')
              setRevision(revision + 1)
            }}>
            <RefreshCw size={15} /> Refresh
          </button>
        </div>
        {!data && <p role="status">{error || 'Loading platform…'}</p>}
        {data && <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {panels.map(({ key, label, icon: Icon }, index) => (
              <button key={key} aria-pressed={key === panel.key}
                onClick={() => { setPanel(panels[index]); setQuery('') }}
                className="flex items-center justify-between rounded-xl border border-zinc-800 bg-zinc-900/50 p-5 text-left hover:border-zinc-600 aria-pressed:border-violet-500 aria-pressed:bg-violet-500/10">
                <span className="flex items-center gap-3 text-sm text-zinc-200"><Icon size={18} className="text-violet-300" />{label}</span>
                <strong className="text-2xl font-semibold">{data[key].length}</strong>
              </button>
            ))}
          </div>
          <section className="mt-7 rounded-xl border border-zinc-800 bg-zinc-900/40">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-zinc-800 p-5">
              <h2 className="font-semibold">{panel.label}</h2>
              <select aria-label="Organization" value={scope}
                onChange={event => setScope(event.target.value)}
                className="max-w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm">
                <option value="">All organizations</option>
                {data.organizations.map(org => <option key={org.id} value={org.id}>{org.name}</option>)}
              </select>
              <label className="flex items-center gap-2 rounded-lg border border-zinc-700 px-3 py-2 text-zinc-400 focus-within:border-violet-500">
                <Search size={16} />
                <input type="search" aria-label="Search" placeholder="Search" value={query}
                  onChange={e => setQuery(e.target.value)} className="w-40 text-sm text-white outline-none" />
              </label>
            </div>
            {rows?.map(row => (
              <div key={row.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800 p-5 last:border-none">
                <div className="min-w-0 flex-1 basis-60 wrap-anywhere"><p>{row.name}</p><p className="text-sm text-zinc-400">{row.detail}</p></div>
                <span className="rounded-full bg-zinc-800 px-3 py-1 text-xs">{row.status}</span>
              </div>
            ))}
            {!rows?.length && <p className="p-12 text-center text-sm text-zinc-400">
              {query.trim() || scope ? 'No matches found.' : 'No ' + panel.label.toLowerCase() + ' yet.'}
            </p>}
          </section>
          <Link className="mt-6 inline-block text-sm text-violet-300" to="/dashboard">Monitoring overview →</Link>
        </>}
      </main>
    </div>
  )
}
