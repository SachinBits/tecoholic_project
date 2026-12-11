import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ClipboardCheck, Clock, Plus, ShieldAlert, Target } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { CATEGORY_LABEL, get, type Dashboard as D } from '../api'
import { useAuth } from '../auth'
import { Card, Empty, ErrorBox, PageHeader, Spinner, StatusBadge, fmtDate } from '../ui'

function Stat({ label, value, icon, tone, to }: { label: string; value: ReactNode; icon: ReactNode; tone: string; to?: string }) {
  const body = (
    <Card className="p-5 transition hover:shadow">
      <div className="flex items-center justify-between">
        <span className="text-sm text-slate-500">{label}</span>
        <span className={`rounded-lg p-2 ${tone}`}>{icon}</span>
      </div>
      <div className="mt-3 text-3xl font-semibold text-ink">{value}</div>
    </Card>
  )
  return to ? <Link to={to}>{body}</Link> : body
}

export default function Dashboard() {
  const { me, can } = useAuth()
  const q = useQuery({ queryKey: ['dashboard'], queryFn: () => get<D>('/dashboard') })
  if (q.isLoading) return <Spinner />
  if (q.error || !q.data) return <ErrorBox error={q.error} />
  const d = q.data
  const openTotal = d.open_by_severity.high + d.open_by_severity.medium + d.open_by_severity.low
  const cats = Object.entries(d.by_category).map(([k, v]) => ({ name: CATEGORY_LABEL[k] ?? k, count: v }))
  const isNew = d.recent_audits.length === 0

  return (
    <>
      <PageHeader
        title={`Good day, ${me.user.name.split(' ')[0]}`}
        subtitle={`${me.org.name} · last 30 days`}
        actions={can('officer') && <Link to="/app/audits?new=1" className="inline-flex items-center gap-2 rounded-lg bg-ink px-4 py-2 text-sm font-medium text-white hover:bg-slate-700"><Plus className="h-4 w-4" /> New audit</Link>}
      />
      {isNew && (
        <Card className="mb-6 border-brand-100 bg-brand-50 p-5">
          <h2 className="font-semibold text-ink">Get started in three steps</h2>
          <ol className="mt-2 list-inside list-decimal space-y-1 text-sm text-slate-700">
            <li><Link className="font-medium underline" to="/app/sites">Add your first site</Link></li>
            <li><Link className="font-medium underline" to="/app/audits?new=1">Start an audit</Link> and upload photos from your walk-around</li>
            {can('admin') && <li><Link className="font-medium underline" to="/app/team">Invite your HSE team</Link> and <Link className="font-medium underline" to="/app/rules">upload your company policies</Link></li>}
          </ol>
        </Card>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Needs your review" value={d.pending_review} icon={<ClipboardCheck className="h-5 w-5" />} tone="bg-amber-50 text-amber-600" to="/app/incidents?status=pending" />
        <Stat label="Open incidents" value={<span>{openTotal} <span className="text-base font-normal text-red-600">({d.open_by_severity.high} high)</span></span>} icon={<ShieldAlert className="h-5 w-5" />} tone="bg-red-50 text-red-600" to="/app/incidents?status=open" />
        <Stat label="Overdue actions" value={<span>{d.overdue_actions} <span className="text-base font-normal text-slate-500">of {d.open_actions} open</span></span>} icon={<Clock className="h-5 w-5" />} tone="bg-violet-50 text-violet-600" to="/app/actions" />
        <Stat label="AI precision (officer-confirmed)" value={d.ai_precision == null ? '—' : `${Math.round(d.ai_precision * 100)}%`} icon={<Target className="h-5 w-5" />} tone="bg-emerald-50 text-emerald-600" to="/app/accuracy" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <h2 className="font-semibold text-ink">Incidents per day</h2>
          <div className="mt-4 h-64">
            <ResponsiveContainer>
              <BarChart data={d.trend}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="date" tickFormatter={(v: string) => v.slice(5)} tick={{ fontSize: 11 }} interval={4} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} width={28} />
                <Tooltip />
                <Bar dataKey="incidents" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-ink">By category</h2>
          {cats.length === 0 ? <Empty title="No incidents yet" /> : (
            <ul className="mt-4 space-y-3">
              {cats.sort((a, b) => b.count - a.count).map((c) => (
                <li key={c.name}>
                  <div className="flex justify-between text-sm"><span>{c.name}</span><span className="font-medium">{c.count}</span></div>
                  <div className="mt-1 h-2 rounded bg-slate-100"><div className="h-2 rounded bg-ink" style={{ width: `${(c.count / Math.max(...cats.map((x) => x.count))) * 100}%` }} /></div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
            <h2 className="font-semibold text-ink">Recent audits</h2>
            <Link to="/app/audits" className="text-sm text-brand-700">View all</Link>
          </div>
          {d.recent_audits.length === 0 ? <Empty title="No audits yet" /> : (
            <ul className="divide-y divide-slate-100">
              {d.recent_audits.map((a) => (
                <li key={a.id}>
                  <Link to={`/app/audits/${a.id}`} className="flex items-center justify-between px-5 py-3 hover:bg-slate-50">
                    <div>
                      <div className="text-sm font-medium text-ink">{a.reference} · {a.site.name}</div>
                      <div className="text-xs text-slate-500">{a.title} · {fmtDate(a.created_at)}</div>
                    </div>
                    <StatusBadge s={a.status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <div className="border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-ink">Sites with most open incidents</h2></div>
          {d.by_site.length === 0 ? <Empty icon={<AlertTriangle className="h-6 w-6" />} title="No open incidents" /> : (
            <ul className="divide-y divide-slate-100">
              {d.by_site.map((s) => (
                <li key={s.site} className="flex justify-between px-5 py-3 text-sm"><span>{s.site}</span><span className="font-medium">{s.open}</span></li>
              ))}
            </ul>
          )}
          <div className="border-t border-slate-100 px-5 py-3 text-xs text-slate-500">
            {d.photos_analysed} photos analysed in the last 30 days · {d.usage.photos_left} of {d.usage.photo_quota} left this month
          </div>
        </Card>
      </div>
    </>
  )
}
