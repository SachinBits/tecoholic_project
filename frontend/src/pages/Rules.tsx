import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, FileUp, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { del, get, upload, type PolicyDoc, type Rule } from '../api'
import { useAuth } from '../auth'
import { Button, Card, Empty, ErrorBox, Field, Input, PageHeader, Spinner, StatusBadge, fmtDate, useToast } from '../ui'

export default function Rules() {
  const { can } = useAuth()
  const qc = useQueryClient()
  const toast = useToast()
  const rules = useQuery({ queryKey: ['rules'], queryFn: () => get<Rule[]>('/rules') })
  const docs = useQuery({ queryKey: ['policies'], queryFn: () => get<PolicyDoc[]>('/policies') })
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [filter, setFilter] = useState('')
  const add = useMutation({
    mutationFn: () => { const f = new FormData(); f.append('file', file!); f.append('title', title); return upload<PolicyDoc>('/policies', f) },
    onSuccess: (d) => { setFile(null); setTitle(''); qc.invalidateQueries({ queryKey: ['policies'] }); toast(d.status === 'ready' ? 'ok' : 'error', d.status === 'ready' ? 'Policy indexed. The agent can now cite it.' : `Indexing failed: ${d.error}`) },
  })
  const remove = useMutation({ mutationFn: (id: string) => del(`/policies/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['policies'] }), onError: (e) => toast('error', (e as Error).message) })
  const shown = rules.data?.filter((r) => !filter || `${r.rule_id} ${r.title} ${r.text}`.toLowerCase().includes(filter.toLowerCase()))

  return (
    <>
      <PageHeader title="Rules & policies" subtitle="What the SiteGuard agent cites when it logs an incident." />
      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="p-5 lg:col-span-2">
          <h2 className="font-semibold text-ink">Your company policies</h2>
          <p className="mt-1 text-sm text-slate-500">Upload your HSE plan, method statements or site rules (PDF, Word, Markdown or text). They are indexed in your company's private vector store in Microsoft Foundry. Other companies never see them.</p>
          {can('admin') && (
            <form className="mt-4 space-y-3" onSubmit={(e: FormEvent) => { e.preventDefault(); add.mutate() }}>
              <Field label="Document"><Input type="file" accept=".pdf,.docx,.md,.txt" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></Field>
              <Field label="Title (optional)"><Input value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
              <ErrorBox error={add.error} />
              <Button loading={add.isPending} disabled={!file}><FileUp className="h-4 w-4" /> {add.isPending ? 'Indexing in Foundry…' : 'Upload and index'}</Button>
            </form>
          )}
          <div className="mt-5">
            {docs.isLoading ? <Spinner /> : docs.data?.length === 0 ? <p className="text-sm text-slate-500">No company policies yet.</p> : (
              <ul className="divide-y divide-slate-100">
                {docs.data?.map((d) => (
                  <li key={d.id} className="flex items-center gap-3 py-3 text-sm">
                    <div className="min-w-0 flex-1"><div className="truncate font-medium">{d.title}</div><div className="text-xs text-slate-500">{d.filename} · {(d.size_bytes / 1024).toFixed(0)} KB · {fmtDate(d.created_at)}</div>{d.error && <div className="text-xs text-red-600">{d.error}</div>}</div>
                    <StatusBadge s={d.status} />
                    {can('admin') && <button onClick={() => confirm(`Remove ${d.title}?`) && remove.mutate(d.id)} className="text-slate-400 hover:text-red-600" aria-label="Delete"><Trash2 className="h-4 w-4" /></button>}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
        <Card className="lg:col-span-3">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
            <div><h2 className="font-semibold text-ink">Built-in Dubai/UAE rule library</h2><p className="text-xs text-slate-500">Paraphrased summaries. Check the official MOHRE and Dubai Municipality texts before relying on them.</p></div>
            <Input className="w-48" placeholder="Filter…" value={filter} onChange={(e) => setFilter(e.target.value)} />
          </div>
          {rules.isLoading ? <Spinner /> : rules.error ? <ErrorBox error={rules.error} /> : shown!.length === 0 ? <Empty icon={<BookOpen className="h-6 w-6" />} title="No rules match" /> : (
            <ul className="divide-y divide-slate-100">
              {shown!.map((r) => (
                <li key={r.rule_id} className="px-5 py-4">
                  <div className="text-sm"><span className="font-mono text-xs font-semibold text-brand-700">{r.rule_id}</span> <span className="font-medium text-ink">{r.title}</span></div>
                  <p className="mt-1 text-sm text-slate-600">{r.text}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  )
}
