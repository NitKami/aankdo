import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { api, auth } from './api'
import Layout from './components/Layout'
import Landing from './pages/Landing'
import AuthPage from './pages/Auth'
import Dashboard from './pages/Dashboard'
import Chat from './pages/Chat'
import Scan from './pages/Scan'
import Data from './pages/Data'

const SessionContext = createContext(null)
export const useSession = () => useContext(SessionContext)

function SessionProvider({ children }) {
  const [user, setUser] = useState(null)
  const [config, setConfig] = useState(null)
  const [userLoading, setUserLoading] = useState(true)

  useEffect(() => {
    // Wait for the server config before showing app pages, so a slow first load never
    // flashes "AI isn't switched on" while the answer is still on its way.
    api('/api/config').then(setConfig).catch(() => setConfig({ ai_enabled: false }))
    if (!auth.token) { setUserLoading(false); return }
    api('/api/auth/me').then(setUser).catch(() => auth.clear()).finally(() => setUserLoading(false))
  }, [])

  useEffect(() => {
    const onSignedOut = () => setUser(null)
    window.addEventListener('aankdo:signed-out', onSignedOut)
    return () => window.removeEventListener('aankdo:signed-out', onSignedOut)
  }, [])

  const loading = userLoading || config === null

  const signIn = useCallback((res) => { auth.set(res.token); setUser(res.user) }, [])
  const signOut = useCallback(() => { auth.clear(); setUser(null) }, [])

  return (
    <SessionContext.Provider value={{ user, config: config || { ai_enabled: false }, loading, signIn, signOut }}>
      {children}
    </SessionContext.Provider>
  )
}

function Protected({ children }) {
  const { user, loading } = useSession()
  if (loading) return <div className="page-loading">Loading…</div>
  return user ? children : <Navigate to="/login" replace />
}

export function useStartDemo() {
  const { signIn } = useSession()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [busyKind, setBusyKind] = useState('')
  const start = async (kind = 'kirana') => {
    setBusy(true); setBusyKind(kind); setError('')
    try {
      signIn(await api(`/api/auth/demo?kind=${encodeURIComponent(kind)}`, { method: 'POST' }))
      navigate('/app')
    } catch (e) { setError(e.message) } finally { setBusy(false); setBusyKind('') }
  }
  return { start, busy, busyKind, error }
}

export default function App() {
  return (
    <BrowserRouter>
      <SessionProvider>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<AuthPage mode="login" />} />
          <Route path="/signup" element={<AuthPage mode="signup" />} />
          <Route path="/app" element={<Protected><Layout /></Protected>}>
            <Route index element={<Dashboard />} />
            <Route path="ask" element={<Chat />} />
            <Route path="scan" element={<Scan />} />
            <Route path="data" element={<Data />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </SessionProvider>
    </BrowserRouter>
  )
}
