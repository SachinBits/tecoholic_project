import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import {
  Camera, Check, ChevronDown, ChevronRight, ClipboardCheck, FileText, ImageOff, Loader2, Plus, RotateCcw,
  Sun, Trash2, Upload, X,
} from 'lucide-react'
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import {
  CATEGORY_LABEL, del, get, post, upload, type Audit, type Incident, type Paged, type Photo, type Report,
  type Severity, type Site,
} from '../api'
import { useAuth } from '../auth'
import {
  Button, Card, Empty, ErrorBox, Field, Input, Modal, PageHeader, Select, SeverityBadge, Spinner, StatusBadge,
  Tag, Textarea, fmtDate, fmtLocal, useToast,
} from '../ui'

// ---------------------------------------------------------------- list
export function Audits() {
  const { can } = useAuth()
  const [params, setParams] = useSearchParams()
  const [status, setStatus] = useState('')
  const q = useQuery({
    queryKey: ['audits', status],
    queryFn: () => get<Paged<Audit>>(`/audits?limit=100${status ? `&status=${status}` : ''}`),
  })
  const creating = params.get('new') === '1'
  return (
    <>
      <PageHeader title="Audits" subtitle="Each audit is one site visit with its photos, incidents and report."
        actions={can('officer') && <Button onClick={() => setParams({ new: '1' })}><Plus className="h-4 w-4" /> New audit</Button>} />
      <div className="mb-4 flex gap-2">
        {['', 'processing', 'review', 'reported'].map((s) => (
          <button key={s} onClick={() => setStatus(s)} className={clsx('rounded-full px-3 py-1 text-sm', status === s ? 'bg-ink text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200')}>
            {s ? { processing: 'Analysing', review: 'In review', reported: 'Reported' }[s] : 'All'}
          </button>
        ))}
      </div>
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <div className="p-4"><ErrorBox error={q.error} /></div> : q.data!.items.length === 0 ? (
          <Empty icon={<ClipboardCheck className="h-8 w-8" />} title="No audits yet">Start an audit after your next site walk-around.</Empty>
        ) : (
          <table className="w-full text-sm">
            <thead className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
              <tr><th className="px-5 py-3">Audit</th><th className="px-5 py-3">Site</th><th className="px-5 py-3">Photos</th><th className="px-5 py-3">Incidents</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Date</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {q.data!.items.map((a) => (
                <tr key={a.id} className="hover:bg-slate-50">
                  <td className="px-5 py-3"><Link to={`/app/audits/${a.id}`} className="font-medium text-ink hover:underline">{a.reference}</Link><div className="text-xs text-slate-500">{a.title}</div></td>
                  <td className="px-5 py-3">{a.site.name}</td>
                  <td className="px-5 py-3">{a.photo_count}</td>
                  <td className="px-5 py-3">{a.incident_count}</td>
                  <td className="px-5 py-3"><StatusBadge s={a.status} /></td>
                  <td className="px-5 py-3 text-slate-500">{fmtDate(a.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      <NewAudit open={creating} onClose={() => setParams({})} />
    </>
  )
}

function NewAudit({ open, onClose }: { open: boolean; onClose: () => void }) {
  const nav = useNavigate()
  const sites = useQuery({ queryKey: ['sites'], queryFn: () => get<Site[]>('/sites'), enabled: open })
  const [siteId, setSiteId] = useState('')
  const [title, setTitle] = useState('')
  const [notes, setNotes] = useState('')
  const m = useMutation({
    mutationFn: () => post<Audit>('/audits', { site_id: siteId || sites.data?.[0]?.id, title, notes }),
    onSuccess: (a) => nav(`/app/audits/${a.id}`),
  })
  return (
    <Modal open={open} onClose={onClose} title="New audit">
      {sites.isLoading ? <Spinner /> : sites.data?.length === 0 ? (
        <Empty title="Add a site first"><Link to="/app/sites" className="text-brand-700 underline">Go to Sites</Link></Empty>
      ) : (
        <form className="space-y-4" onSubmit={(e: FormEvent) => { e.preventDefault(); m.mutate() }}>
          <Field label="Site">
            <Select value={siteId || sites.data?.[0]?.id || ''} onChange={(e) => setSiteId(e.target.value)}>
              {sites.data?.map((s) => <option key={s.id} value={s.id}>{s.name}{s.location ? ` · ${s.location}` : ''}</option>)}
            </Select>
          </Field>
          <Field label="Title" hint="Optional, e.g. 'Weekly walk-around, level 12'"><Input value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
          <Field label="Notes"><Textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
          <ErrorBox error={m.error} />
          <div className="flex justify-end gap-2"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={m.isPending}>Create and add photos</Button></div>
        </form>
      )}
    </Modal>
  )
}

// ---------------------------------------------------------------- uploader
function Uploader({ audit, onDone }: { audit: Audit; onDone: () => void }) {
  const toast = useToast()
  const { me } = useAuth()
  const [files, setFiles] = useState<File[]>([])
  const [times, setTimes] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const add = (list: FileList | null) => {
    if (!list) return
    const arr = Array.from(list).filter((f) => f.type.startsWith('image/'))
    setFiles((f) => [...f, ...arr])
    setTimes((t) => [...t, ...arr.map(() => '')])
  }
  const send = async () => {
    setBusy(true)
    try {
      const form = new FormData()
      files.forEach((f, i) => { form.append('files', f); form.append('captured_at', times[i] ?? '') })
      await upload(`/audits/${audit.id}/photos`, form)
      toast('ok', `${files.length} photo(s) uploaded. The SiteGuard agent is analysing them.`)
      setFiles([]); setTimes([])
      onDone()
    } catch (e) {
      toast('error', (e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-semibold text-ink">Add photos</h2>
          <p className="text-sm text-slate-500">Faces are blurred and location data removed before upload is stored. {me.usage.photos_left} photos left this month.</p>
        </div>
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50">
          <Camera className="h-4 w-4" /> Choose photos
          <input type="file" accept="image/jpeg,image/png,image/webp,image/heic" multiple className="hidden" onChange={(e) => { add(e.target.files); e.target.value = '' }} />
        </label>
      </div>
      {files.length > 0 && (
        <div className="mt-4 space-y-2">
          <p className="text-xs text-slate-500">Capture time (site local time) is used for the midday-break rule. Leave empty to use the time saved in the photo.</p>
          {files.map((f, i) => (
            <div key={i} className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 p-2 text-sm">
              <span className="min-w-0 flex-1 truncate">{f.name} <span className="text-slate-400">({(f.size / 1e6).toFixed(1)} MB)</span></span>
              <Input type="datetime-local" className="w-56" value={times[i]} onChange={(e) => setTimes((t) => t.map((x, j) => (j === i ? e.target.value : x)))} />
              <button onClick={() => { setFiles((x) => x.filter((_, j) => j !== i)); setTimes((x) => x.filter((_, j) => j !== i)) }} className="rounded p-1 text-slate-400 hover:bg-slate-100" aria-label="Remove"><X className="h-4 w-4" /></button>
            </div>
          ))}
          <div className="flex justify-end"><Button onClick={send} loading={busy}><Upload className="h-4 w-4" /> Upload {files.length} photo(s)</Button></div>
        </div>
      )}
    </Card>
  )
}

// ---------------------------------------------------------------- detail
export function AuditDetail() {
  const { id = '' } = useParams()
  const { can } = useAuth()
  const nav = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery({
    queryKey: ['audit', id],
    queryFn: () => get<Audit>(`/audits/${id}`),
    refetchInterval: (query) => (query.state.data?.photos?.some((p) => p.status === 'queued' || p.status === 'processing') ? 3000 : false),
  })
  const [selected, setSelected] = useState<string | null>(null)
  const audit = q.data
  const photos = useMemo(() => audit?.photos ?? [], [audit])
  useEffect(() => { if (!selected && photos.length) setSelected(photos[0].id) }, [photos, selected])
  const refresh = () => { qc.invalidateQueries({ queryKey: ['audit', id] }); qc.invalidateQueries({ queryKey: ['me'] }) }

  const report = useMutation({
    mutationFn: () => post<Report>(`/audits/${id}/report`),
    onSuccess: (r) => nav(`/app/reports/${r.id}`),
    onError: (e) => toast('error', (e as Error).message),
  })
  const remove = useMutation({
    mutationFn: () => del(`/audits/${id}`),
    onSuccess: () => { toast('ok', 'Audit deleted'); nav('/app/audits') },
  })

  if (q.isLoading) return <Spinner />
  if (q.error || !audit) return <ErrorBox error={q.error} />
  const incidents = audit.incidents ?? []
  const pending = incidents.filter((i) => i.status === 'pending').length
  const working = photos.filter((p) => p.status === 'queued' || p.status === 'processing').length
  const photo = photos.find((p) => p.id === selected)

  return (
    <>
      <PageHeader
        title={<span className="flex items-center gap-3">{audit.reference} <StatusBadge s={audit.status} /></span>}
        subtitle={<><Link className="underline" to={`/app/sites/${audit.site.id}`}>{audit.site.name}</Link> · {audit.title} · {fmtDate(audit.created_at)}</>}
        actions={<>
          {audit.report ? <Link to={`/app/reports/${audit.report.id}`}><Button variant="secondary"><FileText className="h-4 w-4" /> Open report</Button></Link> : null}
          {can('officer') && audit.status !== 'reported' && (
            <Button onClick={() => report.mutate()} loading={report.isPending} disabled={!photos.length || working > 0 || pending > 0}
              title={working ? 'Wait for analysis to finish' : pending ? 'Confirm or reject every incident first' : undefined}>
              <FileText className="h-4 w-4" /> {audit.report ? 'Redraft report' : 'Draft report'}
            </Button>
          )}
          {can('admin') && <Button variant="ghost" onClick={() => confirm('Delete this audit, its photos and incidents?') && remove.mutate()}><Trash2 className="h-4 w-4" /></Button>}
        </>}
      />
      {audit.notes && <p className="-mt-3 mb-5 text-sm text-slate-600">{audit.notes}</p>}

      {can('officer') && audit.status !== 'reported' && <div className="mb-6"><Uploader audit={audit} onDone={refresh} /></div>}

      {working > 0 && (
        <div className="mb-4 flex items-center gap-2 rounded-lg bg-sky-50 px-4 py-3 text-sm text-sky-800">
          <Loader2 className="h-4 w-4 animate-spin" /> Analysing {working} photo(s) with the SiteGuard agent on Microsoft Foundry…
        </div>
      )}
      {pending > 0 && working === 0 && (
        <div className="mb-4 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800">{pending} incident(s) need your review before the report can be drafted.</div>
      )}

      {photos.length === 0 ? <Card><Empty icon={<Camera className="h-8 w-8" />} title="No photos yet">Add photos from this site visit to start the analysis.</Empty></Card> : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="lg:col-span-2">
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-3">
              {photos.map((p) => <Thumb key={p.id} p={p} active={p.id === selected} count={incidents.filter((i) => i.photo_id === p.id && i.status !== 'rejected').length} onClick={() => setSelected(p.id)} />)}
            </div>
          </div>
          <div className="lg:col-span-3">{photo && <PhotoPanel photo={photo} incidents={incidents.filter((i) => i.photo_id === photo.id)} onChange={refresh} />}</div>
        </div>
      )}
    </>
  )
}

function Thumb({ p, active, count, onClick }: { p: Photo; active: boolean; count: number; onClick: () => void }) {
  return (
    <button onClick={onClick} className={clsx('relative aspect-square overflow-hidden rounded-lg bg-slate-200 ring-2', active ? 'ring-brand-500' : 'ring-transparent')}>
      <img src={`/api/photos/${p.id}/image`} alt={p.original_name} className="h-full w-full object-cover" loading="lazy" />
      <div className="absolute left-1 top-1">
        {p.status === 'done' ? (count > 0 ? <span className="rounded-full bg-red-600 px-1.5 text-xs font-semibold text-white">{count}</span> : <span className="rounded-full bg-emerald-600 p-0.5 text-white"><Check className="h-3 w-3" /></span>)
          : p.status === 'failed' ? <span className="rounded-full bg-red-600 px-1.5 text-xs text-white">!</span>
            : <span className="rounded-full bg-white/90 p-0.5"><Loader2 className="h-3 w-3 animate-spin" /></span>}
      </div>
    </button>
  )
}

function PhotoPanel({ photo, incidents, onChange }: { photo: Photo; incidents: Incident[]; onChange: () => void }) {
  const { can } = useAuth()
  const toast = useToast()
  const [trace, setTrace] = useState(false)
  const detail = useQuery({ queryKey: ['photo', photo.id, photo.status], queryFn: () => get<Photo>(`/photos/${photo.id}`), enabled: trace })
  const retry = useMutation({ mutationFn: () => post(`/photos/${photo.id}/retry`), onSuccess: onChange, onError: (e) => toast('error', (e as Error).message) })
  const f = photo.findings
  return (
    <Card className="overflow-hidden">
      <div className="relative bg-slate-900">
        <img src={`/api/photos/${photo.id}/image`} alt={photo.original_name} className="mx-auto max-h-[420px] object-contain" />
      </div>
      <div className="space-y-4 p-5">
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <span className="font-medium text-slate-700">{photo.original_name}</span>
          <span>· taken {fmtLocal(photo.captured_at)} ({photo.time_source ?? 'no time'})</span>
          <span>· {photo.faces_blurred} face(s) blurred</span>
          {photo.duration_s != null && <span>· analysed in {photo.duration_s}s</span>}
          <StatusBadge s={photo.status} />
        </div>

        {photo.status === 'failed' && (
          <div className="flex items-center justify-between gap-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">
            <span><ImageOff className="mr-1 inline h-4 w-4" /> Analysis failed: {photo.error}</span>
            {can('officer') && <Button size="sm" variant="secondary" onClick={() => retry.mutate()} loading={retry.isPending}><RotateCcw className="h-4 w-4" /> Retry</Button>}
          </div>
        )}
        {(photo.status === 'queued' || photo.status === 'processing') && <Spinner label="The SiteGuard agent is analysing this photo…" />}

        {f && (
          <>
            <div className="grid grid-cols-4 gap-2 text-center">
              {[['Workers', f.workers_visible], ['No helmet', f.workers_without_helmet], ['No vest', f.workers_without_vest], ['Unclear', f.workers_unclear]].map(([l, v]) => (
                <div key={l} className="rounded-lg bg-slate-50 py-2"><div className={clsx('text-xl font-semibold', (l === 'No helmet' || l === 'No vest') && Number(v) > 0 ? 'text-red-600' : 'text-ink')}>{v}</div><div className="text-xs text-slate-500">{l}</div></div>
              ))}
            </div>
            <p className="text-sm text-slate-700">{f.scene_description}</p>
            {photo.heat && (
              <div className={clsx('flex gap-2 rounded-lg p-3 text-sm', photo.heat.violation ? 'bg-red-50 text-red-800' : 'bg-slate-50 text-slate-600')}>
                <Sun className="h-4 w-4 flex-none" />
                <div>{photo.heat.explanation}{photo.heat.violation && <div className="mt-1 text-xs opacity-80">Schedule-compliance check only: it does not measure or prove heat stress in any worker.</div>}</div>
              </div>
            )}
            {photo.agent_reply && <div className="rounded-lg bg-brand-50/70 p-3 text-sm text-slate-700 ring-1 ring-brand-100"><Rich text={photo.agent_reply} /></div>}
          </>
        )}

        {incidents.length > 0 && (
          <div>
            <h3 className="mb-2 text-sm font-semibold text-ink">Incidents in this photo</h3>
            <div className="space-y-2">{incidents.map((i) => <IncidentReview key={i.id} inc={i} onChange={onChange} />)}</div>
          </div>
        )}
        {photo.status === 'done' && incidents.length === 0 && <div className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">No incidents found in this photo.</div>}
        {photo.status === 'done' && can('officer') && <MissedIssue photoId={photo.id} onChange={onChange} />}

        {photo.citations.length > 0 && (
          <details className="rounded-lg border border-slate-200 p-3 text-sm">
            <summary className="cursor-pointer font-medium text-slate-700">Rules retrieved ({photo.citations.length})</summary>
            <ul className="mt-2 space-y-2">
              {photo.citations.map((c, n) => (
                <li key={n}><Tag>{c.source === 'company' ? 'Company policy' : 'Built-in rule'}</Tag> <span className="font-mono text-xs">{c.rule_id || c.file}</span>{c.text && <p className="mt-1 text-xs text-slate-500">{c.text}</p>}</li>
              ))}
            </ul>
          </details>
        )}
        {photo.status === 'done' && (
          <div>
            <button className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700" onClick={() => setTrace(!trace)}>
              {trace ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />} Agent trace
            </button>
            {trace && (detail.isLoading ? <Spinner /> : (
              <ol className="mt-2 space-y-1 text-xs">
                {detail.data?.trace?.map((t, n) => (
                  <li key={n} className="rounded bg-slate-50 p-2 font-mono">
                    <span className="font-semibold">{t.type}</span>{t.tool ? ` · ${t.tool}` : ''}{t.ms != null ? ` · ${t.ms} ms` : ''}
                    <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap text-[11px] text-slate-600">{JSON.stringify(t.args ?? t.query ?? '', null, 1)}{'\n→ '}{JSON.stringify(t.result ?? t.results ?? '', null, 1)}</pre>
                  </li>
                ))}
                {detail.data?.response_id && <li className="text-slate-400">Foundry response id: {detail.data.response_id}</li>}
              </ol>
            ))}
          </div>
        )}
      </div>
    </Card>
  )
}

export function IncidentReview({ inc, onChange }: { inc: Incident; onChange: () => void }) {
  const { can } = useAuth()
  const toast = useToast()
  const [sev, setSev] = useState<Severity>(inc.severity)
  const [note, setNote] = useState('')
  const decide = useMutation({
    mutationFn: (decision: 'confirm' | 'reject') => post(`/incidents/${inc.id}/decide`, { decision, note, severity: sev }),
    onSuccess: onChange,
    onError: (e) => toast('error', (e as Error).message),
  })
  return (
    <div className="rounded-lg border border-slate-200 p-3">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Link to={`/app/incidents/${inc.id}`} className="font-mono text-xs text-slate-500 hover:underline">{inc.reference}</Link>
        <span className="font-medium text-ink">{CATEGORY_LABEL[inc.category] ?? inc.category}</span>
        <SeverityBadge s={inc.severity} />
        <StatusBadge s={inc.status} />
        {inc.source === 'rule_check' && <Tag>added by rule check</Tag>}
        {inc.source === 'officer' && <Tag className="bg-violet-50 text-violet-700 ring-violet-200">missed by AI · added by officer</Tag>}
        <span className="ml-auto font-mono text-xs text-slate-500" title={inc.rule_title}>{inc.rule_id}</span>
      </div>
      <p className="mt-1 text-sm text-slate-600">{inc.description}</p>
      {inc.status === 'pending' && can('officer') && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Select value={sev} onChange={(e) => setSev(e.target.value as Severity)} className="w-28 py-1.5"><option value="high">high</option><option value="medium">medium</option><option value="low">low</option></Select>
          <Input placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} className="min-w-40 flex-1 py-1.5" />
          <Button size="sm" onClick={() => decide.mutate('confirm')} loading={decide.isPending && decide.variables === 'confirm'}><Check className="h-4 w-4" /> Confirm</Button>
          <Button size="sm" variant="secondary" onClick={() => decide.mutate('reject')} loading={decide.isPending && decide.variables === 'reject'}><X className="h-4 w-4" /> Reject</Button>
        </div>
      )}
    </div>
  )
}

function MissedIssue({ photoId, onChange }: { photoId: string; onChange: () => void }) {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [f, setF] = useState({ category: 'no_helmet', severity: 'medium' as Severity, description: '' })
  const m = useMutation({
    mutationFn: () => post(`/photos/${photoId}/incidents`, f),
    onSuccess: () => { setOpen(false); setF({ category: 'no_helmet', severity: 'medium', description: '' }); onChange(); toast('ok', 'Issue added. It counts as a miss in the AI accuracy figures.') },
    onError: (e) => toast('error', (e as Error).message),
  })
  if (!open) return <button className="text-sm font-medium text-brand-700 hover:underline" onClick={() => setOpen(true)}>+ Add an issue the AI missed</button>
  return (
    <form className="space-y-2 rounded-lg border border-dashed border-slate-300 p-3" onSubmit={(e: FormEvent) => { e.preventDefault(); m.mutate() }}>
      <div className="text-sm font-medium text-ink">Add an issue the AI missed</div>
      <div className="grid grid-cols-2 gap-2">
        <Select value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>{Object.entries(CATEGORY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
        <Select value={f.severity} onChange={(e) => setF({ ...f, severity: e.target.value as Severity })}><option value="high">high</option><option value="medium">medium</option><option value="low">low</option></Select>
      </div>
      <Input required minLength={3} placeholder="What is wrong and where in the photo" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
      <div className="flex gap-2"><Button size="sm" loading={m.isPending}>Add issue</Button><Button size="sm" type="button" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button></div>
    </form>
  )
}

// Agent replies may contain **bold**: render it as bold, never as raw asterisks.
function Rich({ text }: { text: string }) {
  return <>{text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith('**') && part.endsWith('**') ? <b key={i} className="font-semibold text-ink">{part.slice(2, -2)}</b> : <span key={i}>{part.replace(/\*\*/g, '')}</span>)}</>
}
