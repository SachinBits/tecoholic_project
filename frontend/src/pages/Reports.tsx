import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, FileText, Plus, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { get, patch, post, type Report, type ReportContent, type Severity } from '../api'
import { useAuth } from '../auth'
import { Button, Card, Empty, ErrorBox, Field, Input, PageHeader, Select, SeverityBadge, Spinner, StatusBadge, Textarea, fmtDate, fmtDateTime, useToast } from '../ui'

export function Reports() {
  const q = useQuery({ queryKey: ['reports'], queryFn: () => get<Report[]>('/reports') })
  return (
    <>
      <PageHeader title="Reports" subtitle="Drafted by the SiteGuard report-writer agent, approved by your officers." />
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <div className="p-4"><ErrorBox error={q.error} /></div> : q.data!.length === 0 ? (
          <Empty icon={<FileText className="h-8 w-8" />} title="No reports yet">Open an audit, review its incidents and click "Draft report".</Empty>
        ) : (
          <table className="w-full text-sm">
            <thead className="border-b border-slate-200 text-left text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Report</th><th className="px-5 py-3">Site</th><th className="px-5 py-3">Risk</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Date</th><th /></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {q.data!.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <td className="px-5 py-3"><Link to={`/app/reports/${r.id}`} className="font-medium text-ink hover:underline">{r.reference}</Link><div className="text-xs text-slate-500">{r.audit?.reference} · {r.audit?.title}</div></td>
                  <td className="px-5 py-3">{r.audit?.site.name}</td>
                  <td className="px-5 py-3"><SeverityBadge s={r.content.overall_risk} /></td>
                  <td className="px-5 py-3"><StatusBadge s={r.status} /></td>
                  <td className="px-5 py-3 text-slate-500">{fmtDate(r.approved_at ?? r.created_at)}</td>
                  <td className="px-5 py-3 text-right">{r.has_pdf && <a href={`/api/reports/${r.id}/pdf`} className="inline-flex items-center gap-1 text-brand-700"><Download className="h-4 w-4" /> PDF</a>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  )
}

export function ReportDetail() {
  const { id = '' } = useParams()
  const { can } = useAuth()
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery({ queryKey: ['report', id], queryFn: () => get<Report>(`/reports/${id}`) })
  const [c, setC] = useState<ReportContent | null>(null)
  useEffect(() => { if (q.data) setC(q.data.content) }, [q.data])
  const save = useMutation({
    mutationFn: () => patch<Report>(`/reports/${id}`, { content: c }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['report', id] }); toast('ok', 'Draft saved') },
    onError: (e) => toast('error', (e as Error).message),
  })
  const approve = useMutation({
    mutationFn: async () => { await patch(`/reports/${id}`, { content: c }); return post<Report>(`/reports/${id}/approve`) },
    onSuccess: () => { qc.invalidateQueries(); toast('ok', 'Report approved and PDF created') },
    onError: (e) => toast('error', (e as Error).message),
  })
  if (q.isLoading || !c) return q.error ? <ErrorBox error={q.error} /> : <Spinner />
  const r = q.data!
  const editable = r.status === 'draft' && can('officer')
  const setList = (k: 'key_findings' | 'positive_observations', v: string) => setC({ ...c, [k]: v.split('\n').map((x) => x.trim()).filter(Boolean) })

  return (
    <>
      <PageHeader
        title={<span className="flex items-center gap-3">{r.reference} <StatusBadge s={r.status} /></span>}
        subtitle={<>Audit <Link className="underline" to={`/app/audits/${r.audit_id}`}>{r.audit?.reference}</Link> · {r.audit?.site.name}{r.approved_at && ` · approved ${fmtDateTime(r.approved_at)}`}</>}
        actions={<>
          {r.has_pdf && <a href={`/api/reports/${r.id}/pdf`}><Button variant="secondary"><Download className="h-4 w-4" /> Download PDF</Button></a>}
          {editable && <Button variant="secondary" onClick={() => save.mutate()} loading={save.isPending}>Save draft</Button>}
          {editable && <Button onClick={() => confirm('Approve this report? It cannot be edited afterwards.') && approve.mutate()} loading={approve.isPending}>Approve and create PDF</Button>}
        </>}
      />
      {editable && <div className="mb-4 rounded-lg bg-brand-50 px-4 py-3 text-sm text-slate-700">This draft was written by the SiteGuard report-writer agent from the incidents you confirmed. Check and edit it before approving.</div>}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="space-y-5 p-6 lg:col-span-2">
          <Field label="Executive summary">
            {editable ? <Textarea rows={5} value={c.executive_summary} onChange={(e) => setC({ ...c, executive_summary: e.target.value })} /> : <p className="text-sm text-slate-700">{c.executive_summary}</p>}
          </Field>
          <Field label={editable ? 'Key findings (one per line)' : 'Key findings'}>
            {editable ? <Textarea rows={5} value={c.key_findings.join('\n')} onChange={(e) => setList('key_findings', e.target.value)} /> : <ul className="list-inside list-disc text-sm text-slate-700">{c.key_findings.map((f) => <li key={f}>{f}</li>)}</ul>}
          </Field>
          <div>
            <div className="mb-1 text-sm font-medium text-slate-700">Corrective actions</div>
            <div className="space-y-2">
              {c.corrective_actions.map((a, n) => (
                <div key={n} className="grid gap-2 sm:grid-cols-[1fr_10rem_8rem_auto]">
                  {editable ? <>
                    <Input value={a.action} onChange={(e) => setC({ ...c, corrective_actions: c.corrective_actions.map((x, j) => (j === n ? { ...x, action: e.target.value } : x)) })} />
                    <Input value={a.owner} onChange={(e) => setC({ ...c, corrective_actions: c.corrective_actions.map((x, j) => (j === n ? { ...x, owner: e.target.value } : x)) })} placeholder="Owner" />
                    <Input value={a.timing} onChange={(e) => setC({ ...c, corrective_actions: c.corrective_actions.map((x, j) => (j === n ? { ...x, timing: e.target.value } : x)) })} placeholder="Timing" />
                    <button className="text-slate-400 hover:text-red-600" onClick={() => setC({ ...c, corrective_actions: c.corrective_actions.filter((_, j) => j !== n) })} aria-label="Remove"><Trash2 className="h-4 w-4" /></button>
                  </> : <p className="text-sm text-slate-700 sm:col-span-4">{n + 1}. {a.action} <span className="text-slate-500">({a.owner}, {a.timing})</span></p>}
                </div>
              ))}
              {editable && <Button size="sm" variant="ghost" onClick={() => setC({ ...c, corrective_actions: [...c.corrective_actions, { action: '', owner: 'Site supervisor', timing: 'Today' }] })}><Plus className="h-4 w-4" /> Add action</Button>}
            </div>
          </div>
          <Field label={editable ? 'Positive observations (one per line)' : 'Positive observations'}>
            {editable ? <Textarea rows={3} value={c.positive_observations.join('\n')} onChange={(e) => setList('positive_observations', e.target.value)} /> : <ul className="list-inside list-disc text-sm text-slate-700">{c.positive_observations.map((f) => <li key={f}>{f}</li>)}</ul>}
          </Field>
          <Field label="Officer notes">
            {editable ? <Textarea rows={3} value={c.officer_notes ?? ''} onChange={(e) => setC({ ...c, officer_notes: e.target.value })} /> : <p className="text-sm text-slate-700">{c.officer_notes || '—'}</p>}
          </Field>
        </Card>
        <Card className="h-fit space-y-4 p-6">
          <Field label="Overall risk">
            {editable ? <Select value={c.overall_risk} onChange={(e) => setC({ ...c, overall_risk: e.target.value as Severity })}><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></Select> : <SeverityBadge s={c.overall_risk} />}
          </Field>
          <p className="text-xs text-slate-500">The PDF lists every confirmed incident with its rule, and includes up to six blurred photos. Rejected AI findings never appear in a report.</p>
        </Card>
      </div>
    </>
  )
}
