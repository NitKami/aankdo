import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useSession, useStartDemo } from '../App'
import { Logo } from '../components/Layout'

const TYPES = [
  ['kirana', 'Kirana / grocery'], ['retail', 'Retail shop'], ['distributor', 'Distributor / wholesaler'],
  ['clinic', 'Clinic'], ['gym', 'Gym'], ['coaching', 'Coaching centre'], ['other', 'Other'],
]

export default function AuthPage({ mode }) {
  const isSignup = mode === 'signup'
  const { signIn } = useSession()
  const navigate = useNavigate()
  const demo = useStartDemo()
  const [form, setForm] = useState({ name: '', email: '', password: '', business_name: '', business_type: 'kirana' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const body = isSignup ? form : { email: form.email, password: form.password }
      signIn(await api(`/api/auth/${isSignup ? 'signup' : 'login'}`, { method: 'POST', body }))
      navigate('/app')
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <div className="auth">
      <Link to="/"><Logo /></Link>
      <form className="card auth-card" onSubmit={submit}>
        <h2>{isSignup ? 'Create your account' : 'Welcome back'}</h2>
        {isSignup && (
          <>
            <label>Your name<input required value={form.name} onChange={set('name')} /></label>
            <label>Business name<input required value={form.business_name} onChange={set('business_name')} placeholder="e.g. Gupta General Store" /></label>
            <label>Type of business
              <select value={form.business_type} onChange={set('business_type')}>
                {TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </label>
          </>
        )}
        <label>Email<input type="email" required value={form.email} onChange={set('email')} /></label>
        <label>Password<input type="password" required minLength={6} value={form.password} onChange={set('password')} /></label>
        {error && <p className="error">{error}</p>}
        <button className="btn" disabled={busy}>{busy ? 'Please wait…' : isSignup ? 'Create account' : 'Log in'}</button>
        <p className="muted small center">
          {isSignup ? <>Already have an account? <Link to="/login">Log in</Link></> : <>New here? <Link to="/signup">Create an account</Link></>}
        </p>
        <div className="divider"><span>or</span></div>
        <button type="button" className="btn btn-ghost" onClick={demo.start} disabled={demo.busy}>
          {demo.busy ? 'Opening…' : 'Try the demo shop instead'}
        </button>
      </form>
    </div>
  )
}
