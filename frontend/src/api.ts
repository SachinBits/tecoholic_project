// Typed client for the SiteGuard API. Same origin; the session is an httpOnly cookie.

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

function detail(body: unknown, fallback: string): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const d = (body as { detail: unknown }).detail
    if (typeof d === 'string') return d
    if (Array.isArray(d))
      return d.map((e) => (e && typeof e === 'object' && 'msg' in e ? String((e as { msg: unknown }).msg) : String(e))).join('; ')
  }
  return fallback
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('x-siteguard-csrf', '1')
  let body = init.body
  if (init.json !== undefined) {
    headers.set('content-type', 'application/json')
    body = JSON.stringify(init.json)
  }
  const res = await fetch(`/api${path}`, { ...init, headers, body, credentials: 'same-origin' })
  const text = await res.text()
  let data: unknown = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = text
  }
  if (!res.ok) throw new ApiError(res.status, detail(data, `${res.status} ${res.statusText}`))
  return data as T
}

export const get = <T,>(p: string) => api<T>(p)
export const post = <T,>(p: string, json?: unknown) => api<T>(p, { method: 'POST', json: json ?? {} })
export const patch = <T,>(p: string, json: unknown) => api<T>(p, { method: 'PATCH', json })
export const del = <T,>(p: string) => api<T>(p, { method: 'DELETE' })
export const upload = <T,>(p: string, form: FormData) => api<T>(p, { method: 'POST', body: form })

// ---------- types ----------
export type Role = 'owner' | 'admin' | 'officer' | 'viewer'
export type Severity = 'low' | 'medium' | 'high'
export type IncidentStatus = 'pending' | 'confirmed' | 'rejected' | 'action_assigned' | 'resolved'

export interface Usage { month: string; photos_used: number; photo_quota: number; photos_left: number }
export interface Me {
  user: { id: string; name: string; email: string }
  org: { id: string; name: string; timezone: string; plan: string }
  role: Role
  usage: Usage
  orgs: { id: string; name: string; role: Role }[]
}
export interface UserBrief { id: string; name: string; email: string }
export interface Site {
  id: string; name: string; location: string; contractor: string; timezone: string
  is_active: boolean; created_at: string; open_incidents?: number; audits?: number
}
export interface Hazard { type: string; description: string; severity: Severity }
export interface Findings {
  workers_visible: number; workers_without_helmet: number; workers_without_vest: number
  workers_unclear: number; outdoor: boolean; scene_description: string
  other_hazards: Hazard[]; image_quality: string; confidence: number
}
export interface Heat {
  rule_id: string; violation: boolean; status: string; explanation: string
  captured_at?: string; in_season?: boolean; in_break_hours?: boolean; scope?: string
}
export interface Citation { rule_id: string; file: string; text: string; source?: string; score?: number }
export interface TraceStep { type: string; tool?: string; args?: unknown; result?: unknown; ms?: number; query?: unknown; results?: unknown }
export interface Photo {
  id: string; audit_id: string; original_name: string; captured_at: string | null
  time_source: string | null; faces_blurred: number
  status: 'queued' | 'processing' | 'done' | 'failed'; error: string | null; attempts: number
  findings: Findings | null; heat: Heat | null; agent_reply: string | null
  citations: Citation[]; duration_s: number | null; created_at: string
  trace?: TraceStep[]; response_id?: string
}
export interface Incident {
  id: string; reference: string; audit_id: string; photo_id: string
  site: { id: string; name: string }; category: string; severity: Severity
  description: string; workers_affected: number; rule_id: string; rule_title: string
  source: 'agent' | 'rule_check' | 'officer'; status: IncidentStatus; decided_at: string | null; created_at: string
}
export interface IncidentEvent { id: string; kind: string; note: string; user: UserBrief | null; created_at: string }
export interface Action {
  id: string; incident_id: string; description: string; assignee: UserBrief | null
  due_date: string | null; status: 'open' | 'done'; closed_note: string; has_evidence: boolean
  closed_at: string | null; created_at: string; overdue?: boolean
  incident?: { id: string; reference: string; severity: Severity; category: string; site: string }
}
export interface ReportContent {
  executive_summary: string; key_findings: string[]
  corrective_actions: { action: string; owner: string; timing: string }[]
  positive_observations: string[]; overall_risk: Severity; officer_notes?: string
}
export interface Report {
  id: string; reference: string; audit_id: string; status: 'draft' | 'approved'
  content: ReportContent; has_pdf: boolean; approved_at: string | null; created_at: string
  audit?: Audit
}
export interface Audit {
  id: string; reference: string; title: string; notes: string
  status: 'processing' | 'review' | 'reported'; site: Site; created_at: string
  photo_count?: number; incident_count?: number
  photos?: Photo[]; incidents?: Incident[]; report?: Report | null
}
export interface Paged<T> { total: number; items: T[] }
export interface Member { id: string; user: UserBrief; role: Role; is_active: boolean; last_login_at: string | null; joined_at: string }
export interface PolicyDoc { id: string; title: string; filename: string; size_bytes: number; status: 'indexing' | 'ready' | 'failed'; error: string | null; created_at: string }
export interface Rule { rule_id: string; title: string; text: string; source_file: string }
export interface Dashboard {
  open_by_severity: Record<Severity, number>; pending_review: number
  open_actions: number; overdue_actions: number; by_category: Record<string, number>
  by_site: { site: string; open: number }[]; trend: { date: string; incidents: number }[]
  photos_analysed: number; ai_precision: number | null; usage: Usage; recent_audits: Audit[]
}

export const CATEGORY_LABEL: Record<string, string> = {
  no_helmet: 'No helmet', no_vest: 'No hi-vis vest', heat_rule: 'Midday-break window',
  work_at_height: 'Work at height', excavation: 'Excavation', scaffold: 'Scaffold',
  other_hazard: 'Other hazard',
}
export const STATUS_LABEL: Record<string, string> = {
  pending: 'Needs review', confirmed: 'Confirmed', rejected: 'Rejected',
  action_assigned: 'Action assigned', resolved: 'Resolved',
  processing: 'Analysing', review: 'In review', reported: 'Reported',
  queued: 'Queued', done: 'Analysed', failed: 'Failed', open: 'Open', draft: 'Draft', approved: 'Approved',
}

export interface PR { tp: number; fp: number; fn: number; precision: number | null; recall: number | null; f1: number | null; pending?: number }
export interface BenchMetrics extends Record<string, unknown> {
  helmet?: PR & { tn?: number; count_mae?: number }; vest?: PR & { tn?: number; count_mae?: number }
  workers_count_mae?: number; outdoor_accuracy?: number; latency_mean_s?: number; latency_p95_s?: number
  time_baseline?: Record<string, { sites: number; minutes_audit: number; minutes_report: number }>
}
export interface Accuracy {
  live: { days: number; overall: PR; by_category: Record<string, PR> }
  benchmark: { id: string; created_at: string; model: string; dataset: string; n_images: number; metrics: BenchMetrics }[]
}
