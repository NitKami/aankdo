import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { useSession } from '../App'
import { AgentChart } from '../components/Charts'
import DataTable from '../components/DataTable'

const SUGGESTIONS = [
  'Which 5 items made the most money this month?',
  'Sabse zyada udhaar kiska baaki hai?',
  'Compare this month vs last month by category',
  'Which day of the week is busiest?',
  'Pichhle 3 mahine ka total sale kitna tha?',
  'How much did UPI payments grow since June?',
]

// Render **bold** from the model as real bold text instead of showing asterisks
function RichText({ text }) {
  return String(text).split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part))
}

function AssistantMessage({ m }) {
  const [showTable, setShowTable] = useState(false)
  const [showCode, setShowCode] = useState(false)
  return (
    <div className="msg msg-ai">
      <div className="msg-avatar">✦</div>
      <div className="msg-body">
        <p className="msg-text"><RichText text={m.content} /></p>
        {m.table && <AgentChart chart={m.chart} rows={m.table.rows} />}
        <div className="msg-tools">
          {m.table && <button className="btn-chip" onClick={() => setShowTable(!showTable)}>{showTable ? 'Hide' : 'Show'} table ({m.table.rows.length})</button>}
          {m.code && <button className="btn-chip" onClick={() => setShowCode(!showCode)}>{showCode ? 'Hide' : 'How I worked it out'}</button>}
        </div>
        {showTable && m.table && <DataTable columns={m.table.columns} rows={m.table.rows} />}
        {showCode && m.code && <pre className="code">{m.code}</pre>}
      </div>
    </div>
  )
}

export default function Chat() {
  const { config, user } = useSession()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const endRef = useRef(null)

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

  const ask = async (question) => {
    const q = question.trim()
    if (!q || busy) return
    const history = messages.map((m) => ({ role: m.role, content: m.content }))
    setMessages((ms) => [...ms, { role: 'user', content: q }])
    setInput('')
    setBusy(true)
    try {
      const r = await api('/api/ai/chat', { method: 'POST', body: { question: q, history } })
      setMessages((ms) => [...ms, { role: 'assistant', content: r.answer, table: r.table, chart: r.chart, code: r.code }])
    } catch (e) {
      setMessages((ms) => [...ms, { role: 'assistant', content: `⚠ ${e.message}` }])
    } finally { setBusy(false) }
  }

  if (!config.ai_enabled) {
    return (
      <div className="card empty-state">
        <h2>AI isn’t switched on yet</h2>
        <p>Add a Gemini API key to <code>backend/.env</code> (see README) and restart the server.</p>
      </div>
    )
  }

  return (
    <div className="chat">
      <div className="page-head"><div><h1>Ask Aankdo</h1><p className="muted">English, Hindi or Hinglish. Answers are calculated from your data.</p></div></div>
      <div className="chat-scroll">
        {messages.length === 0 && (
          <div className="chat-intro">
            <p>Namaste {user.name.split(' ')[0]}! Try one of these:</p>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => <button key={s} className="suggestion" onClick={() => ask(s)}>{s}</button>)}
            </div>
          </div>
        )}
        {messages.map((m, i) => m.role === 'user'
          ? <div key={i} className="msg msg-user"><div className="msg-body"><p className="msg-text">{m.content}</p></div></div>
          : <AssistantMessage key={i} m={m} />)}
        {busy && <div className="msg msg-ai"><div className="msg-avatar">✦</div><div className="msg-body typing"><span /><span /><span /></div></div>}
        <div ref={endRef} />
      </div>
      <form className="chat-input" onSubmit={(e) => { e.preventDefault(); ask(input) }}>
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="e.g. Is mahine Diwali ke baad sales kaisa raha?" maxLength={1000} />
        <button className="btn" disabled={busy || !input.trim()}>Ask</button>
      </form>
    </div>
  )
}
