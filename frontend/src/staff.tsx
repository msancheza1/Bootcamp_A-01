import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { api, date, errorText, label, money, type Quote, type Row, type User, useApi } from './api'
import { DataTable, display, Feedback, Page, Status } from './components'

const states = ['pendiente', 'enviada', 'ganada', 'perdida']
type Column = [string, string, ((value: unknown, row: Row) => ReactNode)?]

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
  return <Page title="Acceso al equipo">
    <Feedback error={error} />
    <form className="panel form-grid narrow" onSubmit={submit}>
      <label>Usuario<input name="username" required maxLength={80} autoComplete="username" /></label>
      <label>Contraseña<input name="password" type="password" required maxLength={160} autoComplete="current-password" /></label>
      <button className="button" disabled={pending}>{pending ? 'Ingresando…' : 'Ingresar'}</button>
    </form>
  </Page>
}

export function Inbox() {
  const [query, setQuery] = useState('')
  const [offset, setOffset] = useState(0)
  const { data, error } = useApi<Quote[]>(`/quotations?${query}&offset=${offset}`)
  return <Page title="Bandeja de cotizaciones">
    <form className="filters" onSubmit={event => {
      event.preventDefault()
      const values = new FormData(event.currentTarget)
      const query = new URLSearchParams()
      values.forEach((value, key) => { if (value) query.set(key, String(value)) })
      setOffset(0); setQuery(String(query))
    }}>
      <label>Cliente<input name="customer" /></label>
      <label>Estado<select name="status"><option value="">Todos</option>{states.map(item => <option key={item}>{item}</option>)}</select></label>
      <label>Urgencia<select name="urgency"><option value="">Todas</option>{['baja', 'media', 'alta'].map(item => <option key={item}>{item}</option>)}</select></label>
      <label>Canal<select name="channel"><option value="">Todos</option>{['web', 'whatsapp', 'instagram', 'tienda', 'otro'].map(item => <option key={item}>{item}</option>)}</select></label>
      <button className="button">Filtrar</button>
    </form>
    <Feedback error={error} loading={!error && !data} />
    {data && <><DataTable rows={data} columns={[
      ['name', 'Cliente', (value, row) => <Link to={`/bandeja/${row.id}`}>{String(value)}</Link>],
      ['sku', 'Repuesto'], ['quantity', 'Cantidad'], ['status', 'Estado', value => <Status value={String(value)} />],
      ['urgency', 'Urgencia'], ['total_cop', 'Total'], ['created_at', 'Fecha', value => date(String(value))],
    ]} /><div className="actions">
      {offset > 0 && <button className="button secondary" onClick={() => setOffset(offset - 100)}>Anterior</button>}
      {data.length === 100 && <button className="button secondary" onClick={() => setOffset(offset + 100)}>Siguiente</button>}
    </div></>}
  </Page>
}

export function StaffDetail() {
  const { id } = useParams()
  const path = `/quotations/${id}`
  const { data, error, reload } = useApi<Quote>(path)
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>, operation: 'respond' | 'close') {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    if (operation === 'close' && !window.confirm('¿Confirmas el cierre de esta cotización?')) return
    setBusy(true); setProblem('')
    try { await api(`${path}/${operation}`, { method: 'PATCH', data: values }); reload() }
    catch (failure) { setProblem(errorText(failure)) }
    finally { setBusy(false) }
  }
  return <Page title="Detalle de la cotización"><Feedback error={error || problem} loading={!data && !error} />
    {data && <>
      <section className="panel detail">
        <div><Status value={data.status} /><h2>{data.name}</h2><p>{data.email} · {data.phone}</p>
          <p>{data.sku} · {data.quantity} unidades{data.total_cop === null ? '' : ` · ${money(data.total_cop)}`}</p>
          {data.observation && <p className="response-text">{data.observation}</p>}
          {data.close_reason && <p>Motivo de cierre · {data.close_reason}</p>}
        </div>
        {data.status === 'pendiente' && <form className="form-grid narrow" onSubmit={event => submit(event, 'respond')}>
          <label>Respuesta para el cliente<textarea name="response" rows={5} minLength={3} maxLength={1200}
            defaultValue={data.draft ?? ''} required /></label>
          <p>{data.draft ? `Borrador de Gemini · urgencia ${data.urgency}` : 'Redacta una respuesta para el cliente.'}</p>
          <button className="button" disabled={busy}>Confirmar respuesta</button>
        </form>}
        {!['ganada', 'perdida'].includes(data.status) && <form className="form-grid narrow" onSubmit={event => submit(event, 'close')}>
          <label>Resultado<select name="status"><option value="perdida">Perdida</option>
            {data.status === 'enviada' && <option value="ganada">Ganada</option>}</select></label>
          <label>Motivo<textarea name="reason" rows={2} minLength={3} maxLength={500} required /></label>
          <button className="button secondary" disabled={busy}>Cerrar cotización</button>
        </form>}
      </section>
      <h2>Entregas</h2><DataTable rows={data.deliveries ?? []} columns={[
        ['kind', 'Tipo', value => label(String(value))], ['status', 'Estado', value => <Status value={String(value)} />],
        ['variant', 'Variante'], ['at', 'Actualización', value => date(String(value))],
      ]} />
      <h2>Historial</h2><DataTable rows={data.history ?? []} columns={[
        ['action', 'Acción', value => label(String(value))], ['actor', 'Usuario'], ['at', 'Fecha', value => date(String(value))],
      ]} />
    </>}
  </Page>
}

export function Dashboard() {
  const { data, error } = useApi<Row[]>('/reports/kpis')
  const selected = ['tiempo_respuesta_mediana_min', 'tasa_cierre', 'respuestas_automaticas']
  return <Page title="Panel de gerencia" intro="Consulta los indicadores del flujo comercial y gestiona precios, inventario y campañas.">
    <Feedback error={error} loading={!data && !error} />
    <div className="cards">{data?.filter(row => selected.includes(String(row.indicador))).map(row =>
      <article className="product-card" key={String(row.indicador)}>
        <h2>{metricNames[String(row.indicador)]}</h2><strong>{formatMetric(row.actual, row)}</strong>
        <p>Línea base · {formatMetric(row.linea_base, row)}</p>
      </article>)}</div>
    <div className="actions"><Link className="button" to="/gestion/indicadores">Ver indicadores</Link>
      <Link className="button secondary" to="/inventario">Inventario</Link></div>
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
    'conversion_por_segmento', 'conversion_recordatorio_ab'].includes(String(row.indicador))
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
    ['diferencia', 'Diferencia'], ['stock', 'Operativo'], ['stock_minimo', 'Mínimo'], ['punto_reorden', 'Reorden'], ['alerta', 'Alerta'],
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
  const { data, error } = useApi<Row[]>(config.path)
  return <Page title={config.title}><Feedback error={error} loading={!data && !error} />
    {kind === 'inventario' && <div className="actions"><Link to="/inventario/movimientos">Ver movimientos →</Link></div>}
    {kind === 'campanas' && <p className="intro">El escenario de inversión mantiene constantes los ingresos históricos.</p>}
    {data && <DataTable rows={data} columns={config.columns} />}
  </Page>
}

export function Commercial() {
  const { data, error, reload } = useApi<{ rules: Row[]; offers: Row[] }>('/commercial')
  const { data: inventory, error: inventoryError, reload: refreshInventory } = useApi<Row[]>('/inventory')
  const [state, setState] = useState({ busy: false, error: '', message: '' })
  async function submit(event: FormEvent<HTMLFormElement>, operation: 'price' | 'rule' | 'offer') {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(form)
    const request = operation === 'price'
      ? { path: `/products/${values.sku}/price`, method: 'PATCH', data: { price_cop: Number(values.price_cop) } }
      : operation === 'rule'
        ? { path: `/commercial/rules/${values.segment}`, method: 'PUT', data: {
          discount_bps: Math.round(Number(values.discount) * 100), margin_bps: Math.round(Number(values.margin) * 100),
        } }
        : { path: '/commercial/offers', method: 'POST', data: {
          name: values.name, sku: values.sku || null, discount_bps: Math.round(Number(values.discount) * 100),
          starts_at: new Date(`${values.start}-05:00`).toISOString(), ends_at: new Date(`${values.end}-05:00`).toISOString(),
        } }
    if (!window.confirm('¿Confirmas este cambio comercial?')) return
    setState({ busy: true, error: '', message: '' })
    try {
      await api(request.path, request)
      setState({ busy: false, error: '', message: 'Cambio guardado.' }); reload(); refreshInventory()
    } catch (failure) { setState({ busy: false, error: errorText(failure), message: '' }) }
  }
  return <Page title="Precios y ofertas">
    <Feedback error={state.error || error || inventoryError} message={state.message} loading={!error && !data} />
    <div className="cards">
      <form className="panel form-grid narrow" onSubmit={event => submit(event, 'price')}>
        <h2>Actualizar precio</h2>
        <label>Referencia<select name="sku" required>{inventory?.map(row =>
          <option key={String(row.sku)} value={String(row.sku)}>{String(row.producto)} · {money(Number(row.price_cop))}</option>)}</select></label>
        <label>Precio en COP<input name="price_cop" type="number" min={1} step={1} required /></label>
        <button className="button" disabled={state.busy}>Guardar precio</button>
      </form>
      <form className="panel form-grid narrow" onSubmit={event => submit(event, 'rule')}>
        <h2>Regla comercial</h2>
        <label>Segmento<select name="segment">{['particular', 'taller', 'sin_segmento'].map(value =>
          <option key={value} value={value}>{label(value)}</option>)}</select></label>
        <label>Descuento (%)<input name="discount" type="number" min={0} max={99.99} step={0.01} required /></label>
        <label>Margen mínimo (%)<input name="margin" type="number" min={0} max={99.99} step={0.01} required /></label>
        <button className="button" disabled={state.busy}>Guardar regla</button>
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
      ['starts_at', 'Inicio', value => date(`${value}Z`)], ['ends_at', 'Fin', value => date(`${value}Z`)],
    ]} /></>}
  </Page>
}
