import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { Wrench } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { CATEGORY_LABEL, get, upload, type Action } from '../api'
import { useAuth } from '../auth'
import { Button, Card, Empty, ErrorBox, Field, Input, Modal, PageHeader, SeverityBadge, Spinner, StatusBadge, Textarea, fmtDate, useToast } from '../ui'

export function Actions() {
  const { can } = useAuth()
  const [mine, setMine] = useState(false)
  const [status, setStatus] = useState<'open' | 'done' | 'all'>('open')
  const q = useQuery({ queryKey: ['actions', mine, status], queryFn: () => get<Action[]>(`/actions?mine=${mine}&status=${status}`) })
  const [closing, setClosing] = useState<Action | null>(null)
  return (
    <>
      <PageHeader title="Corrective actions" subtitle="Assigned from confirmed incidents. Close them with a note and an evidence photo." />
      <div className="mb-4 flex flex-wrap gap-2">
        {(['open', 'done', 'all'] as const).map((s) => (
          <button key={s} onClick={() => setStatus(s)} className={clsx('rounded-full px-3 py-1 text-sm capitalize', status === s ? 'bg-ink text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200')}>{s}</button>
        ))}
        <label className="ml-2 flex items-center gap-2 text-sm text-slate-600"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> Assigned to me</label>
      </div>
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <div className="p-4"><ErrorBox error={q.error} /></div> : q.data!.length === 0 ? (
          <Empty icon={<Wrench className="h-8 w-8" />} title="No corrective actions here" />
        ) : (
          <ul className="divide-y divide-slate-100">
            {q.data!.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
                <div className="min-w-0 flex-1">
                  <div className="font-medium text-ink">{a.description}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                    <Link to={`/app/incidents/${a.incident_id}`} className="font-mono hover:underline">{a.incident?.reference}</Link>
                    <span>{CATEGORY_LABEL[a.incident?.category ?? ''] ?? a.incident?.category}</span>
                    {a.incident && <SeverityBadge s={a.incident.severity} />}
                    <span>· {a.incident?.site}</span>
                    <span>· {a.assignee?.name ?? 'Unassigned'}</span>
                  </div>
                </div>
                <div className={clsx('text-sm', a.overdue ? 'font-semibold text-red-600' : 'text-slate-500')}>{a.due_date ? `Due ${fmtDate(a.due_date)}` : 'No due date'}{a.overdue && ' · overdue'}</div>
                <StatusBadge s={a.status} />
                {a.status === 'open' && can('officer') && <Button size="sm" variant="secondary" onClick={() => setClosing(a)}>Close</Button>}
              </li>
            ))}
          </ul>
        )}
      </Card>
      {closing && <CloseAction action={closing} onClose={() => setClosing(null)} />}
    </>
  )
}

function CloseAction({ action, onClose }: { action: Action; onClose: () => void }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [note, setNote] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const m = useMutation({
    mutationFn: () => {
      const f = new FormData()
      f.append('note', note)
      if (file) f.append('evidence', file)
      return upload(`/actions/${action.id}/close`, f)
    },
    onSuccess: () => { qc.invalidateQueries(); toast('ok', 'Action closed'); onClose() },
  })
  return (
    <Modal open onClose={onClose} title="Close corrective action">
      <form className="space-y-4" onSubmit={(e: FormEvent) => { e.preventDefault(); m.mutate() }}>
        <p className="text-sm text-slate-600">{action.description}</p>
        <Field label="What was done"><Textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} required /></Field>
        <Field label="Evidence photo (optional)" hint="Faces are blurred before the photo is stored."><Input type="file" accept="image/*" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></Field>
        <ErrorBox error={m.error} />
        <div className="flex justify-end gap-2"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={m.isPending}>Close action</Button></div>
      </form>
    </Modal>
  )
}
