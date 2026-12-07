import { useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, CheckCircle2, Clipboard, Clock3, FileText, KeyRound, Mail,
  Minus, Package, Plus, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react'
import { api, ApiError, date, errorText, money, quoteLines, type Product, type Quote, useApi } from './api'
import { ConfirmDialog, Feedback, Page, Status, useToast, WhatsApp } from './components'
import { ProductImage, productMessage, quoteLink } from './catalog'
import { lawUrl } from './public-config'

export function ProductDetail() {
  const { sku } = useParams()
  const [params] = useSearchParams()
  const { data: item, error, loading } = useApi<Product>(`/products/${encodeURIComponent(sku ?? '')}`)
  const campaign = params.get('c')
  return <Page title={item?.producto ?? 'Detalle del repuesto'} className="store-detail"
    action={<Link className="text-link" to={`/catalogo${campaign ? `?c=${encodeURIComponent(campaign)}` : ''}`}><ArrowLeft size={17} /> Volver al catálogo</Link>}>
    <Feedback error={error} loading={loading} />
    {item && <article className="panel product-detail">
      <ProductImage product={item} />
      <div className="product-detail-content">
        <span className="product-meta">{item.sku} · {item.categoria}</span>
        <div className="product-price"><strong>{money(item.price_cop)}</strong><span>COP</span></div>
        <div className="stock-line"><Status value={item.stock ? 'disponible' : 'agotado'} /><span>{item.stock} unidades en inventario</span></div>
        <dl className="spec-list">
          <div><dt>Marca y referencia</dt><dd>{[item.marca, item.referencia_fabricante].filter(Boolean).join(' · ') || 'Sin datos'}</dd></div>
          <div><dt>Compatibilidad</dt><dd>{item.compatibilidad || 'Por confirmar con un asesor'}</dd></div>
          <div><dt>Especificación</dt><dd>{item.especificacion || 'Sin datos'}</dd></div>
          <div><dt>Garantía</dt><dd>{item.garantia_meses === null ? 'Consultar al asesor' : `${item.garantia_meses} meses`}</dd></div>
        </dl>
        <div className="actions"><Link className="button" to={quoteLink(item.sku, campaign, params.get('related'))}>
          Solicitar cotización <ArrowRight size={18} /></Link><WhatsApp message={productMessage(item)} /></div>
      </div>
    </article>}
  </Page>
}

function FormBlock({ number, title, children, className = '' }: {
  number: number; title: string; children: ReactNode; className?: string
}) {
  return <section className={`panel form-block ${className}`}><h2><span>{number}</span>{title}</h2>{children}</section>
}

type DraftLine = { id: number; sku: string; quantity: string }
const MAX_LINES = 25
const MAX_QUANTITY = 1000
const validQuantity = (value: string) => /^\d+$/.test(value) && Number(value) >= 1 && Number(value) <= MAX_QUANTITY

function QuoteItem({ item, row, index, choices, setLine, remove, locked, invalid }: {
  item?: Product; row: DraftLine; index: number; choices: Product[]; setLine: (changes: Partial<DraftLine>) => void
  remove?: () => void; locked: boolean; invalid: string[]
}) {
  const { quantity, sku, id } = row
  const units = Number(quantity)
  const fields = { sku: `items.${index}.sku`, quantity: `items.${index}.quantity` }
  const quantityLabel = index === 0 ? 'Cantidad' : `Cantidad del repuesto ${index + 1}`
  return <div className="quote-item" role="group" aria-label={`Repuesto ${index + 1}`}>
    <div className="quote-item-field">
      <label htmlFor={`quote-sku-${id}`}>{index === 0 ? 'Repuesto' : `Repuesto ${index + 1}`}</label>
      {remove && <button type="button" className="icon-button" aria-label={`Quitar repuesto ${index + 1}`}
        title="Quitar repuesto" onClick={remove}><Trash2 size={16} /></button>}
    </div>
    <select id={`quote-sku-${id}`} name={fields.sku} value={sku}
      onChange={event => setLine({ sku: event.target.value })} required disabled={locked}
      autoFocus={id > 0} aria-invalid={invalid.includes(fields.sku) || undefined}
      aria-describedby={invalid.includes(fields.sku) ? `quote-sku-error-${id}` : undefined}>
      <option value="">Selecciona una referencia</option>
      {choices.map(product => <option key={product.sku} value={product.sku}>{product.producto} · {product.sku}</option>)}
    </select>
    {invalid.includes(fields.sku) && <small id={`quote-sku-error-${id}`} className="field-error">Selecciona una referencia.</small>}
    {item && <div className="selected-product"><ProductImage product={item} compact />
      <div><h3>{item.producto}</h3><p>{item.sku}{item.marca ? ` · ${item.marca}` : ''}</p>
        <Status value={item.stock > 0 ? 'disponible' : 'agotado'} /></div>
      <strong>{money(item.price_cop)} <small>COP / unidad</small></strong>
    </div>}
    <div className="quantity-row">
      <label htmlFor={`quote-quantity-${id}`}>{quantityLabel}</label>
      <div className="quantity-control">
        <button type="button" aria-label={index ? `Restar una unidad al repuesto ${index + 1}` : 'Restar una unidad'}
          disabled={units <= 1} onClick={() => setLine({ quantity: String(Math.max(1, Math.ceil(units) - 1)) })}><Minus size={17} /></button>
        <input id={`quote-quantity-${id}`} name={fields.quantity} type="number" required min={1} max={MAX_QUANTITY} step={1}
          value={quantity} aria-invalid={invalid.includes(fields.quantity) || undefined}
          aria-describedby={invalid.includes(fields.quantity) ? `quote-quantity-error-${id}` : undefined}
          onChange={event => setLine({ quantity: event.target.value })} />
        <button type="button" aria-label={index ? `Agregar una unidad al repuesto ${index + 1}` : 'Agregar una unidad'}
          disabled={units >= MAX_QUANTITY}
          onClick={() => setLine({ quantity: String(Math.max(1, Math.min(MAX_QUANTITY, Math.floor(units) + 1))) })}><Plus size={17} /></button>
      </div>
      {item && <span className={units > item.stock ? 'stock-warning' : 'muted'}>
        {units > item.stock ? 'La cantidad requiere revisión de un asesor.' : `${item.stock} disponibles en catálogo`}
      </span>}
    </div>
    {invalid.includes(fields.quantity) && <small id={`quote-quantity-error-${id}`} className="field-error">Ingresa entre 1 y 1.000 unidades.</small>}
  </div>
}

const invalidCopy: Record<string, string> = {
  sku: 'Selecciona una referencia.', quantity: 'Ingresa entre 1 y 1.000 unidades.',
  name: 'Escribe un nombre de al menos dos caracteres.', email: 'Escribe un correo válido.',
  phone: 'Ingresa un teléfono válido de 7 a 25 caracteres.', data_consent: 'Debes autorizar el tratamiento para continuar.',
  observation: 'Usa hasta 1.000 caracteres.',
}

export function QuoteForm() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const toast = useToast()
  const { data: products, error, loading } = useApi<Product[]>('/products')
  const [formError, setFormError] = useState('')
  const [invalid, setInvalid] = useState<string[]>([])
  const [pending, setPending] = useState(false)
  const [lines, setLines] = useState<DraftLine[]>([{ id: 0, sku: params.get('sku') ?? '', quantity: '1' }])
  const nextLineId = useRef(1)
  const related = params.get('related')
  const selected = lines.map(row => ({ row, item: products?.find(product => product.sku === row.sku) }))
  const canAdd = Boolean(products?.length && lines.length < Math.min(MAX_LINES, products.length))
  const validLines = selected.every(({ item, row }) => item && validQuantity(row.quantity))
  const total = selected.reduce((sum, { item, row }) => sum + (item?.price_cop ?? 0) * Number(row.quantity), 0)
  function updateLine(id: number, changes: Partial<DraftLine>) {
    setLines(current => current.map(row => row.id === id ? { ...row, ...changes } : row))
  }
  function fieldError(name: string) {
    return invalid.includes(name) && <small id={`error-${name}`} className="field-error">{invalidCopy[name]}</small>
  }
  function fieldProps(name: string) {
    return { name, 'aria-invalid': invalid.includes(name) || undefined,
      'aria-describedby': invalid.includes(name) ? `error-${name}` : undefined }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (!validLines) {
      setFormError('Selecciona una referencia y una cantidad válida en cada línea.')
      return
    }
    const items = lines.map(row => ({ sku: row.sku, quantity: Number(row.quantity) }))
    setPending(true); setFormError(''); setInvalid([])
    try {
      const quote = await api<Quote>('/quotations', { method: 'POST',
        quoteToken: related ? sessionStorage.getItem(`carsystem-quote-${related}`) ?? undefined : undefined,
        data: { name: form.get('name'), email: form.get('email'), phone: form.get('phone'),
          segment: form.get('segment'), observation: form.get('observation'),
          ...(items.length === 1 ? items[0] : { items }), channel: 'web', campaign: params.get('c') || null,
          related_to: related, data_consent: form.has('data_consent'), follow_up: form.has('follow_up') },
      })
      if (quote.access_token) sessionStorage.setItem(`carsystem-quote-${quote.id}`, quote.access_token)
      toast('Solicitud registrada exitosamente.')
      navigate(`/cotizar/confirmacion/${quote.id}`)
    } catch (failure) {
      if (failure instanceof ApiError) setInvalid(failure.fields)
      setFormError(errorText(failure))
    } finally { setPending(false) }
  }
  return <Page title="Solicitar cotización" intro="Agrega los repuestos que necesitas y envíalos en una sola solicitud." className="quote-page">
    <Feedback error={error || formError} loading={loading} />
    <form className="quote-form" onSubmit={submit} onInvalid={event => {
      const target = event.target
      if ((target instanceof HTMLInputElement || target instanceof HTMLSelectElement || target instanceof HTMLTextAreaElement) &&
        (invalidCopy[target.name] || target.name.startsWith('items.'))) {
        setInvalid(previous => previous.includes(target.name) ? previous : [...previous, target.name])
      }
    }} onChange={event => {
      const target = event.target
      if ((target instanceof HTMLInputElement || target instanceof HTMLSelectElement || target instanceof HTMLTextAreaElement) &&
        target.validity.valid) setInvalid(previous => previous.filter(name => name !== target.name))
    }}>
      <FormBlock number={1} title="Selección de repuestos" className="quote-selection">
        {selected.map(({ row, item }, index) => {
          const locked = Boolean(related && row.id === 0 && item)
          return <QuoteItem key={row.id} item={item} row={row} index={index} invalid={invalid} locked={locked}
            choices={products?.filter(product => !lines.some(line => line.id !== row.id && line.sku === product.sku)) ?? []}
            setLine={changes => updateLine(row.id, changes)}
            remove={lines.length > 1 && !locked ? () => {
              setLines(current => current.filter(line => line.id !== row.id))
              setInvalid(current => current.filter(field => !field.startsWith('items.')))
            } : undefined} />
        })}
        <button type="button" className="button secondary quote-add" disabled={!canAdd} onClick={() => {
          const id = nextLineId.current++
          setLines(current => [...current, { id, sku: '', quantity: '1' }])
        }}><Plus size={17} /> Agregar otro repuesto</button>
      </FormBlock>
      <FormBlock number={2} title="Información del cliente" className="quote-customer">
        <div className="field-grid">
          <label>Nombre<input {...fieldProps('name')} autoComplete="name" required minLength={2} maxLength={120} />{fieldError('name')}</label>
          <label>Correo electrónico<input {...fieldProps('email')} type="email" autoComplete="email" required />{fieldError('email')}</label>
          <label>Teléfono<input {...fieldProps('phone')} type="tel" autoComplete="tel" minLength={7} maxLength={25} required
            onInput={event => {
              const field = event.currentTarget
              field.setCustomValidity(!field.value || /^\+?[0-9 ()-]{7,25}$/.test(field.value) ? '' : invalidCopy.phone)
            }} />{fieldError('phone')}</label>
          <label>Tipo de cliente<select name="segment" defaultValue={params.get('tipo') === 'taller' ? 'taller' : 'particular'}>
            <option value="particular">Particular</option><option value="taller">Taller</option>
          </select></label>
          <label className="full">Observaciones <small className="muted">Opcional</small><textarea {...fieldProps('observation')} rows={3} maxLength={1000} />{fieldError('observation')}</label>
        </div>
      </FormBlock>
      <FormBlock number={3} title="Resumen de la solicitud" className="quote-summary">
        {selected.some(line => line.item) ? <><dl className="spec-list">
          {selected.map(({ row, item }) => item && <div key={row.id}>
            <dt>{item.producto}<br /><small>{item.sku} · {row.quantity || '—'} × {money(item.price_cop)}</small></dt>
            <dd>{validQuantity(row.quantity) ? money(item.price_cop * Number(row.quantity)) : '—'}</dd>
          </div>)}
        </dl><div className="summary-total"><span>Subtotal orientativo</span><strong>{validLines ? money(total) : '—'}</strong></div></> :
          <p className="muted">Selecciona los repuestos para ver el resumen.</p>}
        <p className="summary-note">El importe definitivo se calcula al registrar tu cotización.</p>
      </FormBlock>
      <FormBlock number={4} title="Autorización y confirmación" className="quote-consent">
        <div className="consent-row">
          <input id="data-consent" type="checkbox" {...fieldProps('data_consent')} required />
          <div><label htmlFor="data-consent">Autorizo el tratamiento de mis datos personales conforme a la <Link to="/politica-de-privacidad" target="_blank" rel="noopener noreferrer">Política de Tratamiento de Datos Personales</Link> de Carsystem y la <a href={lawUrl} target="_blank" rel="noopener noreferrer">Ley 1581 de 2012</a>.</label>
            {fieldError('data_consent')}</div>
        </div>
        <label className="consent-row"><input type="checkbox" name="follow_up" />
          <span>Autorizo recordatorios comerciales sobre esta cotización. <small className="muted">Opcional</small></span></label>
        <button type="submit" className="button" disabled={pending || !products?.length}>{pending ? 'Registrando…' : 'Solicitar cotización'} <ArrowRight size={18} /></button>
      </FormBlock>
    </form>
  </Page>
}

export function Access() {
  const navigate = useNavigate()
  return <Page title="Consultar mi cotización" intro="Ingresa los dos datos que recibiste cuando registraste la solicitud." className="lookup-page">
    <form className="panel lookup-panel" onSubmit={event => {
      event.preventDefault()
      const form = new FormData(event.currentTarget)
      const id = String(form.get('id')).trim().toLowerCase()
      sessionStorage.setItem(`carsystem-quote-${id}`, String(form.get('token')).trim())
      navigate(`/seguimiento/${encodeURIComponent(id)}`)
    }}>
      <div className="lookup-icon"><KeyRound size={26} /></div>
      <label>Identificador de cotización<input name="id" required pattern="[0-9a-fA-F]{32}" autoCapitalize="off" spellCheck={false} /></label>
      <label>Clave de consulta<input name="token" required type="password" autoComplete="off" /></label>
      <button className="button">Consultar cotización <ArrowRight size={18} /></button>
    </form>
  </Page>
}

const communication: Record<string, string> = {
  pendiente: 'Correo pendiente de procesamiento.', procesando: 'Correo en procesamiento.',
  aceptado: 'Recibido por el servicio de correo. Falta confirmación de envío.', enviado: 'Envío de correo confirmado.',
  simulado: 'Correo simulado en este entorno de prueba.', reintento: 'El envío se reintentará.',
  sin_confirmar: 'Resultado del envío sin confirmar.',
  fallido: 'Se registró un fallo de envío.', cancelado: 'Comunicación cancelada.',
  sin_configurar: 'El servicio de correo no está configurado.',
}
export const communicationText = (status?: string | null) => (status && communication[status]) || 'Sin comunicación registrada.'

function QuoteTimeline({ quote }: { quote: Quote }) {
  const stages = [
    { name: 'Solicitud registrada', at: quote.created_at, done: true },
    { name: 'Revisión del asesor', at: null, done: !quote.automatic && Boolean(quote.answered_at),
      active: quote.status === 'pendiente', hide: quote.automatic },
    { name: 'Cotización emitida', at: quote.answered_at, done: Boolean(quote.answered_at) },
    { name: quote.status === 'ganada' ? 'Venta confirmada' : quote.status === 'perdida' ? 'Cotización cerrada' : 'Cierre de la cotización',
      at: quote.closed_at, done: Boolean(quote.closed_at) },
  ]
  return <ol className="timeline">{stages.filter(stage => !stage.hide).map(stage =>
    <li key={stage.name} className={stage.done ? 'complete' : stage.active ? 'current' : ''}>
      <span className="timeline-dot">{stage.done ? <Check size={15} /> : <Clock3 size={14} />}</span>
      <div><strong>{stage.name}</strong>{stage.at && <small>{date(stage.at)}</small>}</div>
    </li>)}</ol>
}

function TrackingProduct({ quote }: { quote: Quote }) {
  const { data: products } = useApi<Product[]>('/products')
  return <div className="tracking-lines" aria-label="Repuestos de la cotización">
    {quoteLines(quote).map(line => {
      const item = products?.find(product => product.sku === line.sku)
      return <div className="tracking-product" key={line.sku}>
        {item ? <ProductImage product={item} compact /> : <Package />}
        <div><h3>{item?.producto ?? line.sku}</h3><p>{line.sku} · {line.quantity} {line.quantity === 1 ? 'unidad' : 'unidades'}
          {line.unit_price_cop !== null && ` · ${money(line.unit_price_cop)} c/u`}</p></div>
        {line.subtotal_cop !== null && <strong>{money(line.subtotal_cop)}</strong>}
      </div>
    })}
    {quote.total_cop !== null && <div className="summary-total"><span>Total cotizado</span><strong>{money(quote.total_cop)}</strong></div>}
  </div>
}

export function QuoteStatus({ confirmation = false }: { confirmation?: boolean }) {
  const { id } = useParams()
  const key = sessionStorage.getItem(`carsystem-quote-${id}`) ?? ''
  const path = `/customer/quotations/${encodeURIComponent(id ?? '')}`
  const { data, error, reload, loading } = useApi<Quote>(path, key)
  const toast = useToast()
  const [revoke, setRevoke] = useState(false)
  const [busy, setBusy] = useState(false)
  async function copy(value: string, label: string) {
    try { await navigator.clipboard.writeText(value); toast(`${label} copiado.`) }
    catch { toast('Selecciona el dato y cópialo manualmente.', true) }
  }
  async function cancel() {
    setRevoke(false); setBusy(true)
    try {
      await api(`${path}/consent`, { method: 'DELETE', quoteToken: key })
      toast('Recordatorios cancelados.'); reload()
    } catch (failure) { toast(errorText(failure), true) }
    finally { setBusy(false) }
  }
  const confirmed = confirmation && Boolean(data)
  return <Page title={confirmed ? 'Solicitud registrada exitosamente' : 'Estado de la cotización'}
    intro={confirmed ? 'Guarda tu identificador y tu clave para consultar la solicitud desde cualquier dispositivo.' : undefined}
    className={confirmed ? 'tracking-page confirmation-page' : 'tracking-page'}
    action={!confirmation && <Link className="text-link" to="/seguimiento"><ArrowLeft size={17} /> Consultar otra cotización</Link>}>
    <Feedback error={error} loading={loading && !data} />
    {error && !data && <Link className="button secondary" to="/seguimiento">Ingresar clave de consulta</Link>}
    {data && <>
      {confirmed && <div className="callout success"><CheckCircle2 /><span>Recibimos tu solicitud. Puedes empezar a seguirla ahora.</span></div>}
      <div className="tracking-grid">
        <article className="panel tracking-status">
          <header className="section-heading"><h2><FileText size={21} /> {confirmed ? 'Resumen de la solicitud' : 'Estado comercial'}</h2><Status value={data.status} /></header>
          <TrackingProduct quote={data} />
        {data.status === 'pendiente' && <p>Un asesor revisará tu solicitud.</p>}
          {data.expires_at && <p><strong>Vigencia</strong> · {date(data.expires_at)}</p>}
          {data.response && <p className="response-text callout">{data.response}</p>}
          {data.cross_sell_sku && <Link className="text-link" to={`/repuestos/${encodeURIComponent(data.cross_sell_sku)}?related=${id}`}>Ver repuesto relacionado <ArrowRight size={16} /></Link>}
          <div className="callout"><Mail size={19} /><div><strong>Comunicación por correo</strong><p>{communicationText(data.communication_status)}</p></div></div>
          {!confirmation && <QuoteTimeline quote={data} />}
          <div className="actions">
            {confirmation ? <Link className="button" to={`/seguimiento/${id}`}>Ir al seguimiento <ArrowRight size={18} /></Link> :
              <button type="button" className="button secondary" disabled={loading} onClick={reload}><RefreshCw size={16} /> Actualizar estado</button>}
            {!confirmation && <WhatsApp message={`Hola, quisiera consultar por los repuestos ${quoteLines(data).map(line => line.sku).join(', ')} de mi solicitud.`} />}
          </div>
          {data.follow_up && !confirmation && <button type="button" className="text-link" disabled={busy}
            onClick={() => setRevoke(true)}>Cancelar recordatorios</button>}
        </article>
        <aside className="panel tracking-key">
          <h2><ShieldCheck size={22} /> Datos de consulta</h2>
          <p>Conserva los dos datos. Comparte la clave solo con quien pueda consultar tu solicitud.</p>
          <dl><dt>Identificador de cotización</dt><dd><code>{id}</code>
            <button type="button" className="icon-button" title="Copiar identificador" aria-label="Copiar identificador"
              onClick={() => copy(id ?? '', 'Identificador')}><Clipboard size={18} /></button></dd>
            <dt>Clave de consulta</dt><dd><code>{key}</code>
              <button type="button" className="icon-button" title="Copiar clave de consulta" aria-label="Copiar clave de consulta"
                onClick={() => copy(key, 'Código de consulta')}><Clipboard size={18} /></button></dd></dl>
        </aside>
      </div>
    </>}
    {revoke && <ConfirmDialog title="Cancelar recordatorios" label="Confirmar cancelación" onCancel={() => setRevoke(false)} onConfirm={cancel}>
      <p>Dejarás de recibir recordatorios comerciales de esta cotización.</p>
    </ConfirmDialog>}
  </Page>
}
