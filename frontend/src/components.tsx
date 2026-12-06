import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { AlertCircle, CheckCircle2, Inbox, MessageCircle, X } from 'lucide-react'
import { label, money, type Row } from './api'
import { whatsappUrl } from './public-config'

type Notice = { message: string; error: boolean }
const ToastContext = createContext<(message: string, error?: boolean) => void>(() => {})

export function ToastProvider({ children }: { children: ReactNode }) {
  const [notice, setNotice] = useState<Notice>()
  useEffect(() => {
    if (!notice) return
    const timeout = window.setTimeout(() => setNotice(undefined), 4500)
    return () => window.clearTimeout(timeout)
  }, [notice])
  return <ToastContext.Provider value={(message, error = false) => setNotice({ message, error })}>
    {children}
    {notice && <div className={`toast ${notice.error ? 'toast-error' : ''}`} role={notice.error ? 'alert' : 'status'}>
      {notice.error ? <AlertCircle /> : <CheckCircle2 />}<span>{notice.message}</span>
      <button className="icon-button" aria-label="Cerrar aviso" onClick={() => setNotice(undefined)}><X /></button>
    </div>}
  </ToastContext.Provider>
}

export const useToast = () => useContext(ToastContext)

export function ConfirmDialog({ title, children, label: action, onConfirm, onCancel }: {
  title: string; children: ReactNode; label: string; onConfirm: () => void; onCancel: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  return <dialog ref={dialog} className="confirm-dialog" aria-label={title}
    onCancel={event => { event.preventDefault(); onCancel() }}>
    <h2>{title}</h2><div className="dialog-copy">{children}</div>
    <div className="actions"><button type="button" className="button secondary" autoFocus onClick={onCancel}>Cancelar</button>
      <button type="button" className="button" onClick={onConfirm}>{action}</button></div>
  </dialog>
}

export function WhatsApp({ message = 'Hola, quisiera consultar por un repuesto de Carsystem.', iconOnly = false }: {
  message?: string; iconOnly?: boolean
}) {
  const href = whatsappUrl(message)
  const title = href ? 'Contactar por WhatsApp' : 'WhatsApp aún no está configurado'
  const content = <><MessageCircle size={18} />{!iconOnly && 'WhatsApp'}</>
  if (!href) return <span className="tooltip-anchor" data-tooltip={title} tabIndex={0} aria-label={title}>
    <button type="button" disabled className={iconOnly ? 'icon-button whatsapp' : 'button secondary whatsapp'}>
      {content}
    </button></span>
  return <a className={iconOnly ? 'icon-button whatsapp' : 'button secondary whatsapp'} href={href}
    aria-label={title} title={title} target="_blank" rel="noopener noreferrer">{content}</a>
}

export function EmptyState({ title = 'Sin datos', children }: { title?: string; children?: ReactNode }) {
  return <div className="empty-state"><Inbox aria-hidden="true" /><h3>{title}</h3>{children}</div>
}

export function Skeleton({ count = 1, cards = false }: { count?: number; cards?: boolean }) {
  return <div className={cards ? 'skeleton-grid' : 'skeleton-stack'} role="status" aria-label="Cargando">
    {Array.from({ length: count }, (_, index) => <div key={index} className={cards ? 'skeleton skeleton-card' : 'skeleton'} />)}
  </div>
}

export function Feedback({ error, loading, message }: { error?: string; loading?: boolean; message?: string }) {
  if (error) return <p className="feedback error" role="alert">{error}</p>
  if (loading) return <Skeleton count={2} />
  if (message) return <p className="feedback" role="status">{message}</p>
  return null
}

export function Page({ title, intro, children, action, className = '' }: {
  title: string; intro?: string; children: ReactNode; action?: ReactNode; className?: string
}) {
  return <section className={`page ${className}`}><header className="page-heading"><div><h1>{title}</h1>
    {intro && <p className="intro">{intro}</p>}</div>{action}</header>{children}</section>
}

export function Status({ value }: { value: string }) {
  const titles: Record<string, string> = {
    enviada: 'Emitida', bajo_minimo: 'Revisar stock', por_confirmar: 'Por confirmar',
    sin_configurar: 'Sin configurar',
  }
  return <span className={`status status-${value}`}>{titles[value] ?? label(value)}</span>
}

export function DataTable({ rows, columns }: {
  rows: Row[]; columns: [string, string, ((value: unknown, row: Row) => ReactNode)?][]
}) {
  if (!rows.length) return <EmptyState />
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
