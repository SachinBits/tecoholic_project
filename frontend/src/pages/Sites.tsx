import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Building2, Pencil, Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { get, patch, post, type Audit, type Incident, type Paged, type Site } from '../api'
import { useAuth } from '../auth'
import { Button, Card, Empty, ErrorBox, Field, Input, Modal, PageHeader, Spinner, StatusBadge, SeverityBadge, fmtDate, useToast } from '../ui'

const TZ = ['Asia/Dubai', 'Asia/Riyadh', 'Asia/Qatar', 'Asia/Kolkata', 'Europe/London', 'UTC']

function SiteForm({ site, onClose }: { site?: Site; onClose: () => void }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [f, setF] = useState({ name: site?.name ?? '', location: site?.location ?? '', contractor: site?.contractor ?? '', timezone: site?.timezone ?? 'Asia/Dubai' })
  const m = useMutation({
    mutationFn: () => (site ? patch(`/sites/${site.id}`, f) : post('/sites', f)),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sites'] }); qc.invalidateQueries({ queryKey: ['site'] }); toast('ok', site ? 'Site updated' : 'Site added'); onClose() },
  })
  return (
    <Modal open onClose={onClose} title={site ? 'Edit site' : 'Add site'}>
      <form className="space-y-4" onSubmit={(e: FormEvent) => { e.preventDefault(); m.mutate() }}>
        <Field label="Site name"><Input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="e.g. Marina Tower B" /></Field>
        <Field label="Location"><Input value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} placeholder="e.g. Plot 392-118, Dubai Marina" /></Field>
        <Field label="Main contractor / subcontractor"><Input value={f.contractor} onChange={(e) => setF({ ...f, contractor: e.target.value })} /></Field>
        <Field label="Time zone" hint="Photo capture times are read in this time zone for the midday-break rule.">
          <select className="block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" value={f.timezone} onChange={(e) => setF({ ...f, timezone: e.target.value })}>{TZ.map((t) => <option key={t}>{t}</option>)}</select>
        </Field>
        <ErrorBox error={m.error} />
        <div className="flex justify-end gap-2"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={m.isPending}>Save</Button></div>
      </form>
    </Modal>
  )
}

export function Sites() {
  const { can } = useAuth()
  const [archived, setArchived] = useState(false)
  const q = useQuery({ queryKey: ['sites', archived], queryFn: () => get<Site[]>(`/sites?include_inactive=${archived}`) })
  const [adding, setAdding] = useState(false)
  return (
    <>
      <PageHeader title="Sites" subtitle="The construction sites your team audits." actions={can('officer') && <Button onClick={() => setAdding(true)}><Plus className="h-4 w-4" /> Add site</Button>} />
      <label className="mb-4 flex items-center gap-2 text-sm text-slate-600"><input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} /> Show archived sites</label>
      {q.isLoading ? <Spinner /> : q.error ? <ErrorBox error={q.error} /> : q.data!.length === 0 ? (
        <Card><Empty icon={<Building2 className="h-8 w-8" />} title="No sites yet">Add the sites you audit. Each audit belongs to one site.</Empty></Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {q.data!.map((s) => (
            <Link key={s.id} to={`/app/sites/${s.id}`}>
              <Card className="h-full p-5 transition hover:shadow">
                <div className="flex items-start justify-between"><h3 className="font-semibold text-ink">{s.name}</h3>{!s.is_active && <StatusBadge s="rejected" />}</div>
                <p className="mt-1 text-sm text-slate-500">{s.location || 'No location'}</p>
                <div className="mt-4 flex gap-4 text-sm"><span><b>{s.audits}</b> audits</span><span className={s.open_incidents ? 'text-red-600' : ''}><b>{s.open_incidents}</b> open incidents</span></div>
              </Card>
            </Link>
          ))}
        </div>
      )}
      {adding && <SiteForm onClose={() => setAdding(false)} />}
    </>
  )
}

export function SiteDetail() {
  const { id = '' } = useParams()
  const { can } = useAuth()
  const qc = useQueryClient()
  const site = useQuery({ queryKey: ['site', id], queryFn: () => get<Site>(`/sites/${id}`) })
  const audits = useQuery({ queryKey: ['audits', 'site', id], queryFn: () => get<Paged<Audit>>(`/audits?site_id=${id}&limit=50`) })
  const incs = useQuery({ queryKey: ['incidents', 'site', id], queryFn: () => get<Paged<Incident>>(`/incidents?site_id=${id}&status=open&limit=50`) })
  const [editing, setEditing] = useState(false)
  const archive = useMutation({ mutationFn: (active: boolean) => patch(`/sites/${id}`, { is_active: active }), onSuccess: () => qc.invalidateQueries() })
  if (site.isLoading) return <Spinner />
  if (site.error || !site.data) return <ErrorBox error={site.error} />
  const s = site.data
  return (
    <>
      <PageHeader title={s.name} subtitle={[s.location, s.contractor, s.timezone].filter(Boolean).join(' · ')}
        actions={can('officer') && <>
          <Button variant="secondary" onClick={() => setEditing(true)}><Pencil className="h-4 w-4" /> Edit</Button>
          <Button variant="ghost" onClick={() => archive.mutate(!s.is_active)}>{s.is_active ? 'Archive' : 'Restore'}</Button>
        </>} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="border-b border-slate-100 px-5 py-4 font-semibold text-ink">Audits</div>
          {audits.data?.items.length === 0 ? <Empty title="No audits for this site" /> : (
            <ul className="divide-y divide-slate-100">{audits.data?.items.map((a) => (
              <li key={a.id}><Link to={`/app/audits/${a.id}`} className="flex justify-between px-5 py-3 hover:bg-slate-50"><span className="text-sm"><b>{a.reference}</b> · {a.title} <span className="text-slate-500">· {fmtDate(a.created_at)}</span></span><StatusBadge s={a.status} /></Link></li>
            ))}</ul>
          )}
        </Card>
        <Card>
          <div className="border-b border-slate-100 px-5 py-4 font-semibold text-ink">Open incidents</div>
          {incs.data?.items.length === 0 ? <Empty title="No open incidents" /> : (
            <ul className="divide-y divide-slate-100">{incs.data?.items.map((i) => (
              <li key={i.id}><Link to={`/app/incidents/${i.id}`} className="flex items-center justify-between gap-3 px-5 py-3 hover:bg-slate-50"><span className="truncate text-sm"><b className="font-mono text-xs">{i.reference}</b> {i.description}</span><SeverityBadge s={i.severity} /></Link></li>
            ))}</ul>
          )}
        </Card>
      </div>
      {editing && <SiteForm site={s} onClose={() => setEditing(false)} />}
    </>
  )
}
