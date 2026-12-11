import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, UserPlus } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { del, get, patch, post, type Member, type Role } from '../api'
import { useAuth } from '../auth'
import { Button, Card, ErrorBox, Field, Input, Modal, PageHeader, Select, Spinner, StatusBadge, Tag, fmtDate, fmtDateTime, useToast } from '../ui'

interface Invite { id: string; email: string; role: Role; expires_at: string; created_at: string }
interface Activity { id: string; action: string; target: string; user: { name: string } | null; created_at: string }

function CopyLink({ link, note }: { link: string; note: string }) {
  const toast = useToast()
  return (
    <div className="space-y-2">
      <p className="text-sm text-slate-600">{note}</p>
      <div className="flex gap-2">
        <Input readOnly value={link} onFocus={(e) => e.target.select()} />
        <Button variant="secondary" onClick={() => { navigator.clipboard.writeText(link); toast('ok', 'Link copied') }}><Copy className="h-4 w-4" /></Button>
      </div>
    </div>
  )
}

export function Team() {
  const { me } = useAuth()
  const qc = useQueryClient()
  const toast = useToast()
  const members = useQuery({ queryKey: ['members'], queryFn: () => get<Member[]>('/org/members') })
  const invites = useQuery({ queryKey: ['invites'], queryFn: () => get<Invite[]>('/org/invites') })
  const [inviting, setInviting] = useState(false)
  const [form, setForm] = useState({ email: '', role: 'officer' as Role })
  const [link, setLink] = useState<{ link: string; note: string } | null>(null)
  const invite = useMutation({
    mutationFn: () => post<{ link: string }>('/org/invites', form),
    onSuccess: (r) => { setLink({ link: r.link, note: `Send this link to ${form.email}. It works once and expires in 7 days.` }); setForm({ email: '', role: 'officer' }); qc.invalidateQueries({ queryKey: ['invites'] }) },
  })
  const update = useMutation({ mutationFn: ({ id, body }: { id: string; body: object }) => patch(`/org/members/${id}`, body), onSuccess: () => qc.invalidateQueries({ queryKey: ['members'] }), onError: (e) => toast('error', (e as Error).message) })
  const reset = useMutation({ mutationFn: (m: Member) => post<{ link: string }>(`/org/members/${m.id}/reset-link`), onSuccess: (r, m) => setLink({ link: r.link, note: `Password reset link for ${m.user.email}. It works once and expires in 24 hours.` }), onError: (e) => toast('error', (e as Error).message) })
  const revoke = useMutation({ mutationFn: (id: string) => del(`/org/invites/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['invites'] }) })

  return (
    <>
      <PageHeader title="Team" subtitle="Owners and admins manage the team. Officers run audits. Viewers can only read." actions={<Button onClick={() => { setInviting(true); setLink(null) }}><UserPlus className="h-4 w-4" /> Invite</Button>} />
      <Card>
        {members.isLoading ? <Spinner /> : (
          <table className="w-full text-sm">
            <thead className="border-b border-slate-200 text-left text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Member</th><th className="px-5 py-3">Role</th><th className="px-5 py-3">Last sign-in</th><th className="px-5 py-3">Status</th><th /></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {members.data?.map((m) => (
                <tr key={m.id}>
                  <td className="px-5 py-3"><div className="font-medium">{m.user.name} {m.user.id === me.user.id && <Tag>you</Tag>}</div><div className="text-xs text-slate-500">{m.user.email}</div></td>
                  <td className="px-5 py-3">
                    <Select className="w-32 py-1" value={m.role} disabled={m.user.id === me.user.id || (m.role === 'owner' && me.role !== 'owner')} onChange={(e) => update.mutate({ id: m.id, body: { role: e.target.value } })}>
                      {(['viewer', 'officer', 'admin', ...(me.role === 'owner' ? ['owner'] : [])] as Role[]).concat(m.role === 'owner' && me.role !== 'owner' ? ['owner'] : []).map((r) => <option key={r} value={r}>{r}</option>)}
                    </Select>
                  </td>
                  <td className="px-5 py-3 text-slate-500">{fmtDateTime(m.last_login_at)}</td>
                  <td className="px-5 py-3"><StatusBadge s={m.is_active ? 'approved' : 'rejected'} /></td>
                  <td className="space-x-2 px-5 py-3 text-right">
                    {m.user.id !== me.user.id && <>
                      <Button size="sm" variant="ghost" onClick={() => reset.mutate(m)}>Reset link</Button>
                      <Button size="sm" variant="ghost" onClick={() => update.mutate({ id: m.id, body: { is_active: !m.is_active } })}>{m.is_active ? 'Deactivate' : 'Reactivate'}</Button>
                    </>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      {invites.data && invites.data.length > 0 && (
        <Card className="mt-6">
          <div className="border-b border-slate-100 px-5 py-4 font-semibold text-ink">Pending invites</div>
          <ul className="divide-y divide-slate-100">
            {invites.data.map((i) => (
              <li key={i.id} className="flex items-center justify-between px-5 py-3 text-sm">
                <span>{i.email} · <span className="capitalize">{i.role}</span> <span className="text-slate-500">· expires {fmtDate(i.expires_at)}</span></span>
                <Button size="sm" variant="ghost" onClick={() => revoke.mutate(i.id)}>Revoke</Button>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {link && !inviting && <Modal open onClose={() => setLink(null)} title="Share this link"><CopyLink {...link} /></Modal>}
      <Modal open={inviting} onClose={() => { setInviting(false); setLink(null) }} title="Invite a team member">
        {link ? <CopyLink {...link} /> : (
          <form className="space-y-4" onSubmit={(e: FormEvent) => { e.preventDefault(); invite.mutate() }}>
            <Field label="Email"><Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label="Role">
              <Select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
                <option value="officer">Officer: runs audits, reviews incidents, approves reports</option>
                <option value="viewer">Viewer: read only</option>
                <option value="admin">Admin: officer + team, policies and settings</option>
                {me.role === 'owner' && <option value="owner">Owner: full control</option>}
              </Select>
            </Field>
            <ErrorBox error={invite.error} />
            <div className="flex justify-end"><Button loading={invite.isPending}>Create invite link</Button></div>
          </form>
        )}
      </Modal>
    </>
  )
}

export function Settings() {
  const { me, refresh } = useAuth()
  const toast = useToast()
  const [f, setF] = useState({ name: me.org.name, timezone: me.org.timezone })
  const activity = useQuery({ queryKey: ['activity'], queryFn: () => get<Activity[]>('/org/activity?limit=100') })
  const save = useMutation({ mutationFn: () => patch('/org', f), onSuccess: () => { refresh(); toast('ok', 'Saved') } })
  return (
    <>
      <PageHeader title="Company settings" />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <form className="space-y-4" onSubmit={(e: FormEvent) => { e.preventDefault(); save.mutate() }}>
            <Field label="Company name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <Field label="Default time zone"><Input value={f.timezone} onChange={(e) => setF({ ...f, timezone: e.target.value })} /></Field>
            <ErrorBox error={save.error} />
            <Button loading={save.isPending}>Save</Button>
          </form>
          <div className="mt-6 rounded-lg bg-slate-50 p-4 text-sm">
            <div className="font-medium text-ink">Plan: {me.org.plan}</div>
            <div className="mt-1 text-slate-600">{me.usage.photos_used} of {me.usage.photo_quota} photos used in {me.usage.month}. The quota resets on the 1st of each month.</div>
          </div>
        </Card>
        <Card>
          <div className="border-b border-slate-100 px-5 py-4 font-semibold text-ink">Activity log</div>
          {activity.isLoading ? <Spinner /> : (
            <ul className="max-h-[480px] divide-y divide-slate-100 overflow-y-auto">
              {activity.data?.map((a) => (
                <li key={a.id} className="px-5 py-2.5 text-sm"><span className="font-mono text-xs text-slate-500">{a.action}</span> {a.target} <span className="text-xs text-slate-400">· {a.user?.name ?? 'system'} · {fmtDateTime(a.created_at)}</span></li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  )
}

export function Account() {
  const { me } = useAuth()
  const toast = useToast()
  const [pw, setPw] = useState({ current_password: '', new_password: '' })
  const m = useMutation({ mutationFn: () => post('/auth/change-password', pw), onSuccess: () => { setPw({ current_password: '', new_password: '' }); toast('ok', 'Password changed. Other sessions were signed out.') } })
  useEffect(() => { document.title = 'Account · SiteGuard' }, [])
  return (
    <>
      <PageHeader title="Your account" subtitle={`${me.user.name} · ${me.user.email}`} />
      <Card className="max-w-lg p-5">
        <h2 className="mb-4 font-semibold text-ink">Change password</h2>
        <form className="space-y-4" onSubmit={(e: FormEvent) => { e.preventDefault(); m.mutate() }}>
          <Field label="Current password"><Input type="password" required value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} autoComplete="current-password" /></Field>
          <Field label="New password" hint="At least 10 characters, mixing letters with numbers or symbols."><Input type="password" required value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} autoComplete="new-password" /></Field>
          <ErrorBox error={m.error} />
          <Button loading={m.isPending}>Change password</Button>
        </form>
      </Card>
    </>
  )
}
