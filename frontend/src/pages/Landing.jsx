import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { api } from '../api'
import { useSession, useStartDemo } from '../App'
import { DEMO_BUSINESSES } from '../businessTypes'
import { Logo } from '../components/Layout'
import { rupees } from '../format'

const joinAnd = (xs) => (xs.length > 1 ? `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}` : xs[0])

// The demo shop's data is generated fresh each day, so the example answers are fetched
// from the same data instead of being typed in. They always match what the demo says.
function HeroLedger() {
  const [p, setP] = useState(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => { api('/api/auth/demos/preview').then(setP).catch(() => setFailed(true)) }, [])

  const udhaar = p?.top_udhaar
    ? `${p.top_udhaar.customer} ka ${rupees(p.top_udhaar.amount)} baaki hai, ${p.top_udhaar.since} se. Unhe is hafte yaad dilaiye.`
    : 'Naam, rakam aur kab se baaki hai, sab ek jagah. Kisko pehle yaad dilana hai, woh bhi.'
  const items = p?.running_out || []
  const stock = items.length
    ? `${joinAnd(items.map((a) => a.item))} ${items.length > 1 ? 'have' : 'has'} under ${Math.floor(Math.max(...items.map((a) => a.days_left))) + 1} days of stock left. Order about ${joinAnd(items.map((a) => a.suggested_order))} units.`
    : 'The items close to running out, how many days they will last, and how much to order.'
  const loading = !p && !failed

  return (
    <div className="hero-ledger" aria-hidden="true">
      <div className="ledger-line"><span>Q.</span> Sabse zyada udhaar kiska baaki hai?</div>
      <div className={`ledger-line answer ${loading ? 'ledger-loading' : ''}`}><span>A.</span> {loading ? '…' : udhaar}</div>
      <div className="ledger-line"><span>Q.</span> Which items will run out this week?</div>
      <div className={`ledger-line answer ${loading ? 'ledger-loading' : ''}`}><span>A.</span> {loading ? '…' : stock}</div>
      {p && <div className="ledger-note">Live from the Sharma Kirana demo, today’s numbers</div>}
    </div>
  )
}

const FEATURES = [
  {
    title: 'Ask in your own words',
    body: '“Pichhle mahine sabse zyada kya bika?” Aankdo reads your sales and answers in Hindi or English, with a chart.',
    tag: 'AI analyst',
  },
  {
    title: 'Know what needs attention',
    body: 'Who owes you udhaar, which items run out this week, and which stock is just sitting there, all on one screen.',
    tag: 'Dashboard',
  },
  {
    title: 'Photo of the khata is enough',
    body: 'Snap a handwritten ledger page or bill. Aankdo turns it into clean records you can check and save.',
    tag: 'Ledger scan',
  },
]

export default function Landing() {
  const { user } = useSession()
  const { start, busy, busyKind, error } = useStartDemo()
  const location = useLocation()

  useEffect(() => {
    if (location.hash === '#demos') document.getElementById('demos')?.scrollIntoView({ behavior: 'smooth' })
  }, [location.hash])

  const toDemos = () => document.getElementById('demos')?.scrollIntoView({ behavior: 'smooth' })

  return (
    <div className="landing">
      <header className="landing-top">
        <Logo />
        <div className="landing-actions">
          {user ? <Link className="btn" to="/app">Open dashboard</Link> : <><Link to="/login" className="btn-link">Log in</Link><Link to="/signup" className="btn">Sign up</Link></>}
        </div>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">आंकड़ो · for shops, clinics, gyms & coaching centres</p>
          <h1>Your shop’s numbers,<br /><em>explained like a trusted munim.</em></h1>
          <p className="lede">
            Aankdo is an AI data analyst for businesses that still run on registers and Excel.
            Upload your sales sheet or a photo of your khata, then just ask.
          </p>
          <div className="hero-cta">
            <button className="btn btn-big" onClick={toDemos}>Try a demo business ↓</button>
            <span className="muted">No sign-up. Pick a kirana store, clinic, gym and more, each with 6 months of data.</span>
          </div>
        </div>

        <HeroLedger />
      </section>

      <section className="demos" id="demos">
        <h2>Pick a demo business</h2>
        <p className="muted">Each one opens with six months of realistic records. Ask it anything.</p>
        <div className="demo-grid">
          {DEMO_BUSINESSES.map((d) => (
            <button key={d.kind} className="demo-card" onClick={() => start(d.kind)} disabled={busy}>
              <span className="demo-icon" aria-hidden="true">{d.icon}</span>
              <span className="demo-label">{d.label}</span>
              <strong className="demo-name">{d.name}</strong>
              <span className="demo-blurb">{d.blurb}</span>
              <span className="demo-go">{busyKind === d.kind ? 'Opening…' : 'Open demo →'}</span>
            </button>
          ))}
        </div>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="features">
        {FEATURES.map((f) => (
          <article key={f.title} className="feature">
            <span className="tag">{f.tag}</span>
            <h3>{f.title}</h3>
            <p>{f.body}</p>
          </article>
        ))}
      </section>

      <section className="how">
        <h2>How it works</h2>
        <ol>
          <li><strong>Bring your data.</strong> Excel/CSV from Tally, Vyapar or your own sheet, or photos of the register.</li>
          <li><strong>Aankdo cleans it.</strong> Messy column names like “Particulars” or “Rakam” are recognised automatically.</li>
          <li><strong>Ask anything.</strong> Every answer is calculated from your actual data by code you can inspect, not guessed.</li>
        </ol>
      </section>

      <footer className="landing-foot">Built with FastAPI, React, pandas and Gemini · Runs on Google Cloud Run</footer>
    </div>
  )
}
