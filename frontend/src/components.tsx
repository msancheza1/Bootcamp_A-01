import type { ReactNode } from 'react'
import { label, money, type Row } from './api'

export function Feedback({ error, loading, message }: { error?: string; loading?: boolean; message?: string }) {
  if (error) return <p className="feedback error" role="alert">{error}</p>
  if (loading || message) return <p className="feedback" role="status">{loading ? 'Cargando…' : message}</p>
  return null
}

export function Page({ title, intro, children }: { title: string; intro?: string; children: ReactNode }) {
  return <section className="page"><h1>{title}</h1>{intro && <p className="intro">{intro}</p>}{children}</section>
}

export function Status({ value }: { value: string }) {
  return <span className={`status status-${value}`}>{label(value)}</span>
}

export function DataTable({ rows, columns }: {
  rows: Row[]; columns: [string, string, ((value: unknown, row: Row) => ReactNode)?][]
}) {
  if (!rows.length) return <Feedback message="Sin datos" />
  return <div className="table-scroll"><table><thead><tr>
    {columns.map(([key, title]) => <th key={key} scope="col">{title}</th>)}
  </tr></thead><tbody>{rows.map((row, index) => <tr key={String(row.id ?? row.sku ?? row.cliente_id ?? index)}>
    {columns.map(([key, , render]) => <td key={key}>{render ? render(row[key], row) : display(row[key], key)}</td>)}
  </tr>)}</tbody></table></div>
}

export function display(value: unknown, key = ''): ReactNode {
  if (value === null || value === undefined || value === '') return 'Sin datos'
  if (typeof value === 'boolean') return value ? 'Sí' : 'No'
  if (typeof value === 'number' && key.includes('cop')) return money(value)
  if (typeof value === 'object') return Object.entries(value).map(([name, item]) =>
    <span className="cell-line" key={name}>{label(name)} · {String(display(item))}</span>)
  return String(value)
}
