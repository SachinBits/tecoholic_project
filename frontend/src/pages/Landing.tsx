import { BookOpen, Camera, CheckCircle2, EyeOff, FileText, ShieldCheck, Sun, UserCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Logo } from '../Layout'

const FEATURES = [
  { icon: Camera, title: 'Photo audits in minutes', text: 'Upload site photos from a walk-around. A Microsoft Foundry vision agent counts workers and flags missing helmets, hi-vis vests and other hazards.' },
  { icon: Sun, title: 'Midday-break compliance check', text: 'Outdoor photos are checked against the UAE summer midday-break window (12:30–15:00, 15 June–15 September) using their capture time. It flags possible schedule non-compliance; it never claims a worker has heat stress.' },
  { icon: BookOpen, title: 'Cited to the rule', text: 'Each incident cites the Dubai/UAE rule it breaks, or your own HSE policy documents, which you upload to your private library.' },
  { icon: UserCheck, title: 'The officer decides', text: 'AI findings are drafts. Your HSE officer confirms or rejects each one. Nothing reaches a report without a human decision.' },
  { icon: FileText, title: 'Reports and actions', text: 'Assign corrective actions with due dates, close them with evidence, and approve a PDF audit report drafted by the report-writer agent.' },
  { icon: EyeOff, title: 'Privacy first', text: 'Faces are blurred and GPS/EXIF metadata is removed before a photo is stored or analysed. No worker is ever identified.' },
]

export default function Landing() {
  return (
    <div className="min-h-full bg-white">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <Logo />
        <div className="flex items-center gap-3 text-sm">
          <Link to="/login" className="font-medium text-slate-700 hover:text-ink">Sign in</Link>
          <Link to="/signup" className="rounded-lg bg-ink px-4 py-2 font-medium text-white hover:bg-slate-700">Start free</Link>
        </div>
      </header>

      <section className="mx-auto grid max-w-6xl items-center gap-12 px-6 pb-20 pt-10 lg:grid-cols-2">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700 ring-1 ring-brand-100">
            <ShieldCheck className="h-3.5 w-3.5" /> Built on Microsoft Foundry
          </span>
          <h1 className="mt-5 text-4xl font-semibold leading-tight tracking-tight text-ink sm:text-5xl">
            AI safety audits for construction sites in Dubai
          </h1>
          <p className="mt-5 text-lg text-slate-600">
            SiteGuard helps HSE officers spot missing PPE and possible midday-break non-compliance in site photos. It logs each
            incident with the rule it breaks and turns the audit into a signed-off report the same day.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/signup" className="rounded-lg bg-brand-500 px-5 py-3 font-medium text-ink hover:bg-brand-400">Create your company account</Link>
            <Link to="/login" className="rounded-lg border border-slate-300 px-5 py-3 font-medium text-slate-700 hover:bg-slate-50">Sign in</Link>
          </div>
          <p className="mt-4 text-sm text-slate-500">Free plan: 500 photos per month, unlimited team members.</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-slate-50 p-6 shadow-sm">
          <div className="rounded-xl bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium text-ink">AUD-2026-0042 · Marina Tower B</span>
              <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-700 ring-1 ring-amber-200">In review</span>
            </div>
            <div className="mt-4 space-y-3">
              {[
                ['high', 'Midday-break window', 'UAE-MIDDAY-BREAK-01', 'Outdoor work on an open roof slab at 13:10, 14 July: check schedule and exemptions'],
                ['high', 'No helmet', 'DM-PPE-01', '1 worker under the crane lifting zone'],
                ['medium', 'No hi-vis vest', 'DM-PPE-02', '1 worker near moving plant'],
              ].map(([sev, cat, rule, text]) => (
                <div key={cat} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center gap-2 text-sm">
                    <span className={sev === 'high' ? 'rounded-full bg-red-100 px-2 text-xs text-red-800' : 'rounded-full bg-amber-100 px-2 text-xs text-amber-800'}>{sev}</span>
                    <span className="font-medium text-ink">{cat}</span>
                    <span className="ml-auto font-mono text-xs text-slate-500">{rule}</span>
                  </div>
                  <p className="mt-1 text-sm text-slate-600">{text}</p>
                </div>
              ))}
            </div>
            <div className="mt-4 flex gap-2 text-sm">
              <span className="flex-1 rounded-lg bg-ink py-2 text-center text-white">Confirm</span>
              <span className="flex-1 rounded-lg border border-slate-300 py-2 text-center">Reject</span>
            </div>
          </div>
          <p className="mt-3 text-center text-xs text-slate-500">Example of the review screen</p>
        </div>
      </section>

      <section className="border-t border-slate-100 bg-slate-50 py-20">
        <div className="mx-auto max-w-6xl px-6">
          <h2 className="text-2xl font-semibold text-ink">How SiteGuard fits your HSE process</h2>
          <p className="mt-2 max-w-2xl text-slate-600">It supports your walk-around audits and checklists; it does not replace them.</p>
          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <div key={title} className="rounded-xl border border-slate-200 bg-white p-6">
                <Icon className="h-6 w-6 text-brand-600" />
                <h3 className="mt-4 font-semibold text-ink">{title}</h3>
                <p className="mt-2 text-sm text-slate-600">{text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>


      <section className="mx-auto max-w-6xl px-6 py-20">
        <h2 className="text-2xl font-semibold text-ink">SiteGuard vs camera-based safety monitoring</h2>
        <p className="mt-2 max-w-3xl text-slate-600">
          Platforms such as Intenseye run computer vision on fixed CCTV cameras and monitor a facility continuously. That is a strong fit for factories and warehouses.
          Construction sites in Dubai change every week, cameras rarely cover every floor, and audits are done on foot. SiteGuard is built for that.
        </p>
        <div className="mt-8 overflow-x-auto rounded-xl border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr><th className="px-4 py-3"> </th><th className="px-4 py-3">Camera-based monitoring (e.g. Intenseye)</th><th className="px-4 py-3 text-ink">SiteGuard</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {[
                ['What you need', 'CCTV coverage of the work areas (or vendor devices); priced per camera per year', 'A phone. Photos from the walk-around the officer already does; free plan of 500 photos a month'],
                ['Best at', 'Continuous, real-time detection at fixed facilities', 'Moving, multi-level construction sites where cameras cannot follow the work'],
                ['Local rules', 'General safety rules', 'UAE midday-break window checked from capture time; every finding cites a Dubai/UAE rule or your own uploaded HSE policy'],
                ['Human in the loop', 'Alerts for review', 'No finding is filed until an officer confirms it; missed issues can be added by hand'],
                ['Output', 'Alerts, dashboards and EHS modules', 'Corrective actions with owners and due dates, plus an AI-drafted, officer-approved PDF audit report the same day'],
                ['Accuracy', 'Vendor-reported', 'Measured precision and recall shown in the app: a labelled benchmark plus live figures from your own reviews'],
                ['Privacy', 'Privacy-by-design, no facial recognition', 'No continuous recording at all; faces blurred and GPS removed before a photo is stored'],
              ].map(([k, a, b]) => (
                <tr key={k}><td className="px-4 py-3 font-medium text-ink">{k}</td><td className="px-4 py-3 text-slate-600">{a}</td><td className="px-4 py-3 text-slate-800">{b}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-slate-500">Comparison based on Intenseye's public product and pricing pages (per-camera pricing, CCTV-based detection). The two can also complement each other: cameras for fixed yards, SiteGuard for walk-around audits.</p>
      </section>
      <section className="mx-auto max-w-6xl border-t border-slate-100 px-6 py-16">
        <div className="grid gap-6 md:grid-cols-3">
          {['Sign up your company and invite your HSE team', 'Add your sites and upload photos after each walk-around', 'Review findings, assign actions and approve the report'].map((t, i) => (
            <div key={t} className="flex gap-3">
              <CheckCircle2 className="mt-0.5 h-5 w-5 flex-none text-emerald-600" />
              <p className="text-slate-700"><span className="font-semibold">Step {i + 1}.</span> {t}</p>
            </div>
          ))}
        </div>
      </section>

      <footer className="border-t border-slate-100 py-8 text-center text-xs text-slate-500">
        SiteGuard · Findings support safety coaching, not discipline · Rule summaries are paraphrased; always check the official MOHRE and Dubai Municipality texts.
      </footer>
    </div>
  )
}
