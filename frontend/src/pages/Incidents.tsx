import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ShieldAlert } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import {
  CATEGORY_LABEL, get, post, type Action, type Incident, type IncidentEvent, type Member, type Paged, type Photo,
  type Site,
} from '../api'
import { useAuth } from '../auth'
import {
  Button, Card, Empty, ErrorBox, Field, Input, PageHeader, Select, SeverityBadge, Spinner, StatusBadge, Tag,
  Textarea, fmtDate, fmtDateTime, fmtLocal, useToast,
} from '../ui'
import { IncidentReview } from './Audits'

export function Incidents() {
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? 'open'
  const severity = params.get('severity') ?? ''
  const category = params.get('category') ?? ''
  const siteId = params.get('site') ?? ''
  const [search, setSearch] = useState(params.get('q') ?? '')
  const set = (k: string, v: string) => { const p = new URLSearchParams(params); if (v) p.set(k, v); else p.delete(k); setParams(p) }
  const qs = new URLSearchParams({ limit: '200', ...(status && status !== 'all' ? { status } : {}), ...(severity ? { severity } : {}), ...(category ? { category } : {}), ...(siteId ? { site_id: siteId } : {}), ...(params.get('q') ? { q: params.get('q')! } : {}) })
  const q = useQuery({ queryKey: ['incidents', qs.toString()], queryFn: () => get<Paged<Incident>>(`/incidents?${qs}`) })
  const sites = useQuery({ queryKey: ['sites'], queryFn: () => get<Site[]>('/sites') })

  return (
    <>
      <PageHeader title="Incidents" subtitle={q.data ? `${q.data.total} incident(s)` : undefined} />
      <Card className="mb-4 grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
        <Select value={status} onChange={(e) => set('status', e.target.value)}>
          <option value="open">Open</option><option value="pending">Needs review</option><option value="confirmed">Confirmed</option>
          <option value="action_assigned">Action assigned</option><option value="resolved">Resolved</option><option value="rejected">Rejected</option><option value="all">All</option>
        </Select>
        <Select value={severity} onChange={(e) => set('severity', e.target.value)}><option value="">All severities</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></Select>
        <Select value={category} onChange={(e) => set('category', e.target.value)}><option value="">All categories</option>{Object.entries(CATEGORY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
        <Select value={siteId} onChange={(e) => set('site', e.target.value)}><option value="">All sites</option>{sites.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select>
        <form onSubmit={(e: FormEvent) => { e.preventDefault(); set('q', search) }}><Input placeholder="Search reference, rule, text…" value={search} onChange={(e) => setSearch(e.target.value)} /></form>
      </Card>
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <div className="p-4"><ErrorBox error={q.error} /></div> : q.data!.items.length === 0 ? (
          <Empty icon={<ShieldAlert className="h-8 w-8" />} title="No incidents match these filters" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                <tr><th className="px-4 py-3">Ref</th><th className="px-4 py-3">Category</th><th className="px-4 py-3">Severity</th><th className="px-4 py-3">Site</th><th className="px-4 py-3">Rule</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Logged</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {q.data!.items.map((i) => (
                  <tr key={i.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3"><Link className="font-mono text-xs font-medium text-ink hover:underline" to={`/app/incidents/${i.id}`}>{i.reference}</Link></td>
                    <td className="px-4 py-3"><div className="font-medium">{CATEGORY_LABEL[i.category] ?? i.category}</div><div className="max-w-md truncate text-xs text-slate-500">{i.description}</div></td>
                    <td className="px-4 py-3"><SeverityBadge s={i.severity} /></td>
                    <td className="px-4 py-3">{i.site.name}</td>
                    <td className="px-4 py-3 font-mono text-xs">{i.rule_id}</td>
                    <td className="px-4 py-3"><StatusBadge s={i.status} /></td>
                    <td className="px-4 py-3 text-slate-500">{fmtDate(i.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  )
}

type IncidentDetailData = Incident & { events: IncidentEvent[]; actions: Action[]; photo: Photo; rule_text: string | null; audit_reference: string }

export function IncidentDetail() {
  const { id = '' } = useParams()
  const { can } = useAuth()
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery({ queryKey: ['incident', id], queryFn: () => get<IncidentDetailData>(`/incidents/${id}`) })
  const members = useQuery({ queryKey: ['members'], queryFn: () => get<Member[]>('/org/members'), enabled: can('officer') })
  const refresh = () => { qc.invalidateQueries({ queryKey: ['incident', id] }); qc.invalidateQueries({ queryKey: ['incidents'] }) }
  const [comment, setComment] = useState('')
  const [act, setAct] = useState({ description: '', assignee_id: '', due_date: '' })
  const addComment = useMutation({ mutationFn: () => post(`/incidents/${id}/comments`, { note: comment }), onSuccess: () => { setComment(''); refresh() }, onError: (e) => toast('error', (e as Error).message) })
  const addAction = useMutation({
    mutationFn: () => post(`/incidents/${id}/actions`, { description: act.description, assignee_id: act.assignee_id || null, due_date: act.due_date || null }),
    onSuccess: () => { setAct({ description: '', assignee_id: '', due_date: '' }); refresh(); toast('ok', 'Corrective action assigned') },
    onError: (e) => toast('error', (e as Error).message),
  })
  if (q.isLoading) return <Spinner />
  if (q.error || !q.data) return <ErrorBox error={q.error} />
  const i = q.data

  return (
    <>
      <PageHeader
        title={<span className="flex flex-wrap items-center gap-3">{i.reference} · {CATEGORY_LABEL[i.category] ?? i.category} <SeverityBadge s={i.severity} /> <StatusBadge s={i.status} /></span>}
        subtitle={<>{i.site.name} · audit <Link className="underline" to={`/app/audits/${i.audit_id}`}>{i.audit_reference}</Link> · photo taken {fmtLocal(i.photo.captured_at)}</>}
      />
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="space-y-6 lg:col-span-3">
          <Card className="overflow-hidden">
            <img src={`/api/photos/${i.photo_id}/image`} alt="" className="max-h-[420px] w-full bg-slate-900 object-contain" />
            <div className="p-5"><IncidentReview inc={i} onChange={refresh} /></div>
          </Card>
          <Card className="p-5">
            <h2 className="font-semibold text-ink">Rule</h2>
            <p className="mt-1 font-mono text-sm">{i.rule_id} {i.rule_title}</p>
            {i.rule_text && <p className="mt-2 text-sm text-slate-600">{i.rule_text}</p>}
            {i.rule_id.startsWith('COMPANY:') && <p className="mt-2 text-sm text-slate-600">From your company's policy library.</p>}
          </Card>
        </div>
        <div className="space-y-6 lg:col-span-2">
          <Card className="p-5">
            <h2 className="font-semibold text-ink">Corrective actions</h2>
            {i.actions.length === 0 ? <p className="mt-2 text-sm text-slate-500">None yet.</p> : (
              <ul className="mt-3 space-y-2">
                {i.actions.map((a) => (
                  <li key={a.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                    <div className="flex justify-between gap-2"><span className="font-medium">{a.description}</span><StatusBadge s={a.status} /></div>
                    <div className="mt-1 text-xs text-slate-500">{a.assignee?.name ?? 'Unassigned'} · due {fmtDate(a.due_date)}</div>
                    {a.closed_note && <div className="mt-1 text-xs text-slate-600">Closed: {a.closed_note}</div>}
                    {a.has_evidence && <a className="mt-1 block text-xs text-brand-700 underline" href={`/api/actions/${a.id}/evidence`} target="_blank" rel="noreferrer">View evidence photo</a>}
                  </li>
                ))}
              </ul>
            )}
            {can('officer') && (i.status === 'confirmed' || i.status === 'action_assigned') && (
              <form className="mt-4 space-y-3 border-t border-slate-100 pt-4" onSubmit={(e: FormEvent) => { e.preventDefault(); addAction.mutate() }}>
                <Field label="New action"><Textarea rows={2} required value={act.description} onChange={(e) => setAct({ ...act, description: e.target.value })} placeholder="e.g. Issue helmets and brief the crew" /></Field>
                <div className="grid grid-cols-2 gap-2">
                  <Select value={act.assignee_id} onChange={(e) => setAct({ ...act, assignee_id: e.target.value })}>
                    <option value="">Unassigned</option>
                    {members.data?.filter((m) => m.is_active).map((m) => <option key={m.user.id} value={m.user.id}>{m.user.name}</option>)}
                  </Select>
                  <Input type="date" value={act.due_date} onChange={(e) => setAct({ ...act, due_date: e.target.value })} />
                </div>
                <Button size="sm" loading={addAction.isPending}>Assign action</Button>
              </form>
            )}
            {i.status === 'pending' && <p className="mt-3 text-xs text-slate-500">Confirm the incident to assign corrective actions.</p>}
          </Card>
          <Card className="p-5">
            <h2 className="font-semibold text-ink">History</h2>
            <ol className="mt-3 space-y-3 border-l border-slate-200 pl-4">
              {i.events.map((e) => (
                <li key={e.id} className="text-sm">
                  <div className="font-medium capitalize text-slate-700">{e.kind.replace('_', ' ')} <span className="font-normal text-slate-400">· {e.user?.name ?? 'SiteGuard'} · {fmtDateTime(e.created_at)}</span></div>
                  {e.note && <p className="text-slate-600">{e.note}</p>}
                </li>
              ))}
            </ol>
            {can('officer') && (
              <form className="mt-4 flex gap-2" onSubmit={(e: FormEvent) => { e.preventDefault(); addComment.mutate() }}>
                <Input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Add a comment" required />
                <Button size="sm" variant="secondary" loading={addComment.isPending}>Post</Button>
              </form>
            )}
            {i.source === 'rule_check' && <p className="mt-3"><Tag>Added by the SiteGuard rule check</Tag></p>}
          </Card>
        </div>
      </div>
    </>
  )
}
