import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend,
} from 'recharts'
import { cell, looksLikeMoney, rupeesShort, shortDate } from '../format'

export const PALETTE = ['#1F2A44', '#E8A317', '#2E7D5B', '#B23A2B', '#5B6C8F', '#C9822B', '#7A9E7E', '#8E5B9F']

const axisTick = { fontSize: 12, fill: '#6B6558' }
const isDate = (v) => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}/.test(v)

function fmtX(v) {
  return isDate(v) ? shortDate(v) : String(v).length > 14 ? `${String(v).slice(0, 13)}…` : v
}

function TooltipBox({ active, payload, label, yKey }) {
  if (!active || !payload?.length) return null
  return (
    <div className="chart-tip">
      <div className="chart-tip-label">{isDate(label) ? shortDate(label) : label}</div>
      {payload.map((p) => (
        <div key={p.dataKey}>{cell(yKey || p.dataKey, p.value)}</div>
      ))}
    </div>
  )
}

export function TrendChart({ data, x = 'date', y = 'amount', height = 260 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="#EAE3D2" vertical={false} />
        <XAxis dataKey={x} tickFormatter={fmtX} tick={axisTick} tickLine={false} axisLine={false} minTickGap={24} />
        <YAxis tickFormatter={looksLikeMoney(y) ? rupeesShort : undefined} tick={axisTick} tickLine={false} axisLine={false} width={64} />
        <Tooltip content={<TooltipBox yKey={y} />} />
        <Line type="monotone" dataKey={y} stroke="#1F2A44" strokeWidth={2.5} dot={false} activeDot={{ r: 5, fill: '#E8A317' }} />
      </LineChart>
    </ResponsiveContainer>
  )
}

export function Bars({ data, x, y, height = 260, horizontal = false, highlightMax = false }) {
  const max = Math.max(...data.map((d) => d[y] ?? 0))
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout={horizontal ? 'vertical' : 'horizontal'} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="#EAE3D2" horizontal={!horizontal} vertical={horizontal} />
        {horizontal ? (
          <>
            <XAxis type="number" tickFormatter={looksLikeMoney(y) ? rupeesShort : undefined} tick={axisTick} tickLine={false} axisLine={false} />
            <YAxis type="category" dataKey={x} tickFormatter={fmtX} tick={axisTick} tickLine={false} axisLine={false} width={120} />
          </>
        ) : (
          <>
            <XAxis dataKey={x} tickFormatter={fmtX} tick={axisTick} tickLine={false} axisLine={false} interval="preserveStartEnd" />
            <YAxis tickFormatter={looksLikeMoney(y) ? rupeesShort : undefined} tick={axisTick} tickLine={false} axisLine={false} width={64} />
          </>
        )}
        <Tooltip content={<TooltipBox yKey={y} />} cursor={{ fill: 'rgba(232,163,23,0.08)' }} />
        <Bar dataKey={y} radius={horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]} maxBarSize={36}>
          {data.map((d, i) => (
            <Cell key={i} fill={highlightMax && d[y] === max ? '#E8A317' : '#1F2A44'} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function Donut({ data, x, y, height = 240 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie data={data} dataKey={y} nameKey={x} innerRadius="55%" outerRadius="85%" paddingAngle={2} stroke="none">
          {data.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
        </Pie>
        <Tooltip content={<TooltipBox yKey={y} />} />
        <Legend iconType="circle" wrapperStyle={{ fontSize: 13 }} />
      </PieChart>
    </ResponsiveContainer>
  )
}

// Renders whatever chart the AI agent asked for
export function AgentChart({ chart, rows }) {
  if (!chart) return null
  const data = rows.filter((r) => typeof r[chart.y] === 'number')
  if (data.length < 2) return null
  return (
    <div className="agent-chart">
      {chart.title && <div className="agent-chart-title">{chart.title}</div>}
      {chart.type === 'line' && <TrendChart data={data} x={chart.x} y={chart.y} height={240} />}
      {chart.type === 'bar' && <Bars data={data.slice(0, 15)} x={chart.x} y={chart.y} height={Math.max(220, Math.min(data.length, 15) * 28)} horizontal={data.length > 6} highlightMax />}
      {chart.type === 'pie' && <Donut data={data.slice(0, 8)} x={chart.x} y={chart.y} />}
    </div>
  )
}
