import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { Activity, AlertTriangle, ArrowLeft, ArrowRight, ArrowUpRight, Boxes, CheckCircle2, Clock3, Columns3,
  FileText, History, LayoutList, LockKeyhole, Mail, Package, RefreshCw, Search, Sparkles, TrendingUp, XCircle } from 'lucide-react'
import { api, date, errorText, label, money, quoteLines, type Product, type Quote, type Row, type User, useApi } from './api'
import { ConfirmDialog, DataTable, display, EmptyState, Feedback, Page, Status, useToast } from './components'
import { normalize, useDebounced } from './catalog-search'
import { communicationText } from './customer'

const states = [
  { key: 'pendiente', label: 'Pendientes', icon: Clock3 },
  { key: 'enviada', label: 'Emitidas', icon: FileText },
  { key: 'ganada', label: 'Ganadas', icon: CheckCircle2 },
  { key: 'perdida', label: 'Perdidas', icon: XCircle },
]
type Column = [string, string, ((value: unknown, row: Row) => ReactNode)?]

function useQuotations() {
  const [result, setResult] = useState<{ data?: Quote[]; error?: string }>({})
  const [version, setVersion] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      const quotes = new Map<string, Quote>()
      for (let offset = 0; ; offset += 100) {
        const page = await api<Quote[]>(`/quotations?offset=${offset}`, { signal: controller.signal })
        const previous = quotes.size
        page.forEach(quote => quotes.set(quote.id, quote))
        if (page.length < 100 || previous === quotes.size) break
      }
      if (!controller.signal.aborted) setResult({ data: [...quotes.values()] })
    }
    load().catch(error => {
      if (!controller.signal.aborted) setResult(previous => ({ ...previous, error: errorText(error) }))
    })
    return () => controller.abort()
  }, [version])
  return { ...result, reload: () => setVersion(value => value + 1) }
}

function countsFor(quotes?: Quote[]) {
  return states.map(state => ({ ...state, count: quotes?.filter(quote => quote.status === state.key).length }))
}

function quoteReferences(quote: Quote) {
  return quoteLines(quote).map(line => line.sku).join(', ')
}

function quoteUnits(quote: Quote) {
  return quoteLines(quote).reduce((total, line) => total + line.quantity, 0)
}

export function Login({ user, onChange }: { user?: User; onChange: () => void }) {
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  if (user) return <Navigate to={user.role === 'gerencia' ? '/gestion' : '/bandeja'} replace />
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(''); setPending(true)
    try {
      const data = Object.fromEntries(new FormData(event.currentTarget))
      const result = await api<{ access_token: string; role: string }>('/auth/login', { method: 'POST', data })
      sessionStorage.setItem('carsystem-session', result.access_token)
      onChange()
      navigate(result.role === 'gerencia' ? '/gestion' : '/bandeja')
    } catch (failure) { setError(errorText(failure)) }
    finally { setPending(false) }
  }
  return <Page title="Acceso al equipo" className="lookup-page" intro="Ingresa al portal con tu cuenta de asesor o gerencia.">
    <Feedback error={error} />
    <form className="panel lookup-panel" onSubmit={submit}>
      <div className="lookup-icon"><LockKeyhole size={24} /></div>
      <label>Usuario<input name="username" required maxLength={80} autoComplete="username" /></label>
      <label>Contraseña<input name="password" type="password" required maxLength={160} autoComplete="current-password" /></label>
      <button className="button" disabled={pending}>{pending ? 'Ingresando…' : 'Ingresar'}</button>
    </form>
  </Page>
}

export function Inbox() {
  const [input, setInput] = useState('')
  const [state, setState] = useState('')
  const [urgency, setUrgency] = useState('')
  const [channel, setChannel] = useState('')
  const [mode, setMode] = useState<'tabla' | 'kanban'>('tabla')
  const phrase = normalize(useDebounced(input))
  const { data, error, reload } = useQuotations()
  const filtered = data?.filter(quote => (!state || quote.status === state) && (!urgency || quote.urgency === urgency) &&
    (!channel || quote.channel === channel) && (!phrase || normalize(quote.name ?? '').includes(phrase) ||
      quoteLines(quote).some(line => normalize(line.sku).replaceAll(' ', '').includes(phrase.replaceAll(' ', '')))))
  return <Page title="Bandeja de cotizaciones" intro="Prioriza solicitudes, revisa respuestas y registra el cierre de cada cotización."
    action={<Link className="button" to="/cotizar">Nueva solicitud <ArrowUpRight size={18} /></Link>}>
    <div className="stat-grid">{countsFor(data).map(({ key, label, count, icon: Icon }) =>
      <button type="button" className={`stat-tile ${state === key ? 'selected' : ''}`} key={key}
        aria-pressed={state === key} onClick={() => setState(state === key ? '' : key)}>
        <span className={`stat-icon tone-${key}`}><Icon size={21} /></span><span>{label}<strong>{count ?? '—'}</strong></span>
      </button>)}</div>
    <div className="admin-toolbar">
      <label className="icon-input"><Search size={18} /><input type="search" placeholder="Buscar cliente o referencia"
        aria-label="Buscar cliente o referencia" value={input} onChange={event => setInput(event.target.value)} /></label>
      <select aria-label="Estado" value={state} onChange={event => setState(event.target.value)}>
        <option value="">Todos los estados</option>{states.map(item => <option key={item.key} value={item.key}>{item.label}</option>)}
      </select>
      <select aria-label="Urgencia" value={urgency} onChange={event => setUrgency(event.target.value)}>
        <option value="">Todas las urgencias</option><option value="alta">Urgencia alta</option><option value="media">Urgencia media</option><option value="baja">Urgencia baja</option>
      </select>
      <select aria-label="Canal" value={channel} onChange={event => setChannel(event.target.value)}>
        <option value="">Todos los canales</option>{['web', 'whatsapp', 'instagram', 'tienda', 'otro'].map(item => <option key={item}>{item}</option>)}
      </select>
      <div className="view-switch" aria-label="Vista de cotizaciones">
        <button type="button" aria-pressed={mode === 'tabla'} onClick={() => setMode('tabla')}><LayoutList size={17} /> Tabla</button>
        <button type="button" aria-pressed={mode === 'kanban'} onClick={() => setMode('kanban')}><Columns3 size={17} /> Kanban</button>
      </div>
      <button type="button" className="icon-button" title="Actualizar bandeja" aria-label="Actualizar bandeja" onClick={reload}><RefreshCw size={17} /></button>
    </div>
    <Feedback error={error} loading={!error && !data} />
    {filtered && <p className="result-count" role="status">{filtered.length} {filtered.length === 1 ? 'cotización' : 'cotizaciones'}</p>}
    {filtered?.length === 0 && <EmptyState title="No hay cotizaciones para mostrar"><p>{data?.length ? 'Cambia los filtros o prueba otra búsqueda.' : 'Las solicitudes registradas aparecerán aquí.'}</p></EmptyState>}
    {filtered && filtered.length > 0 && (mode === 'tabla' ? <DataTable rows={filtered} columns={[
      ['name', 'Cliente'], ['sku', 'Referencias', (_, row) => quoteReferences(row as Quote)],
      ['quantity', 'Unidades', (_, row) => quoteUnits(row as Quote)],
      ['status', 'Estado', value => <Status value={String(value)} />],
      ['urgency', 'Urgencia', value => value ? <Status value={String(value)} /> : '—'],
      ['total_cop', 'Total'], ['created_at', 'Fecha', value => date(String(value))],
      ['id', 'Acción', value => <Link className="text-link" to={`/bandeja/${value}`}>Abrir <ArrowRight size={15} /></Link>],
    ]} /> : <div className="kanban">{states.filter(item => !state || item.key === state).map(item => {
      const quotes = filtered.filter(quote => quote.status === item.key)
      return <section className={`kanban-column tone-${item.key}`} key={item.key}>
        <h2>{item.label}<span>{quotes.length}</span></h2>
        {quotes.length === 0 && <p className="muted">Sin cotizaciones</p>}
        {quotes.map(quote => <article key={quote.id}>
          <strong>{quote.name}</strong><span>{quoteReferences(quote)} · {quoteUnits(quote)} uds.</span>
          {quote.urgency && <Status value={quote.urgency} />}
          <Link className="text-link" to={`/bandeja/${quote.id}`}>Abrir cotización <ArrowRight size={15} /></Link>
        </article>)}
      </section>
    })}</div>)}
  </Page>
}

export function StaffDetail() {
  const { id } = useParams()
  const path = `/quotations/${id}`
  const { data, error, reload, loading } = useApi<Quote>(path)
  const toast = useToast()
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const [dialog, setDialog] = useState<{ operation: 'respond' | 'close'; values: Record<string, FormDataEntryValue> }>()
  const [draftEdit, setDraftEdit] = useState<string>()
  const [outcome, setOutcome] = useState('perdida')
  async function save() {
    if (!dialog) return
    const { operation, values } = dialog
    setDialog(undefined)
    setBusy(true); setProblem('')
    try {
      await api(`${path}/${operation}`, { method: 'PATCH', data: values })
      toast(operation === 'respond' ? 'Respuesta confirmada.' : 'Cierre registrado.')
      reload()
    }
    catch (failure) { setProblem(errorText(failure)) }
    finally { setBusy(false) }
  }
  function confirm(event: FormEvent<HTMLFormElement>, operation: 'respond' | 'close') {
    event.preventDefault()
    setDialog({ operation, values: Object.fromEntries(new FormData(event.currentTarget)) })
  }
  const aiState = ({ pendiente: 'Procesando', gemini: 'Borrador generado', manual: 'Gestión manual', no_aplica: 'No aplica' })
    [data?.ai_status as 'pendiente' | 'gemini' | 'manual' | 'no_aplica'] ?? 'Sin información'
  return <Page title="Detalle de la cotización" intro={data ? `Registrada el ${date(data.created_at)}` : undefined}
    action={<Link className="text-link" to="/bandeja"><ArrowLeft size={17} /> Volver a la bandeja</Link>}>
    <Feedback error={error || problem} loading={loading && !data} />
    {data && <>
      <div className="workspace-grid">
        <section className="panel workspace-panel">
          <header className="section-heading"><h2>Cliente y solicitud</h2><Status value={data.status} /></header>
          <dl className="spec-list">
            <div><dt>Cliente</dt><dd>{data.name}</dd></div><div><dt>Correo</dt><dd>{data.email}</dd></div>
            <div><dt>Teléfono</dt><dd>{data.phone}</dd></div><div><dt>Tipo de cliente</dt><dd>{data.segment || 'Sin datos'}</dd></div>
            <div><dt>Urgencia</dt><dd>{data.urgency ? <Status value={data.urgency} /> : 'Sin clasificar'}</dd></div>
            {data.expires_at && <div><dt>Vigencia</dt><dd>{date(data.expires_at)}</dd></div>}
          </dl>
          {data.observation && <div className="callout response-text"><div><strong>Observaciones</strong><p>{data.observation}</p></div></div>}
          {data.close_reason && <div className="callout"><div><strong>Motivo de cierre</strong><p>{data.close_reason}</p></div></div>}
        </section>
        <QuoteStock key={data.closed_at ?? 'abierta'} data={data} busy={busy} outcome={outcome} setOutcome={setOutcome}
          onClose={event => confirm(event, 'close')} />
        <section className="panel workspace-panel">
          <header className="section-heading"><h2><Sparkles size={20} /> Respuesta al cliente</h2>
            <button className="button secondary small" type="button" disabled={loading} onClick={reload}><RefreshCw size={16} /> Actualizar borrador</button></header>
          <div className="ai-status"><strong>Gemini</strong><span>{aiState}</span></div>
          {data.draft && <blockquote className="callout response-text">{data.draft}</blockquote>}
          {data.status === 'pendiente' && <form className="inline-form" onSubmit={event => confirm(event, 'respond')}>
            <label>Respuesta para el cliente<textarea name="response" rows={5} minLength={3} maxLength={1200}
              value={draftEdit ?? data.draft ?? ''} onChange={event => setDraftEdit(event.target.value)} required /></label>
            <button className="button" disabled={busy}>Confirmar respuesta</button>
          </form>}
          {data.response && <div className="callout response-text"><div><strong>Respuesta confirmada</strong><p>{data.response}</p></div></div>}
        </section>
        <section className="panel workspace-panel">
          <header className="section-heading"><h2><Mail size={20} /> Comunicaciones</h2></header>
          {data.deliveries?.length ? <ul className="activity-list">{[...data.deliveries].reverse().map(event =>
            <li key={event.event_id}><Mail size={17} /><div><strong>{label(event.kind)}{event.variant && ` · Variante ${event.variant}`}</strong>
              <small>{communicationText(event.status)} · {date(event.at)}</small>
              <small>Evento de Make: <code>{event.event_id}</code></small></div><Status value={event.status} /></li>)}</ul> :
            <EmptyState title="Sin comunicaciones registradas" />}
        </section>
        <section className="panel workspace-panel workspace-wide">
          <header className="section-heading"><h2><History size={20} /> Historial de actividad</h2></header>
          {data.history?.length ? <ul className="activity-list">{[...data.history].reverse().map((event, index) =>
            <li key={`${event.at}-${index}`}><Activity size={17} /><div><strong>{label(event.action)}</strong>
              <small>{event.actor} · {date(event.at)}</small></div></li>)}</ul> : <EmptyState title="Sin actividad registrada" />}
        </section>
      </div>
    </>}
    {dialog && <ConfirmDialog title={dialog.operation === 'close' ? 'Confirmar cierre' : 'Confirmar respuesta'}
      label={dialog.operation === 'close' ? 'Registrar cierre' : 'Enviar a comunicaciones'}
      onCancel={() => setDialog(undefined)} onConfirm={save}>
      <p>{dialog.operation === 'respond' ? 'La respuesta confirmada pasará a la cola de comunicaciones.' :
        dialog.values.status === 'ganada' ? 'La venta solo se registrará si FastAPI confirma que todavía hay stock suficiente.' :
          'La cotización se cerrará como perdida. Su stock no se descontará.'}</p>
    </ConfirmDialog>}
  </Page>
}

function QuoteStock({ data, busy, outcome, setOutcome, onClose }: {
  data: Quote; busy: boolean; outcome: string; setOutcome: (value: string) => void; onClose: (event: FormEvent<HTMLFormElement>) => void
}) {
  const catalog = useApi<Product[]>('/products')
  const lines = quoteLines(data).map(line => {
    const product = catalog.data?.find(item => item.sku === line.sku)
    return { ...line, product, missing: product ? Math.max(0, line.quantity - product.stock) : undefined }
  })
  const missing = lines.reduce((sum, line) => sum + (line.missing ?? 0), 0)
  const closed = ['ganada', 'perdida'].includes(data.status)
  const current = data.expires_at && Date.parse(data.expires_at) > Date.now()
  const canSell = !catalog.loading && !catalog.error && lines.every(line => line.missing === 0) &&
    current && data.status === 'enviada'
  return <section className="panel workspace-panel">
    <header className="section-heading"><h2><Package size={20} /> Repuestos y existencias</h2>
      <button className="icon-button" aria-label="Actualizar existencias" title="Actualizar existencias" type="button"
        disabled={catalog.loading} onClick={catalog.reload}><RefreshCw size={17} /></button></header>
    <div className="staff-quote-lines">{lines.map(line => <section className="staff-quote-line" key={line.sku}>
      <h3>{line.product?.producto ?? line.sku}</h3>
      <p className="muted">{line.sku}{line.unit_price_cop !== null && ` · ${money(line.unit_price_cop)} c/u`}</p>
      <dl className="inline-stats"><div><dt>Solicitadas</dt><dd>{line.quantity}</dd></div>
        <div><dt>Disponibles</dt><dd>{line.product?.stock ?? '—'}</dd></div>
        <div className={line.missing ? 'line-shortage' : ''}><dt>Faltantes</dt><dd>{line.missing ?? '—'}</dd></div></dl>
      {line.subtotal_cop !== null && <p className="line-subtotal">Subtotal <strong>{money(line.subtotal_cop)}</strong></p>}
    </section>)}</div>
    <div className="summary-total"><span>Total cotizado</span>
      <strong>{data.total_cop === null ? 'Pendiente' : money(data.total_cop)}</strong></div>
    <Feedback error={catalog.error} />
    {!closed && !!missing && <div className="callout warning"><AlertTriangle size={20} /><p>Faltan {missing} unidades. La venta no puede confirmarse con el stock actual.</p></div>}
    {!closed && data.status === 'enviada' && !current && <div className="callout warning"><AlertTriangle size={20} /><p>La cotización ya no está vigente.</p></div>}
    {!closed && <form className="inline-form" onSubmit={onClose}>
      <label>Resultado<select name="status" value={outcome} onChange={event => setOutcome(event.target.value)}>
        <option value="perdida">Perdida</option><option value="ganada" disabled={!canSell}>Ganada</option>
      </select></label>
      <label>Motivo<textarea name="reason" rows={2} minLength={3} maxLength={500} required /></label>
      <button className="button secondary" disabled={busy || (outcome === 'ganada' && !canSell)}>Cerrar cotización</button>
    </form>}
  </section>
}

export function Dashboard() {
  const kpis = useApi<Row[]>('/reports/kpis')
  const inventory = useApi<Row[]>('/inventory')
  const history = useApi<Row[]>('/audit')
  const quotes = useQuotations()
  const kpiIcons = { tiempo_respuesta_mediana_min: Clock3, tasa_cierre: TrendingUp, respuestas_automaticas: Sparkles }
  const alerts = inventory.data?.filter(row => row.alerta)
  const counts = countsFor(quotes.data)
  const max = Math.max(...counts.map(item => item.count ?? 0))
  return <Page title="Resumen de gerencia" intro="Indicadores operativos, actividad reciente y existencias que requieren atención."
    action={<Link className="button secondary" to="/gestion/indicadores">Ver indicadores <ArrowUpRight size={17} /></Link>}>
    <Feedback error={kpis.error} loading={kpis.loading && !kpis.data} />
    <div className="kpi-grid">{kpis.data?.filter(row => String(row.indicador) in kpiIcons).map(row => {
      const Icon = kpiIcons[String(row.indicador) as keyof typeof kpiIcons]
      return <article className="panel kpi-tile" key={String(row.indicador)}>
        <span className="stat-icon"><Icon size={20} /></span>
        <h2>{metricNames[String(row.indicador)]}</h2><strong>{formatMetric(row.actual, row)}</strong>
        <p>Histórico · {formatMetric(row.linea_base, row)}</p>
      </article>
    })}</div>
    <div className="workspace-grid">
      <section className="panel workspace-panel">
        <header className="section-heading"><h2>Cotizaciones operativas</h2><Link className="text-link" to="/bandeja">Abrir bandeja <ArrowRight size={16} /></Link></header>
        <Feedback error={quotes.error} loading={!quotes.error && !quotes.data} />
        {quotes.data && (max > 0 ? <div className="bar-chart" role="group" aria-label="Cotizaciones por estado">
          {counts.map(({ key, label, count }) => <div className={`chart-row tone-${key}`} key={key}>
            <span>{label}</span><div aria-hidden="true"><i style={{ width: `${100 * (count ?? 0) / max}%` }} /></div><strong>{count}</strong>
          </div>)}</div> : <EmptyState title="Aún no hay cotizaciones operativas" />)}
      </section>
      <section className="panel workspace-panel">
        <header className="section-heading"><h2><AlertTriangle size={19} /> Alertas de inventario</h2><Link className="text-link" to="/inventario">Ver inventario <ArrowRight size={16} /></Link></header>
        <Feedback error={inventory.error} loading={inventory.loading && !alerts} />
        {alerts && (alerts.length ? <ul className="activity-list">{alerts.slice(0, 5).map(row =>
          <li key={String(row.sku)}><Boxes size={18} /><div><strong>{String(row.producto)}</strong><small>{String(row.sku)} · Mínimo {String(row.stock_minimo ?? '—')}</small></div>
            <span className="status status-alta">{String(row.stock)} uds.</span></li>)}</ul> : <EmptyState title="Sin alertas de inventario" />)}
      </section>
      <section className="panel workspace-panel">
        <header className="section-heading"><h2><Activity size={20} /> Actividad reciente</h2><Link className="text-link" to="/gestion/auditoria">Ver auditoría <ArrowRight size={16} /></Link></header>
        <Feedback error={history.error} loading={history.loading && !history.data} />
        {history.data && (history.data.length ? <ul className="activity-list">{history.data.slice(0, 5).map(row =>
          <li key={String(row.id)}><History size={17} /><div><strong>{label(String(row.action))}</strong>
            <small>{String(row.actor)} · {date(String(row.at))}</small></div></li>)}</ul> : <EmptyState title="Sin actividad registrada" />)}
      </section>
      <section className="panel workspace-panel">
        <header className="section-heading"><h2>Acciones rápidas</h2></header>
        <div className="quick-links"><Link to="/gestion/precios">Gestionar precios y ofertas <ArrowUpRight size={17} /></Link>
          <Link to="/gestion/campanas">Revisar campañas <ArrowUpRight size={17} /></Link>
          <Link to="/gestion/segmentos">Consultar clientes y segmentación <ArrowUpRight size={17} /></Link>
          <Link to="/inventario/movimientos">Consultar movimientos <ArrowUpRight size={17} /></Link></div>
      </section>
    </div>
  </Page>
}

const metricNames: Record<string, string> = {
  tiempo_respuesta_mediana_min: 'Mediana de respuesta', respuestas_automaticas: 'Respuestas automáticas',
  tasa_cierre: 'Tasa de cierre', canal_identificado: 'Canal identificado',
  recuperadas_tras_recordatorio: 'Recuperadas tras recordatorio', venta_cruzada: 'Venta cruzada',
  conversion_por_segmento: 'Conversión por segmento', roas_por_campana: 'ROAS por campaña',
  conversion_recordatorio_ab: 'Conversión A/B',
}
function formatMetric(value: unknown, row: Row): ReactNode {
  const percent = ['respuestas_automaticas', 'tasa_cierre', 'canal_identificado',
    'conversion_por_segmento', 'conversion_recordatorio_ab', 'venta_cruzada'].includes(String(row.indicador))
  if (typeof value === 'number' && percent) return new Intl.NumberFormat('es-CO', {
    style: 'percent', maximumFractionDigits: 1,
  }).format(value)
  if (typeof value === 'number' && row.indicador === 'tiempo_respuesta_mediana_min') return `${value} min`
  if (value && typeof value === 'object' && percent) return Object.entries(value).map(([key, item]) =>
    <span className="cell-line" key={key}>{key} · {formatMetric(item, row)}</span>)
  return display(value)
}

const grids: Record<string, { title: string; path: string; columns: Column[] }> = {
  inventario: { title: 'Inventario', path: '/inventory', columns: [
    ['sku', 'Referencia'], ['producto', 'Repuesto'], ['stock_registrado', 'Registrado'], ['stock_fisico', 'Físico inicial'],
    ['diferencia', 'Diferencia'], ['stock', 'Operativo', value => <strong>{String(value)}</strong>],
    ['stock_minimo', 'Mínimo'], ['punto_reorden', 'Reorden'],
    ['alerta', 'Alerta', (value, row) => <Status value={Number(row.stock) === 0 ? 'agotado' : value ? 'bajo_minimo' : 'estable'} />],
  ] },
  movimientos: { title: 'Movimientos de inventario', path: '/inventory/movements', columns: [
    ['sku', 'Referencia'], ['quantity', 'Unidades'], ['actor', 'Usuario'], ['quotation_id', 'Cotización'],
    ['at', 'Fecha', value => date(`${value}Z`)],
  ] },
  indicadores: { title: 'Indicadores', path: '/reports/kpis', columns: [
    ['indicador', 'Indicador', value => metricNames[String(value)]], ['linea_base', 'Línea base', formatMetric],
    ['actual', 'Actual', formatMetric], ['meta', 'Meta'],
  ] },
  campanas: { title: 'Campañas y marketing', path: '/reports/campaigns', columns: [
    ['nombre', 'Campaña'], ['canal', 'Canal'], ['mensajes_recibidos_plataforma', 'Mensajes'],
    ['contactos_registrados', 'Contactos'], ['cotizaciones_con_origen', 'Cotizaciones'],
    ['ventas_con_origen', 'Ventas'], ['inversion_cop', 'Inversión histórica'], ['valor_ventas_con_origen_cop', 'Ingresos históricos'],
    ['roas_historico', 'ROAS histórico'], ['costo_por_venta_cop', 'Costo por venta'],
    ['costo_maximo_por_venta_cop', 'Costo máximo'], ['alerta', 'Alerta ROAS'],
    ['escenario_inversion_reducida_cop', 'Inversión con −20 %'],
    ['escenario_roas_ingresos_constantes', 'ROAS hipotético'], ['actual', 'Atribución actual'],
  ] },
  segmentos: { title: 'Segmentación RFM', path: '/reports/segments', columns: [
    ['cliente_id', 'Cliente'], ['recencia_dias', 'Recencia (días)'], ['frecuencia', 'Compras'],
    ['valor_cop', 'Valor histórico'], ['segmento', 'Segmento'],
  ] },
  auditoria: { title: 'Auditoría', path: '/audit', columns: [
    ['id', 'Registro'], ['actor', 'Usuario'], ['action', 'Acción', value => label(String(value))], ['entity', 'Referencia'],
    ['at', 'Fecha', value => date(`${value}Z`)],
  ] },
}

export function Grid({ kind }: { kind: string }) {
  const config = grids[kind]
  const { data, error, loading } = useApi<Row[]>(config.path)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('')
  const phrase = normalize(useDebounced(search))
  const inventory = kind === 'inventario'
  const rows = inventory ? data?.filter(row =>
    normalize(`${row.sku} ${row.producto}`).includes(phrase) &&
    (filter === 'alerta' ? row.alerta : filter === 'agotado' ? Number(row.stock) === 0 : filter === 'disponible' ? Number(row.stock) > 0 : true)
  ) : data
  return <Page title={config.title} intro={inventory ? 'Consulta el stock operativo junto al inventario histórico y el punto de reorden.' : undefined}
    action={inventory ? <Link className="button secondary" to="/inventario/movimientos"><History size={17} /> Ver movimientos</Link> :
      kind === 'movimientos' ? <Link className="text-link" to="/inventario"><ArrowLeft size={17} /> Volver a inventario</Link> : undefined}>
    <Feedback error={error} loading={loading && !data} />
    {inventory && <>
      <div className="stat-grid inventory-stats">
        <article className="stat-tile"><span className="stat-icon"><Boxes size={21} /></span><span>Referencias<strong>{data?.length ?? '—'}</strong></span></article>
        <article className="stat-tile"><span className="stat-icon tone-pendiente"><AlertTriangle size={21} /></span><span>Con alerta<strong>{data?.filter(row => row.alerta).length ?? '—'}</strong></span></article>
        <article className="stat-tile"><span className="stat-icon tone-perdida"><Package size={21} /></span><span>Agotadas<strong>{data?.filter(row => Number(row.stock) === 0).length ?? '—'}</strong></span></article>
      </div>
      <div className="admin-toolbar">
        <label className="icon-input"><Search size={18} /><input aria-label="Buscar en inventario" type="search" placeholder="Nombre o referencia"
          value={search} onChange={event => setSearch(event.target.value)} /></label>
        <select aria-label="Filtrar existencias" value={filter} onChange={event => setFilter(event.target.value)}>
          <option value="">Todas las existencias</option><option value="alerta">Con alerta</option>
          <option value="agotado">Agotadas</option><option value="disponible">Disponibles</option></select>
        <button className="button secondary small" onClick={() => { setSearch(''); setFilter('') }} disabled={!search && !filter}>Limpiar filtros</button>
      </div>
      {rows && <p className="result-count" role="status">{rows.length} {rows.length === 1 ? 'referencia' : 'referencias'}</p>}
    </>}
    {kind === 'campanas' && <p className="intro">El escenario de inversión mantiene constantes los ingresos históricos.</p>}
    {rows && (inventory && !rows.length ? <EmptyState title="No hay referencias para estos filtros" /> : <DataTable rows={rows} columns={config.columns} />)}
  </Page>
}

export function Commercial() {
  const { data, error, reload } = useApi<{ rules: Row[]; offers: Row[] }>('/commercial')
  const { data: inventory, error: inventoryError, reload: refreshInventory } = useApi<Row[]>('/inventory')
  const toast = useToast()
  const [state, setState] = useState({ busy: false, error: '' })
  const [selectedSku, setSelectedSku] = useState('')
  const [selectedSegment, setSelectedSegment] = useState('particular')
  const [pending, setPending] = useState<{ path: string; method: string; data: unknown; summary: string }>()
  const current = inventory?.find(row => row.sku === selectedSku) ?? inventory?.[0]
  const rule = data?.rules.find(row => row.segment === selectedSegment)
  function submit(event: FormEvent<HTMLFormElement>, operation: 'price' | 'rule' | 'offer') {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    const start = new Date(`${values.start}-05:00`)
    const end = new Date(`${values.end}-05:00`)
    if (operation === 'offer' && !(start < end)) {
      setState({ busy: false, error: 'La oferta debe terminar después de su inicio.' })
      return
    }
    const request = operation === 'price'
      ? { path: `/products/${encodeURIComponent(String(values.sku))}/price`, method: 'PATCH',
        summary: `Nuevo precio de ${values.sku}: ${money(Number(values.price_cop))}.`, data: { price_cop: Number(values.price_cop) } }
      : operation === 'rule'
        ? { path: `/commercial/rules/${values.segment}`, method: 'PUT',
          summary: `Regla de ${label(String(values.segment))}: ${values.discount}% de descuento y ${values.margin}% de margen mínimo.`, data: {
          discount_bps: Math.round(Number(values.discount) * 100), margin_bps: Math.round(Number(values.margin) * 100),
        } }
        : { path: '/commercial/offers', method: 'POST', summary: `${values.name}: ${values.discount}% de descuento.`, data: {
          name: values.name, sku: values.sku || null, discount_bps: Math.round(Number(values.discount) * 100),
          starts_at: start.toISOString(), ends_at: end.toISOString(),
        } }
    setState({ busy: false, error: '' })
    setPending(request)
  }
  async function save() {
    if (!pending) return
    setPending(undefined)
    setState({ busy: true, error: '' })
    try {
      await api(pending.path, pending)
      setState({ busy: false, error: '' }); toast('Cambio comercial guardado.'); reload(); refreshInventory()
    } catch (failure) { setState({ busy: false, error: errorText(failure) }) }
  }
  return <Page title="Precios y ofertas" intro="Actualiza el catálogo, define reglas comerciales y programa descuentos con vigencia.">
    <Feedback error={state.error || error || inventoryError} loading={!error && !data} />
    <div className="commercial-grid">
      <form className="panel form-grid narrow" onSubmit={event => submit(event, 'price')}>
        <h2>Actualizar precio</h2>
        <label>Referencia<select name="sku" value={String(current?.sku ?? '')} onChange={event => setSelectedSku(event.target.value)} required>
          {inventory?.map(row => <option key={String(row.sku)} value={String(row.sku)}>{String(row.producto)} · {String(row.sku)}</option>)}</select></label>
        {current && <p className="field-context">Precio actual · {money(Number(current.price_cop))}<br />Costo registrado · {money(Number(current.cost_cop))}</p>}
        <label>Precio en COP<input name="price_cop" type="number" min={1} max={1000000000} step={1} required /></label>
        <button className="button" disabled={state.busy || !current}>Guardar precio</button>
      </form>
      <form className="panel form-grid narrow" onSubmit={event => submit(event, 'rule')}>
        <h2>Regla comercial</h2>
        <label>Segmento<select name="segment" value={selectedSegment} onChange={event => setSelectedSegment(event.target.value)}>{['particular', 'taller', 'sin_segmento'].map(value =>
          <option key={value} value={value}>{label(value)}</option>)}</select></label>
        <label>Descuento (%)<input key={`discount-${selectedSegment}-${rule?.discount_bps}`} name="discount"
          type="number" min={0} max={99.99} step={0.01} defaultValue={rule ? Number(rule.discount_bps) / 100 : ''} required /></label>
        <label>Margen mínimo (%)<input key={`margin-${selectedSegment}-${rule?.margin_bps}`} name="margin"
          type="number" min={0} max={99.99} step={0.01} defaultValue={rule ? Number(rule.margin_bps) / 100 : ''} required /></label>
        <p className="field-context">El precio final de la cotización debe respetar este margen.</p>
        <button className="button" disabled={state.busy || !rule}>Guardar regla</button>
      </form>
      <form className="panel form-grid narrow" onSubmit={event => submit(event, 'offer')}>
        <h2>Nueva oferta</h2>
        <label>Nombre<input name="name" required maxLength={100} /></label>
        <label>Referencia<select name="sku"><option value="">Todas</option>{inventory?.map(row =>
          <option key={String(row.sku)} value={String(row.sku)}>{String(row.sku)}</option>)}</select></label>
        <label>Descuento (%)<input name="discount" type="number" min={0.01} max={99.99} step={0.01} required /></label>
        <label>Inicio, hora de Colombia<input name="start" type="datetime-local" required /></label>
        <label>Fin, hora de Colombia<input name="end" type="datetime-local" required /></label>
        <button className="button" disabled={state.busy}>Crear oferta</button>
      </form>
    </div>
    {data && <><h2>Reglas configuradas</h2><DataTable rows={data.rules} columns={[
      ['segment', 'Segmento', value => label(String(value))],
      ['discount_bps', 'Descuento', value => `${Number(value) / 100}%`],
      ['margin_bps', 'Margen mínimo', value => `${Number(value) / 100}%`],
    ]} /><h2>Ofertas</h2><DataTable rows={data.offers} columns={[
      ['name', 'Nombre'], ['sku', 'Referencia', value => value ? String(value) : 'Todas'],
      ['discount_bps', 'Descuento', value => `${Number(value) / 100}%`],
      ['starts_at', 'Inicio', value => date(String(value))], ['ends_at', 'Fin', value => date(String(value))],
    ]} /></>}
    {pending && <ConfirmDialog title="Confirmar cambio comercial" label="Aplicar cambio" onCancel={() => setPending(undefined)} onConfirm={save}>
      <p>{pending.summary}</p>
    </ConfirmDialog>}
  </Page>
}
