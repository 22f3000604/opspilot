import Monitoring from "./Monitoring"
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Blocks, ChevronRight, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { applicationApi, type Application } from '../services/applications'

const secondary = 'rounded-lg border border-zinc-700 px-4 py-2 hover:bg-zinc-800'
const primary = 'flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2 font-medium hover:bg-violet-500'
const input = 'mt-2 block w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2.5 focus:border-violet-400'

function errorText(error: unknown) {
  return error instanceof Error && !(error instanceof TypeError)
    ? error.message : 'Could not reach OpsPilot. Check your connection.'
}

export default function Applications({ token, canManage }: { token: string; canManage: boolean }) {
  const api = useMemo(() => applicationApi(token), [token])
  const [items, setItems] = useState<Application[]>([])
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState<Application>()
  const [mode, setMode] = useState<'list' | 'form' | 'delete'>('list')

  useEffect(() => {
    const controller = new AbortController()
    api.list(controller.signal)
      .then(setItems)
      .catch(err => { if (!controller.signal.aborted) setError(errorText(err)) })
      .finally(() => { if (!controller.signal.aborted) setBusy(false) })
    return () => controller.abort()
  }, [api, revision])

  function close() {
    setMode('list')
    setSelected(undefined)
    setError('')
  }

  async function run(action: () => Promise<void>) {
    setError('')
    setBusy(true)
    try { await action() }
    catch (err) { setError(errorText(err)) }
    finally { setBusy(false) }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const data = { name: String(form.get('name')).trim(), base_url: String(form.get('base_url')).trim() }
    run(async () => {
      if (selected) {
        const updated = await api.update(selected.id, { ...data, is_active: form.has('active') })
        setItems(items.map(item => item.id === updated.id ? updated : item))
      } else {
        const created = await api.create(data)
        setItems([created, ...items])
      }
      close()
    })
  }

  return (
    <section className="mt-9 text-sm [&_button:disabled]:opacity-50" aria-busy={busy}>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <h2 className="text-xl font-semibold">Applications</h2>
        {mode === 'list' && <div className="flex gap-2">
          <button className={secondary} disabled={busy} aria-label="Refresh applications"
            onClick={() => { setError(''); setBusy(true); setRevision(revision + 1) }}>
            <RefreshCw size={16} className={busy ? 'animate-spin' : ''} />
          </button>
          {canManage && <button className={primary} disabled={busy}
            onClick={() => { setError(''); setMode('form') }}>
            <Plus size={16} /> Add application
          </button>}
        </div>}
      </div>

      {error && <p role="alert" className="mb-4 text-rose-300">{error}</p>}
      <div className="rounded-xl border border-zinc-800 bg-zinc-900/40">
        {mode === 'list' && <>
          {!items.length && !error && <div className="px-6 py-16 text-center">
            <Blocks className="mx-auto mb-4 text-violet-400" size={32} />
            <h3 className="text-lg font-medium">{busy ? 'Loading applications…' : 'No applications connected'}</h3>
            {!busy && <p className="mt-2 text-zinc-400">Register a service using its name and base URL.</p>}
          </div>}
          {items.map(item => (
            <button key={item.id} disabled={busy}
              onClick={() => run(async () => { setSelected(await api.get(item.id)); setMode('form') })}
              className="flex w-full items-center gap-3 border-b border-zinc-800 px-4 py-5 text-left last:border-0 hover:bg-zinc-800/50">
              <Blocks size={20} className="shrink-0 text-violet-400" />
              <span className="min-w-0 flex-1 wrap-anywhere">
                <strong>{item.name}</strong>
                <span className="block text-zinc-400">{item.base_url}</span>
              </span>
              <span className="rounded-full bg-zinc-800 px-3 py-1 text-xs">{item.is_active ? 'Enabled' : 'Disabled'}</span>
              <ChevronRight size={16} />
            </button>
          ))}
        </>}

        {mode === 'form' && <form onSubmit={save} className="p-6">
          <h3 className="mb-5 text-lg font-medium">{selected ? 'Application details' : 'Register application'}</h3>
          <fieldset disabled={!canManage || busy} className="grid gap-5 sm:grid-cols-2">
            <label>Application name
              <input name="name" className={input} required minLength={2} maxLength={100}
                placeholder="Examination Portal" defaultValue={selected?.name} />
            </label>
            <label>Base URL
              <input name="base_url" className={input} type="url" required maxLength={2048}
                placeholder="http://127.0.0.1:5000" defaultValue={selected?.base_url} />
            </label>
            {selected && <label className="flex items-center gap-2">
              <input type="checkbox" name="active" defaultChecked={selected.is_active} /> Enabled
            </label>}
          </fieldset>
          {selected && <p className="mt-4 text-zinc-400">Registered {new Date(selected.created_at).toLocaleString()}</p>}
          <div className="mt-6 flex flex-wrap gap-3">
            {canManage && <button disabled={busy} className={primary}>{selected ? 'Save changes' : 'Register application'}</button>}
            <button type="button" disabled={busy} className={secondary} onClick={close}>{canManage ? 'Cancel' : 'Back'}</button>
            {selected && canManage && <button type="button" disabled={busy} onClick={() => setMode('delete')}
              className="flex items-center gap-2 text-rose-300 sm:ml-auto"><Trash2 size={16} /> Delete</button>}
          </div>
        </form>}

        {mode === 'delete' && selected && <div className="p-6">
          <h3 className="text-lg wrap-anywhere">Delete {selected.name} from OpsPilot?</h3>
          <p className="my-4 text-zinc-400">This permanently removes the registration, monitors, incident history and reviews. The external service is unaffected.</p>
          <div className="flex gap-3">
            <button disabled={busy} className={secondary} onClick={() => setMode('form')}>Cancel</button>
            <button disabled={busy} className="rounded-lg bg-rose-700 px-4 py-2" onClick={() => run(async () => {
              await api.remove(selected.id)
              setItems(items.filter(item => item.id !== selected.id))
              close()
            })}>Confirm deletion</button>
          </div>
        </div>}
      </div>
      {mode === "list" && <Monitoring token={token} apps={items} manage={canManage} />}
    </section>
  )
}
