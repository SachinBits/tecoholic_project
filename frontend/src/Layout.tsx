import { useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import {
  BookOpen, Building2, ClipboardCheck, Gauge, FileText, HardHat, LayoutDashboard, LogOut, Menu,
  Settings, ShieldAlert, Users, Wrench,
} from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { post, type Me } from './api'
import { useAuth } from './auth'
import { useToast } from './ui'

type NavItem = { to: string; label: string; icon: typeof LayoutDashboard; end?: boolean }
const NAV: NavItem[] = [
  { to: '/app', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/app/audits', label: 'Audits', icon: ClipboardCheck },
  { to: '/app/incidents', label: 'Incidents', icon: ShieldAlert },
  { to: '/app/actions', label: 'Corrective actions', icon: Wrench },
  { to: '/app/reports', label: 'Reports', icon: FileText },
  { to: '/app/sites', label: 'Sites', icon: Building2 },
  { to: '/app/rules', label: 'Rules & policies', icon: BookOpen },
  { to: '/app/accuracy', label: 'AI accuracy', icon: Gauge },
]
const ADMIN_NAV: NavItem[] = [
  { to: '/app/team', label: 'Team', icon: Users },
  { to: '/app/settings', label: 'Settings', icon: Settings },
]

export function Logo({ light }: { light?: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-500 text-ink"><HardHat className="h-5 w-5" /></div>
      <span className={clsx('text-lg font-semibold tracking-tight', light ? 'text-white' : 'text-ink')}>SiteGuard</span>
    </div>
  )
}

export default function Layout() {
  const { me, can } = useAuth()
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()

  const logout = async () => {
    await post('/auth/logout')
    qc.clear()
    nav('/login')
  }
  const switchOrg = async (id: string) => {
    try {
      await post<Me>('/auth/switch-org', { org_id: id })
      qc.clear()
      nav('/app')
    } catch (e) {
      toast('error', (e as Error).message)
    }
  }
  const items = [...NAV, ...(can('admin') ? ADMIN_NAV : [])]
  const usagePct = Math.min(100, Math.round((me.usage.photos_used / Math.max(1, me.usage.photo_quota)) * 100))

  return (
    <div className="flex min-h-full">
      <aside className={clsx('fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-ink text-slate-300 transition-transform lg:static lg:translate-x-0', open ? 'translate-x-0' : '-translate-x-full')}>
        <div className="px-5 py-5"><Logo light /></div>
        <div className="px-3">
          {me.orgs.length > 1 ? (
            <select value={me.org.id} onChange={(e) => switchOrg(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white">
              {me.orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
            </select>
          ) : (
            <div className="rounded-lg bg-slate-800 px-3 py-2 text-sm font-medium text-white">{me.org.name}</div>
          )}
        </div>
        <nav className="mt-4 flex-1 space-y-0.5 px-3">
          {items.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} onClick={() => setOpen(false)}
              className={({ isActive }) => clsx('flex items-center gap-3 rounded-lg px-3 py-2 text-sm', isActive ? 'bg-slate-800 text-white' : 'hover:bg-slate-800/60 hover:text-white')}>
              <Icon className="h-4 w-4" /> {label}
            </NavLink>
          ))}
        </nav>
        <div className="space-y-3 border-t border-slate-800 p-4 text-xs">
          <div>
            <div className="mb-1 flex justify-between"><span>Photos this month</span><span>{me.usage.photos_used}/{me.usage.photo_quota}</span></div>
            <div className="h-1.5 rounded bg-slate-700"><div className="h-1.5 rounded bg-brand-500" style={{ width: `${usagePct}%` }} /></div>
          </div>
          <div className="flex items-center justify-between">
            <NavLink to="/app/account" className="truncate hover:text-white" title={me.user.email}>
              <div className="font-medium text-white">{me.user.name}</div>
              <div className="capitalize">{me.role}</div>
            </NavLink>
            <button onClick={logout} className="rounded p-2 hover:bg-slate-800 hover:text-white" title="Sign out"><LogOut className="h-4 w-4" /></button>
          </div>
        </div>
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/30 lg:hidden" onClick={() => setOpen(false)} />}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <button onClick={() => setOpen(true)} aria-label="Menu"><Menu className="h-5 w-5" /></button>
          <Logo />
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

