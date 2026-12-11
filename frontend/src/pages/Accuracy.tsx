import { useQuery } from '@tanstack/react-query'
import { Gauge } from 'lucide-react'
import { CATEGORY_LABEL, get, type Accuracy as A, type PR } from '../api'
import { Card, Empty, ErrorBox, PageHeader, Spinner, fmtDateTime } from '../ui'

const pct = (v: number | null | undefined) => (v == null ? '—' : `${Math.round(v * 100)}%`)

function Big({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <Card className="p-5">
      <div className="text-sm text-slate-500">{label}</div>
      <div className="mt-2 text-4xl font-semibold text-ink">{value}</div>
      <div className="mt-1 text-xs text-slate-500">{hint}</div>
    </Card>
  )
}

function PRRow({ name, m }: { name: string; m: PR }) {
  return (
    <tr>
      <td className="px-5 py-3 font-medium">{name}</td>
      <td className="px-5 py-3">{pct(m.precision)}</td>
      <td className="px-5 py-3">{pct(m.recall)}</td>
      <td className="px-5 py-3">{pct(m.f1)}</td>
      <td className="px-5 py-3 text-slate-500">{m.tp} / {m.fp} / {m.fn}{m.pending ? ` · ${m.pending} pending` : ''}</td>
    </tr>
  )
}

export default function Accuracy() {
  const q = useQuery({ queryKey: ['accuracy'], queryFn: () => get<A>('/accuracy') })
  if (q.isLoading) return <Spinner />
  if (q.error || !q.data) return <ErrorBox error={q.error} />
  const { live, benchmark } = q.data
  const b = benchmark[0]
  const cats = Object.entries(live.by_category)

  return (
    <>
      <PageHeader title="AI accuracy" subtitle="Measured, not claimed: how often SiteGuard's AI is right, on a labelled benchmark and on your own reviewed audits." />

      <h2 className="mb-3 font-semibold text-ink">Benchmark on hand-labelled photos</h2>
      {!b ? (
        <Card className="mb-8"><Empty icon={<Gauge className="h-8 w-8" />} title="No benchmark run yet">Run <code className="rounded bg-slate-100 px-1">uv run python eval/run_eval.py</code> on the labelled photo set (data/eval). The results appear here.</Empty></Card>
      ) : (
        <div className="mb-8 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Big label="Missing helmet · precision" value={pct(b.metrics.helmet?.precision)} hint="flagged photos that really had a bare head" />
            <Big label="Missing helmet · recall" value={pct(b.metrics.helmet?.recall)} hint="bare-head photos that were caught" />
            <Big label="Missing vest · precision" value={pct(b.metrics.vest?.precision)} hint="flagged photos that really lacked a vest" />
            <Big label="Missing vest · recall" value={pct(b.metrics.vest?.recall)} hint="no-vest photos that were caught" />
          </div>
          <Card className="p-5 text-sm text-slate-600">
            <b className="text-ink">{b.n_images} photos</b> · model <code>{b.model}</code> · {b.dataset} · run {fmtDateTime(b.created_at)}
            {b.metrics.latency_mean_s != null && <> · {b.metrics.latency_mean_s}s per photo on average</>}
            {b.metrics.workers_count_mae != null && <> · worker-count error {b.metrics.workers_count_mae}</>}
            {b.metrics.time_baseline && Object.keys(b.metrics.time_baseline).length > 0 && (
              <table className="mt-4 w-full max-w-xl text-sm">
                <thead className="text-left text-xs uppercase text-slate-500"><tr><th className="py-1">Method</th><th>Sites</th><th>Minutes / audit</th><th>Minutes / report</th></tr></thead>
                <tbody>{Object.entries(b.metrics.time_baseline).map(([m, t]) => (
                  <tr key={m}><td className="py-1 capitalize">{m.replace('_', ' ')}</td><td>{t.sites}</td><td>{t.minutes_audit}</td><td>{t.minutes_report}</td></tr>
                ))}</tbody>
              </table>
            )}
          </Card>
        </div>
      )}

      <h2 className="mb-3 font-semibold text-ink">Live: your officers' reviews (last {live.days} days)</h2>
      <div className="mb-4 grid gap-4 sm:grid-cols-3">
        <Big label="Precision" value={pct(live.overall.precision)} hint="AI findings your officers confirmed" />
        <Big label="Recall" value={pct(live.overall.recall)} hint="issues the AI caught vs issues officers had to add" />
        <Big label="Reviewed findings" value={String(live.overall.tp + live.overall.fp + live.overall.fn)} hint={`${live.overall.pending ?? 0} still waiting for review`} />
      </div>
      <Card>
        {cats.length === 0 ? <Empty title="No reviewed findings yet">Confirm or reject AI findings, and use "Add an issue the AI missed" on a photo, to measure accuracy on your own sites.</Empty> : (
          <table className="w-full text-sm">
            <thead className="border-b border-slate-200 text-left text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Category</th><th className="px-5 py-3">Precision</th><th className="px-5 py-3">Recall</th><th className="px-5 py-3">F1</th><th className="px-5 py-3">Confirmed / rejected / missed</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {cats.map(([k, m]) => <PRRow key={k} name={CATEGORY_LABEL[k] ?? k} m={m} />)}
              <PRRow name="All categories" m={live.overall} />
            </tbody>
          </table>
        )}
      </Card>
      <p className="mt-3 text-xs text-slate-500">Confirmed = true positive · Rejected = false positive · Added by an officer = missed by the AI (false negative). Recall only counts issues your officers saw and recorded, so treat it as an upper bound.</p>
    </>
  )
}
