import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, type ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { ApiError, get, type Me, type Role } from './api'
import { Spinner } from './ui'

const RANK: Record<Role, number> = { viewer: 0, officer: 1, admin: 2, owner: 3 }
type AuthValue = { me: Me; can: (role: Role) => boolean; refresh: () => void }
const Ctx = createContext<AuthValue | null>(null)

export function useMeQuery() {
  return useQuery({
    queryKey: ['me'],
    queryFn: () => get<Me>('/auth/me'),
    retry: (n, e) => !(e instanceof ApiError && e.status === 401) && n < 2,
    staleTime: 60_000,
  })
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const q = useMeQuery()
  const qc = useQueryClient()
  const loc = useLocation()
  if (q.isLoading) return <Spinner />
  if (q.error || !q.data) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname)}`} replace />
  const me = q.data
  return (
    <Ctx.Provider value={{ me, can: (r) => RANK[me.role] >= RANK[r], refresh: () => qc.invalidateQueries() }}>
      {children}
    </Ctx.Provider>
  )
}

export function useAuth(): AuthValue {
  const v = useContext(Ctx)
  if (!v) throw new Error('useAuth outside RequireAuth')
  return v
}
