import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ApiError } from './api'
import { RequireAuth } from './auth'
import './index.css'
import Layout from './Layout'
import { AcceptLink, Login, Signup } from './pages/Auth'
import { AuditDetail, Audits } from './pages/Audits'
import Dashboard from './pages/Dashboard'
import { IncidentDetail, Incidents } from './pages/Incidents'
import { Actions } from './pages/Actions'
import Accuracy from './pages/Accuracy'
import Landing from './pages/Landing'
import { ReportDetail, Reports } from './pages/Reports'
import Rules from './pages/Rules'
import { SiteDetail, Sites } from './pages/Sites'
import { Account, Settings, Team } from './pages/Settings'
import { ToastProvider } from './ui'

const qc = new QueryClient({
  defaultOptions: {
    queries: { retry: (n, e) => !(e instanceof ApiError && e.status < 500) && n < 2, refetchOnWindowFocus: false },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Login />} />
            <Route path="/signup" element={<Signup />} />
            <Route path="/invite/:token" element={<AcceptLink />} />
            <Route path="/reset/:token" element={<AcceptLink />} />
            <Route path="/app" element={<RequireAuth><Layout /></RequireAuth>}>
              <Route index element={<Dashboard />} />
              <Route path="audits" element={<Audits />} />
              <Route path="audits/:id" element={<AuditDetail />} />
              <Route path="incidents" element={<Incidents />} />
              <Route path="incidents/:id" element={<IncidentDetail />} />
              <Route path="actions" element={<Actions />} />
              <Route path="reports" element={<Reports />} />
              <Route path="reports/:id" element={<ReportDetail />} />
              <Route path="sites" element={<Sites />} />
              <Route path="sites/:id" element={<SiteDetail />} />
              <Route path="rules" element={<Rules />} />
              <Route path="accuracy" element={<Accuracy />} />
              <Route path="team" element={<Team />} />
              <Route path="settings" element={<Settings />} />
              <Route path="account" element={<Account />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
)
