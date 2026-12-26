import { useCallback, useEffect, useState, type FormEvent } from 'react'
import type { Application } from '../services/applications'

type Sample = { checked_at: string; is_healthy: boolean; response_time_ms: number; error_message: string; status_code: number }
type Monitor = {
  check: { id: string; application_id: string; endpoint: string; interval_seconds: number; is_enabled: boolean }
  results: Sample[]
  allowed: boolean
}
type Incident = {
  id: string; target: string; started_at: string; resolved_at?: string
  evidence: { id: string; at: string; error: string; ms: number; trace_id?: string; signals?: Record<string,string> }[]
  recommendation: string; analysis?: string; decision?: string; reviewed_at: string; reviewer: string
}

const field = 'rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2'
const button = field + ' hover:border-violet-400'
const timestamp = (value: string) => new Date(/(Z|[+-]\d\d:\d\d)$/.test(value) ? value : value + 'Z').getTime()
const date = (value: string) => new Date(timestamp(value)).toLocaleString()

export default function Monitoring({ apps, token, manage }: { apps: Application[]; token: string; manage: boolean }) {
  const [info, setInfo] = useState({ demo: false, ai: false, cloud: false })
  const [rows, setRows] = useState<Monitor[]>([])
  const [issues, setIssues] = useState<Incident[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [now, setNow] = useState(0)
  const [offline, setOffline] = useState(false)
  const request = useCallback(async (path: string, method = 'GET', body?: object) => {
    const res = await fetch('/api/v1/' + path, {
      method, headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    const data = res.status === 204 ? null : await res.json()
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Check your monitor settings.')
    return data
  }, [token])

  const refresh = useCallback(async () => {
    try {
      const [checks, incidents] = await Promise.all([request('monitors'), request('incidents')])
      setRows(checks)
      setNow(Date.now())
      setIssues(incidents)
      setOffline(false)
    } catch { setOffline(true) }
  }, [request])

  useEffect(() => {
    request("monitoring-info").then(setInfo).catch(() => setOffline(true))
    const initial = setTimeout(refresh, 0)
    const timer = setInterval(refresh, 5000)
    return () => { clearTimeout(initial); clearInterval(timer) }
  }, [refresh, request])

  async function act(path: string, method = 'POST', body?: object) {
    setError('')
    setBusy(true)
    try { await request(path, method, body); await refresh() }
    catch (err) { setError(err instanceof Error ? err.message : 'Request failed.') }
    finally { setBusy(false) }
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    act('monitors', 'POST', data)
  }

  return <fieldset disabled={busy} className="mt-10 space-y-4">
    <div className="flex items-center justify-between">
      <h2 className="text-xl font-semibold">Health monitors</h2>
      <span className="text-zinc-400">{busy ? 'Working…' : 'Refreshes every 5s'}</span>
    </div>
    {offline && <p role="alert">Updates paused. Check your connection or sign in again.</p>}
    {error && <p role="alert" className="text-rose-300">{error}</p>}
    {manage && info.demo && <div className="flex flex-wrap items-center gap-3 rounded-xl border border-violet-400/30 bg-violet-500/10 p-4">
      <div className="mr-auto"><strong>Local demo service</strong><p className="text-zinc-300">Register http://127.0.0.1:8100 and monitor /health every 5s.</p></div>
      <button className={button} onClick={() => act("demo/fail")}>Simulate outage</button>
      <button className={button} onClick={() => act("demo/recover")}>Restore service</button>
    </div>}
    {!apps.length ? <p className="text-zinc-400">Register an application to start monitoring.</p> : manage &&
      <form onSubmit={create} className="flex flex-wrap items-end gap-3">
        <label className="grid gap-2">Application<select className={field} name="application_id">
          {apps.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
        </select></label>
        <label className="grid gap-2">Health path<input className={field} name="endpoint" required defaultValue="/health" /></label>
        <label className="grid gap-2">Interval (s)<input className={field + ' w-24'} name="interval_seconds" type="number" min="5" max="86400" required defaultValue="30" /></label>
        <button className="rounded-lg bg-violet-600 px-4 py-2.5 hover:bg-violet-500">Add monitor</button>
      </form>}
    {rows.map(({check: c, results, allowed}) => {
      const app = apps.find(a => a.id === c.application_id)
      const path = 'monitors/' + c.id
      const last = results[0]
      const paused = !app?.is_active || !c.is_enabled
      const stale = last && now - timestamp(last.checked_at) > (c.interval_seconds + 20) * 1000
      return <article key={c.id} className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><strong>{app?.name} · {c.endpoint}</strong> · every {c.interval_seconds}s
            <p className="mt-1 text-zinc-400">{!allowed ? 'URL blocked' : paused ? 'Paused' : !last ? 'Awaiting first check' : stale ? 'Stale · check worker' :
              last.is_healthy ? 'Healthy' : last.error_message}
              {last && ' · ' + last.response_time_ms + ' ms · ' + date(last.checked_at)}</p>
          </div>
          {manage && <div className="flex flex-wrap gap-2">
            <button className={button} disabled={paused || !allowed} onClick={() => act(path + '/run')}>Run now</button>
            <button className={button} onClick={() => act(path, 'PATCH', {is_enabled: !c.is_enabled})}>{c.is_enabled ? 'Pause' : 'Resume'}</button>
            <button className={button} onClick={() => confirm('Delete this monitor and all its results and incidents?') && act(path, 'DELETE')}>Delete</button>
          </div>}
        </div>
        <div className="mt-4 flex gap-1">{[...results].reverse().map(r =>
          <span key={r.checked_at} title={date(r.checked_at) + ' · ' + (r.error_message || r.status_code)}
            className={'h-2 w-7 rounded-sm ' + (r.is_healthy ? 'bg-emerald-400' : 'bg-rose-400')} />)}</div>
      </article>
    })}
    <h2 className="pt-5 text-xl font-semibold">Incidents · {issues.filter(i => !i.resolved_at).length} open</h2>
    {!issues.length && <p className="text-zinc-400">Two consecutive failed checks open an incident. A successful check resolves it.</p>}
    {issues.map(i => <details key={i.id} className="rounded-xl border border-zinc-800 p-5 wrap-anywhere">
      <summary className="cursor-pointer">
        <span className={i.resolved_at ? 'text-emerald-300' : 'text-rose-300'}>{i.resolved_at ? 'Resolved' : 'Open'}</span> · {i.target} · {date(i.started_at)}
      </summary>
      <div className="mt-4 space-y-3">
        {i.evidence.map(e => <p key={e.id} title={e.id} className="text-zinc-400">{date(e.at)} · {e.error} · {e.ms} ms</p>)}
        {i.evidence[1]?.trace_id && <div className="space-y-2 rounded-lg bg-zinc-950 p-4">
          <p>Tempo trace · <code>{i.evidence[1].trace_id}</code></p>
          {Object.entries(i.evidence[1].signals ?? {}).map(([k,v]) =>
            <p key={k}><span className="capitalize text-violet-300">{k}</span> · {v}</p>)}
          {manage && <button className={button} onClick={() => act('incidents/' + i.id + '/diagnostics')}>Refresh telemetry</button>}
        </div>}
        <p>Suggested check · {i.recommendation}</p>
        {i.analysis ? <p className="whitespace-pre-wrap text-violet-200">AI hypothesis · {i.analysis}</p> :
          manage && info.ai && <button className={button} onClick={() => { if (!info.cloud || confirm("Send probe errors, timings and signal summaries to OpenAI for one billed analysis?")) act('incidents/' + i.id + '/investigate') }}>{info.cloud ? 'Analyze with OpenAI · billed API call' : 'Investigate with local AI'}</button>}
        {i.decision ? <p>Dry run {i.decision} by {i.reviewer} · {date(i.reviewed_at)}</p> : manage && !i.resolved_at &&
          <div className="flex flex-wrap items-center gap-2">Review only · no service changes
            {['approved','rejected'].map(d => <button key={d} className={button} onClick={() => act('incidents/' + i.id + '/review/' + d)}>{d === 'approved' ? 'Approve' : 'Reject'}</button>)}
          </div>}
        {i.resolved_at && <p>Recovery verified · {date(i.resolved_at)}</p>}
      </div>
    </details>)}
  </fieldset>
}
