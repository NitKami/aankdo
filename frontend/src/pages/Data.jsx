import { useEffect, useState } from 'react'
import { api } from '../api'
import DataTable from '../components/DataTable'
import { number } from '../format'

const ROLE_LABELS = {
  date: 'Date', item: 'Item', category: 'Category', quantity: 'Quantity', rate: 'Rate', amount: 'Amount',
  customer: 'Customer', payment_mode: 'Payment mode', credit_status: 'Udhaar status', current_stock: 'Stock',
  reorder_level: 'Reorder level', cost_price: 'Cost price',
}

export default function Data() {
  const [datasets, setDatasets] = useState([])
  const [selected, setSelected] = useState(null)
  const [preview, setPreview] = useState(null)
  const [file, setFile] = useState(null)
  const [kind, setKind] = useState('auto')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState({ type: '', text: '' })
  const [drag, setDrag] = useState(false)

  const load = () => api('/api/datasets').then(setDatasets).catch((e) => setMsg({ type: 'error', text: e.message }))
  useEffect(() => { load() }, [])
  useEffect(() => {
    if (!selected) { setPreview(null); return }
    api(`/api/datasets/${selected}/preview`).then(setPreview).catch((e) => setMsg({ type: 'error', text: e.message }))
  }, [selected])

  const upload = async () => {
    setBusy(true); setMsg({ type: '', text: '' })
    const form = new FormData()
    form.append('file', file)
    form.append('kind', kind)
    try {
      const r = await api('/api/datasets/upload', { method: 'POST', form })
      const recognised = Object.keys(r.recognised).map((k) => ROLE_LABELS[k] || k).join(', ') || 'none'
      setMsg({ type: 'success', text: `Uploaded “${r.name}” as ${r.kind} data (${number(r.rows)} rows). Recognised: ${recognised}.` })
      setFile(null)
      await load()
      setSelected(r.id)
    } catch (e) { setMsg({ type: 'error', text: e.message }) } finally { setBusy(false) }
  }

  const remove = async (id) => {
    if (!window.confirm('Delete this data? This cannot be undone.')) return
    await api(`/api/datasets/${id}`, { method: 'DELETE' })
    if (selected === id) setSelected(null)
    load()
  }

  return (
    <div className="data-page">
      <div className="page-head"><div><h1>My data</h1><p className="muted">Sales and stock files Aankdo uses for answers.</p></div></div>

      <section className="card">
        <div className="card-head"><h3>Upload a file</h3></div>
        <label
          className={`dropzone small ${drag ? 'drag' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); setFile(e.dataTransfer.files[0]) }}
        >
          <input type="file" accept=".csv,.xlsx,.xls" hidden onChange={(e) => setFile(e.target.files[0])} />
          {file ? <strong>{file.name}</strong> : <span><strong>Drop an Excel or CSV file</strong> or click to choose. Exports from Tally, Vyapar or Busy work.</span>}
        </label>
        <div className="row-gap">
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="auto">Detect type automatically</option>
            <option value="sales">Sales / bills / fees</option>
            <option value="stock">Stock register</option>
            <option value="other">Other</option>
          </select>
          <button className="btn" disabled={!file || busy} onClick={upload}>{busy ? 'Uploading…' : 'Upload'}</button>
        </div>
        {msg.text && <p className={msg.type}>{msg.text}</p>}
      </section>

      <section className="card">
        <div className="card-head"><h3>Your files</h3></div>
        <DataTable
          columns={[
            { key: 'name', label: 'Name', render: (v, r) => <button className="btn-link" onClick={() => setSelected(r.id)}>{v}</button> },
            { key: 'kind', label: 'Type', render: (v) => <span className="pill">{v}</span> },
            { key: 'rows', label: 'Rows' },
            { key: 'id', label: '', render: (id) => <button className="btn-icon" title="Delete" onClick={() => remove(id)}>✕</button> },
          ]}
          rows={datasets} empty="No files yet."
        />
      </section>

      {preview && (
        <section className="card">
          <div className="card-head"><h3>{preview.name}</h3><span className="muted small">{preview.rows > 50 ? `first 50 of ${number(preview.rows)} rows` : `${number(preview.rows)} rows`}</span></div>
          <p className="small muted">Columns Aankdo recognised: {Object.entries(preview.recognised).map(([k, v]) => `${ROLE_LABELS[k] || k} → ${v}`).join(' · ') || 'none'}</p>
          <DataTable columns={preview.table.columns} rows={preview.table.rows} />
        </section>
      )}
    </div>
  )
}
