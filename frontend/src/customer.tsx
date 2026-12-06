import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, date, errorText, money, type Product, type Quote, useApi } from './api'
import { Feedback, Page, Status } from './components'

export function Home() {
  const [params] = useSearchParams()
  const suffix = params.has('c') ? `?c=${encodeURIComponent(params.get('c') ?? '')}` : ''
  return <>
    <section className="hero"><div className="hero-inner">
      <div className="hero-copy">
        <h1>Encuentra el repuesto<br className="desktop-break" /> y cotízalo en línea.</h1>
        <p>Consulta precios, compatibilidad y existencias de Carsystem antes de solicitar tu cotización.</p>
        <div className="actions">
          <Link className="button" to={`/catalogo${suffix}`}>Ver catálogo <span aria-hidden="true">↗</span></Link>
          <Link className="button secondary light" to="/seguimiento">Consultar mi cotización</Link>
        </div>
      </div>
      <div className="hero-mark" aria-hidden="true"><span>360</span><i></i></div>
    </div></section>
    <Catalog preview />
  </>
}

export function Catalog({ preview = false }: { preview?: boolean }) {
  const [params] = useSearchParams()
  const [filters, setFilters] = useState('')
  const campaign = params.get('c')
  const suffix = campaign ? `?c=${encodeURIComponent(campaign)}` : ''
  const { data, error } = useApi<Product[]>(`/products${filters}`)
  const items = preview ? data?.slice(0, 3) : data
  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const input = new FormData(event.currentTarget)
    const query = new URLSearchParams()
    input.forEach((value, key) => { if (value) query.set(key, String(value)) })
    setFilters(`?${query}`)
  }
  return <section className="page catalog">
    {preview ? <div className="section-top"><h2>Catálogo de repuestos</h2><Link to={`/catalogo${suffix}`}>Ver todos →</Link></div>
      : <><h1>Catálogo de repuestos</h1>
        <form className="filters" onSubmit={search}>
          <label>Repuesto o referencia<input name="q" placeholder="Buscar en el catálogo" /></label>
          <label>Categoría<input name="category" placeholder="Ej. frenos" /></label>
          <label>Marca o línea del vehículo<input name="vehicle" placeholder="Ej. Logan" /></label>
          <label>Año<input name="year" inputMode="numeric" maxLength={4} /></label>
          <label className="check"><input name="available" type="checkbox" value="true" /> Con existencias</label>
          <button className="button">Buscar</button>
        </form></>}
    <Feedback error={error} loading={!items && !error} message={items?.length === 0 ? 'No se encontraron repuestos.' : undefined} />
    <div className="cards">{items?.map(item => <article className="product-card" key={item.sku}>
      <div className="product-top"><span>{item.categoria}</span><span>{item.sku}</span></div>
      <h3><Link to={`/repuestos/${encodeURIComponent(item.sku)}${suffix}`}>{item.producto}</Link></h3>
      <p>{item.marca}{item.referencia_fabricante ? ` · ${item.referencia_fabricante}` : ''}</p>
      <div className="product-bottom"><strong>{money(item.price_cop)}</strong>
        <Status value={item.stock ? 'disponible' : 'por_confirmar'} /></div>
    </article>)}</div>
  </section>
}

export function ProductDetail() {
  const { sku } = useParams()
  const [params] = useSearchParams()
  const { data: item, error } = useApi<Product>(`/products/${encodeURIComponent(sku ?? '')}`)
  const query = new URLSearchParams({ sku: sku ?? '' })
  if (params.has('c')) query.set('c', params.get('c') ?? '')
  if (params.has('related')) query.set('related', params.get('related') ?? '')
  return <Page title={item?.producto ?? 'Detalle del repuesto'}>
    <Feedback error={error} loading={!item && !error} />
    {item && <article className="panel detail">
      <div><span className="reference">{item.sku} · {item.categoria}</span>
        <p className="price">{money(item.price_cop)}</p>
        <Status value={item.stock ? 'disponible' : 'por_confirmar'} />
        <p>{item.stock} unidades en inventario</p>
        <Link className="button" to={`/cotizar?${query}`}>Solicitar cotización</Link></div>
      <dl><dt>Marca y referencia</dt><dd>{item.marca} · {item.referencia_fabricante}</dd>
        <dt>Compatibilidad</dt><dd>{item.compatibilidad || 'Por confirmar con un asesor'}</dd>
        <dt>Especificación</dt><dd>{item.especificacion || 'Sin datos'}</dd>
        <dt>Garantía</dt><dd>{item.garantia_meses === null ? 'Consultar al asesor' : `${item.garantia_meses} meses`}</dd></dl>
    </article>}
  </Page>
}

export function QuoteForm() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { data: products, error } = useApi<Product[]>('/products')
  const [problem, setProblem] = useState('')
  const [pending, setPending] = useState(false)
  const [sku, setSku] = useState(params.get('sku') ?? '')
  const related = params.get('related')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const data = Object.fromEntries(form)
    setPending(true)
    setProblem('')
    try {
      const quote = await api<Quote>('/quotations', { method: 'POST',
        quoteToken: related ? sessionStorage.getItem(`carsystem-quote-${related}`) ?? undefined : undefined, data: {
        ...data, quantity: Number(data.quantity), data_consent: form.has('data_consent'),
        follow_up: form.has('follow_up'), campaign: params.get('c') || null, related_to: related,
      } })
      sessionStorage.setItem(`carsystem-quote-${quote.id}`, quote.access_token ?? '')
      navigate(`/seguimiento/${quote.id}`)
    } catch (failure) { setProblem(errorText(failure)) }
    finally { setPending(false) }
  }
  return <Page title="Solicitar cotización" intro="Indica qué repuesto necesitas y cómo podemos contactarte.">
    <Feedback error={error || problem} loading={!products && !error} />
    <form className="panel form-grid" onSubmit={submit}>
      <label>Nombre<input name="name" required minLength={2} maxLength={120} autoComplete="name" /></label>
      <label>Correo electrónico<input name="email" type="email" required autoComplete="email" /></label>
      <label>Teléfono<input name="phone" type="tel" required minLength={7} maxLength={25} autoComplete="tel" /></label>
      <label>Tipo de cliente<select name="segment"><option value="particular">Particular</option><option value="taller">Taller</option></select></label>
      <label>Repuesto<select name="sku" value={sku} onChange={event => setSku(event.target.value)} required>
        <option value="">Selecciona una referencia</option>{products?.filter(item => !related || item.sku === params.get('sku')).map(item =>
          <option key={item.sku} value={item.sku}>{item.producto} · {item.sku}</option>)}
      </select></label>
      <label>Cantidad<input name="quantity" type="number" min={1} max={1000} defaultValue={1} required /></label>
      <label>Canal<select name="channel" defaultValue={params.get('c')?.startsWith('WA-') ? 'whatsapp' : 'web'}>
        {['web', 'whatsapp', 'instagram', 'tienda', 'otro'].map(value => <option key={value}>{value}</option>)}
      </select></label>
      <label className="full">Observaciones<textarea name="observation" maxLength={1000} rows={3} /></label>
      <label className="check full"><input type="checkbox" name="data_consent" required /> Autorizo el uso de mis datos para atender esta solicitud.</label>
      <label className="check full"><input type="checkbox" name="follow_up" /> Autorizo recordatorios comerciales sobre esta cotización.</label>
      <button className="button" disabled={pending || !products?.length}>{pending ? 'Enviando…' : 'Solicitar cotización'}</button>
    </form>
  </Page>
}

export function Access() {
  const navigate = useNavigate()
  return <Page title="Consultar mi cotización" intro="Usa el identificador y la clave de consulta que recibiste al crearla.">
    <form className="panel form-grid narrow" onSubmit={event => {
      event.preventDefault()
      const form = new FormData(event.currentTarget)
      const id = String(form.get('id')).trim()
      sessionStorage.setItem(`carsystem-quote-${id}`, String(form.get('token')).trim())
      navigate(`/seguimiento/${encodeURIComponent(id)}`)
    }}>
      <label>Identificador<input name="id" required pattern="[0-9a-f]{32}" /></label>
      <label>Clave de consulta<input name="token" required type="password" /></label>
      <button className="button">Consultar</button>
    </form>
  </Page>
}

export function QuoteStatus() {
  const { id } = useParams()
  const key = sessionStorage.getItem(`carsystem-quote-${id}`) ?? ''
  const path = `/customer/quotations/${encodeURIComponent(id ?? '')}`
  const { data, error, reload } = useApi<Quote>(path, key)
  const [message, setMessage] = useState('')
  const [failure, setFailure] = useState('')
  return <Page title="Estado de la cotización">
    <Feedback error={error || failure} loading={!data && !error} message={message} />
    {error && <Link to="/seguimiento">Ingresar clave de consulta</Link>}
    {data && <article className="panel detail">
      <div><Status value={data.status} />
        <h2>{data.sku} · {data.quantity} unidades</h2>
        <p>{data.total_cop === null ? 'Un asesor revisará tu solicitud.' : money(data.total_cop)}</p>
        {data.expires_at && <p>Vigencia hasta {date(data.expires_at)}</p>}
        {data.response && <p className="response-text">{data.response}</p>}
        {data.cross_sell_sku && <p><Link to={`/repuestos/${data.cross_sell_sku}?related=${id}`}>Ver repuesto relacionado</Link></p>}
        <div className="actions"><button className="button secondary" onClick={reload}>Actualizar estado</button>
          {data.follow_up && <button className="button secondary" onClick={async () => {
            setFailure('')
            try {
              await api(`${path}/consent`, { method: 'DELETE', quoteToken: key })
              setMessage('Recordatorios cancelados.'); reload()
            } catch (error) { setFailure(errorText(error)) }
          }}>Cancelar recordatorios</button>}</div>
      </div>
      <dl><dt>Identificador</dt><dd className="break-all">{id}</dd>
        <dt>Clave de consulta</dt><dd className="break-all">{key}</dd>
        <dd>Guárdalos para consultar la solicitud desde otro dispositivo.</dd></dl>
    </article>}
  </Page>
}
