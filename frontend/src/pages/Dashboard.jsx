import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useNavigate } from 'react-router-dom'
import { useSession } from '../App'
import { businessCopy } from '../businessTypes'
import { Bars, Donut, TrendChart } from '../components/Charts'
import DataTable from '../components/DataTable'
import { number, rupees, rupeesShort, shortDate } from '../format'

function Kpi({ label, value, sub, tone }) {
  return (
    <div className={`kpi ${tone || ''}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {sub && <div className="kpi-sub">{sub}</div>}
    </div>
  )
}

function Takeaways() {
  const { config } = useSession()
  const [state, setState] = useState({ loading: true, points: [], error: '' })
  useEffect(() => {
    if (!config.ai_enabled) { setState({ loading: false, points: [], error: '' }); return }
    api('/api/ai/summary')
      .then((r) => setState({ loading: false, points: r.points, error: '' }))
      .catch((e) => setState({ loading: false, points: [], error: e.message }))
  }, [config.ai_enabled])

  if (!config.ai_enabled) return null
  return (
    <section className="card takeaways">
      <div className="card-head"><h3>✦ This week, Aankdo suggests</h3></div>
      {state.loading && <div className="shimmer-row"><div /><div /><div /></div>}
      {state.error && <p className="muted">{state.error}</p>}
      <div className="takeaway-grid">
        {state.points.map((p, i) => (
          <div key={i} className="takeaway">
            <div className="takeaway-num">{i + 1}</div>
            <div><strong>{p.title}</strong><p>{p.detail}</p></div>
          </div>
        ))}
      </div>
    </section>
  )
}

export default function Dashboard() {
  const { user } = useSession()
  const navigate = useNavigate()
  const copy = businessCopy(user.business_type)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/api/datasets/insights/dashboard').then(setData).catch((e) => setError(e.message))
  }, [])

  if (error) return <p className="error">{error}</p>
  if (!data) return <div className="page-loading">Crunching your numbers…</div>

  if (data.empty) {
    return (
      <div className="empty-state card">
        <h2>Namaste {user.name.split(' ')[0]} 👋</h2>
        <p>Add your sales data to see your dashboard. An Excel or CSV export works, or a photo of your register.</p>
        <div className="row-gap">
          <Link className="btn" to="/app/data">Upload sales sheet</Link>
          <Link className="btn btn-ghost" to="/app/scan">Scan a ledger photo</Link>
        </div>
        <p className="muted small">Just exploring? <button className="btn-link" onClick={() => navigate('/#demos')}>Open a demo business</button></p>
      </div>
    )
  }

  const k = data.kpis || {}
  const change = k.sales_change_pct
  return (
    <div className="dashboard">
      <div className="page-head">
        <div>
          <h1>Dashboard</h1>
          <p className="muted">Last 30 days up to {shortDate(k.period_end)} · from “{data.sources?.sales}”</p>
        </div>
        <Link className="btn" to="/app/ask">Ask a question ✦</Link>
      </div>

      {data.missing?.length > 0 && <div className="notice">{data.missing.map((m) => <p key={m}>{m}</p>)}</div>}

      <div className="kpis">
        <Kpi label="Sales, last 30 days" value={rupeesShort(k.sales_30d)}
          sub={change == null ? null : <span className={change >= 0 ? 'up' : 'down'}>{change >= 0 ? '▲' : '▼'} {Math.abs(change).toFixed(1)}% vs previous 30 days</span>} />
        <Kpi label="Bills" value={number(k.bills_30d)} sub={`${number(Math.round(k.bills_30d / 30))} a day on average`} />
        <Kpi label="Average bill" value={rupees(k.avg_bill_30d)} />
        {k.pending_udhaar !== undefined && <Kpi label={copy.dues} value={rupeesShort(k.pending_udhaar)} sub={`from ${k.udhaar_customers} ${copy.people}`} tone="warn" />}
      </div>

      <Takeaways />

      <div className="grid-2">
        <section className="card span-2">
          <div className="card-head"><h3>Sales trend</h3><span className="muted small">{data.trend_freq}</span></div>
          {data.sales_trend && <TrendChart data={data.sales_trend} />}
        </section>

        {data.top_items && (
          <section className="card">
            <div className="card-head"><h3>{copy.topItems}</h3></div>
            <Bars data={data.top_items} x="item" y="amount" horizontal height={300} highlightMax />
          </section>
        )}

        <section className="card">
          <div className="card-head"><h3>Average sales by weekday</h3></div>
          <Bars data={data.by_weekday} x="day" y="amount" height={300} highlightMax />
        </section>

        {data.reorder_alerts && (
          <section className="card">
            <div className="card-head"><h3>⚠ Running out soon</h3><span className="muted small">{data.reorder_alerts.length} items</span></div>
            <DataTable
              columns={[
                { key: 'item', label: 'Item' },
                { key: 'days_left', label: 'Days left', render: (v) => <span className={v < 3 ? 'pill pill-red' : 'pill pill-amber'}>{v} days</span> },
                { key: 'in_stock', label: 'In stock' },
                { key: 'suggested_order', label: 'Order (3 wks)' },
              ]}
              rows={data.reorder_alerts} maxRows={8} empty="Stock looks comfortable for the next week."
            />
          </section>
        )}

        {data.pending_udhaar && (
          <section className="card">
            <div className="card-head"><h3>{copy.dues}</h3></div>
            <DataTable
              columns={[
                { key: 'customer', label: 'Customer' },
                { key: 'amount', label: 'Due' },
                { key: 'days_pending', label: 'Oldest', render: (v) => <span className={v > 60 ? 'pill pill-red' : 'pill'}>{v} days</span> },
              ]}
              rows={data.pending_udhaar} maxRows={8}
            />
          </section>
        )}

        {data.payment_split && (
          <section className="card">
            <div className="card-head"><h3>How customers pay</h3></div>
            <Donut data={data.payment_split} x="mode" y="amount" />
          </section>
        )}

        {data.categories && (
          <section className="card">
            <div className="card-head"><h3>Sales by category</h3></div>
            <Bars data={data.categories} x="category" y="amount" horizontal height={300} />
          </section>
        )}

        {data.dead_stock?.length > 0 && (
          <section className="card span-2">
            <div className="card-head"><h3>{copy.slowStock}</h3><span className="muted small">No sales in the last 30 days</span></div>
            <DataTable
              columns={[{ key: 'item', label: 'Item' }, { key: 'in_stock', label: 'In stock' }, { key: 'blocked_value', label: 'Money stuck' }]}
              rows={data.dead_stock}
            />
          </section>
        )}
      </div>
    </div>
  )
}
