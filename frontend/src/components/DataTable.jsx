import { cell } from '../format'

export default function DataTable({ columns, rows, maxRows = 50, empty = 'Nothing to show' }) {
  if (!rows?.length) return <p className="muted">{empty}</p>
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>{columns.map((c) => <th key={c.key || c}>{c.label ?? String(c).replaceAll('_', ' ')}</th>)}</tr>
        </thead>
        <tbody>
          {rows.slice(0, maxRows).map((r, i) => (
            <tr key={i}>
              {columns.map((c) => {
                const key = c.key || c
                const v = r[key]
                return (
                  <td key={key} className={typeof v === 'number' ? 'num' : ''}>
                    {c.render ? c.render(v, r) : cell(key, v)}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > maxRows && <p className="muted small">Showing {maxRows} of {rows.length} rows</p>}
    </div>
  )
}
