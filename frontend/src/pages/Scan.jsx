import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useSession } from '../App'
import { rupees } from '../format'

const FIELDS = [
  ['date', 'Date', 'date'], ['customer', 'Customer', 'text'], ['item', 'Item', 'text'], ['quantity', 'Qty', 'number'],
  ['unit', 'Unit', 'text'], ['rate', 'Rate', 'number'], ['amount', 'Amount', 'number'], ['payment_mode', 'Payment', 'select'],
]
// Today's date in the owner's own timezone (toISOString would give yesterday before 5:30 AM in India)
const localToday = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10) }
const blankRow = () => ({ date: localToday(), customer: '', item: '', quantity: 1, unit: '', rate: null, amount: null, payment_mode: 'Cash' })

export default function Scan() {
  const { config } = useSession()
  const [image, setImage] = useState(null)
  const [preview, setPreview] = useState('')
  const [scan, setScan] = useState(null)
  const [rows, setRows] = useState([])
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(null)

  const pick = (file) => {
    if (!file) return
    setImage(file); setPreview(URL.createObjectURL(file)); setScan(null); setRows([]); setSaved(null); setError('')
  }

  const runScan = async () => {
    setBusy('scan'); setError('')
    const form = new FormData()
    form.append('file', image)
    try {
      const r = await api('/api/ai/ledger/scan', { method: 'POST', form })
      setScan(r); setRows(r.rows)
      if (!r.rows.length) setError(r.notes || 'No records found in this photo.')
    } catch (e) { setError(e.message) } finally { setBusy('') }
  }

  const update = (i, key, value) => setRows((rs) => rs.map((r, j) => {
    if (j !== i) return r
    const next = { ...r, [key]: value }
    if ((key === 'quantity' || key === 'rate') && next.quantity != null && next.rate != null) next.amount = +(next.quantity * next.rate).toFixed(2)
    return next
  }))

  const save = async () => {
    setBusy('save'); setError('')
    try {
      const clean = rows.filter((r) => r.item?.trim()).map((r) => ({
        ...r,
        quantity: r.quantity === '' || r.quantity == null ? null : Number(r.quantity),
        rate: r.rate === '' || r.rate == null ? null : Number(r.rate),
        amount: r.amount === '' || r.amount == null ? null : Number(r.amount),
      }))
      setSaved(await api('/api/ai/ledger/save', { method: 'POST', body: { rows: clean } }))
    } catch (e) { setError(e.message) } finally { setBusy('') }
  }

  const total = rows.reduce((s, r) => s + (Number(r.amount) || 0), 0)

  if (!config.ai_enabled) {
    return <div className="card empty-state"><h2>Ledger scanning needs AI</h2><p>Add a Gemini API key to <code>backend/.env</code> and restart.</p></div>
  }

  return (
    <div className="scan">
      <div className="page-head"><div><h1>Scan a ledger or bill</h1><p className="muted">Handwritten khata pages, kachcha bills and printed invoices. Hindi or English.</p></div></div>

      <div className="scan-grid">
        <section className="card">
          <label className="dropzone">
            <input type="file" accept="image/*" capture="environment" onChange={(e) => pick(e.target.files[0])} hidden />
            {preview ? <img src={preview} alt="Selected ledger page" /> : <div><div className="drop-icon">◫</div><strong>Take a photo or choose an image</strong><p className="muted small">Lay the page flat, in good light</p></div>}
          </label>
          <button className="btn full" disabled={!image || busy} onClick={runScan}>{busy === 'scan' ? 'Reading the page…' : 'Digitise this page'}</button>
        </section>

        <section className="card">
          <div className="card-head">
            <h3>Check & correct</h3>
            {scan && <span className={`pill ${scan.confidence === 'high' ? 'pill-green' : scan.confidence === 'low' ? 'pill-red' : 'pill-amber'}`}>{scan.confidence} confidence</span>}
          </div>
          {!scan && !error && <p className="muted">Extracted rows will appear here. You can edit any cell before saving.</p>}
          {scan?.notes && <p className="notice small">{scan.notes}</p>}
          {scan?.total_matches === false && (
            <p className="notice warn small">The total written on the page ({rupees(scan.total_on_page)}) doesn’t match the rows read ({rupees(scan.extracted_total)}). Please check the amounts.</p>
          )}
          {rows.length > 0 && (
            <>
              <div className="table-wrap">
                <table className="edit-table">
                  <thead><tr>{FIELDS.map(([, l]) => <th key={l}>{l}</th>)}<th /></tr></thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={i}>
                        {FIELDS.map(([k, , type]) => (
                          <td key={k}>
                            {type === 'select' ? (
                              <select value={r[k] || 'Cash'} onChange={(e) => update(i, k, e.target.value)}>
                                <option>Cash</option><option>UPI</option><option>Udhaar</option>
                              </select>
                            ) : (
                              <input type={type} value={r[k] ?? ''} onChange={(e) => update(i, k, type === 'number' && e.target.value !== '' ? Number(e.target.value) : e.target.value)} />
                            )}
                          </td>
                        ))}
                        <td><button className="btn-icon" title="Remove row" onClick={() => setRows(rows.filter((_, j) => j !== i))}>✕</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="scan-foot">
                <button className="btn-link" onClick={() => setRows([...rows, blankRow()])}>+ Add row</button>
                <strong>Total {rupees(total)}</strong>
              </div>
              <button className="btn full" disabled={busy || saved} onClick={save}>{busy === 'save' ? 'Saving…' : saved ? 'Saved ✓' : `Save ${rows.length} rows to my sales`}</button>
            </>
          )}
          {error && <p className="error">{error}</p>}
          {saved && <p className="success">Added {saved.added} rows to “{saved.dataset.name}”. <Link to="/app">See dashboard →</Link></p>}
        </section>
      </div>
    </div>
  )
}
