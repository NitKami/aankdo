import { Link } from 'react-router-dom'
import { useSession, useStartDemo } from '../App'
import { Logo } from '../components/Layout'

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
  const { start, busy, error } = useStartDemo()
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
            <button className="btn btn-big" onClick={start} disabled={busy}>{busy ? 'Opening the shop…' : 'Try the demo shop →'}</button>
            <span className="muted">No sign-up. Opens “Sharma Kirana Store” with 6 months of sales.</span>
          </div>
          {error && <p className="error">{error}</p>}
        </div>

        <div className="hero-ledger" aria-hidden="true">
          <div className="ledger-line"><span>Q.</span> Sabse zyada udhaar kiska baaki hai?</div>
          <div className="ledger-line answer"><span>A.</span> Rakesh Kumar ka ₹8,445 baaki hai, June se. Unhe is hafte yaad dilaiye.</div>
          <div className="ledger-line"><span>Q.</span> Which items will run out this week?</div>
          <div className="ledger-line answer"><span>A.</span> Toor Dal and Parle-G have under 2 days of stock left. Order about 230 and 320 units.</div>
        </div>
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
