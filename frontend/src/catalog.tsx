import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowDownWideNarrow, ArrowRight, ArrowUpRight, BatteryCharging, CarFront, CircleDot, ClipboardCheck,
  FileText, ListFilter, Package, Search, Settings, SlidersHorizontal, Snowflake, Warehouse, Wrench, X } from 'lucide-react'
import { money, type Product, useApi } from './api'
import { EmptyState, Feedback, Page, Skeleton, Status, WhatsApp } from './components'
import { documentedYears, matchesProduct, normalize, useDebounced } from './catalog-search'
import enginePhoto from './assets/engine-bay.webp'

const icons = { electrico: BatteryCharging, filtros: ListFilter, frenos: CircleDot, motor: Settings,
  refrigeracion: Snowflake, suspension: SlidersHorizontal }
const photos = import.meta.glob<string>('./assets/products/*.{avif,webp,jpg}', { eager: true, import: 'default' })
const collator = new Intl.Collator('es-CO', { sensitivity: 'base', numeric: true })

export function categoryIcon(category: string) {
  return icons[normalize(category) as keyof typeof icons] ?? Package
}

export function ProductImage({ product, compact = false }: { product: Product; compact?: boolean }) {
  const icon = normalize(product.categoria)
  const Icon = categoryIcon(product.categoria)
  const key = `./assets/products/${product.sku}.`
  const photo = photos[`${key}avif`] ?? photos[`${key}webp`] ?? photos[`${key}jpg`]
  return <div className={`product-media media-${icon} ${compact ? 'compact-media' : ''}`}>
    {photo ? <img src={photo} alt={product.producto} loading="lazy" decoding="async" /> :
      <><Icon aria-hidden="true" strokeWidth={1.25} /><span>{product.categoria}</span></>}
  </div>
}

export function quoteLink(sku: string, campaign?: string | null, related?: string | null) {
  const query = new URLSearchParams({ sku })
  if (campaign) query.set('c', campaign)
  if (related) query.set('related', related)
  return `/cotizar?${query}`
}

export function productMessage(product: Product) {
  return `Hola, quisiera consultar por ${product.producto} (referencia ${product.sku}).`
}

function ProductCard({ item, campaign }: { item: Product; campaign: string | null }) {
  const detail = `/repuestos/${encodeURIComponent(item.sku)}${campaign ? `?c=${encodeURIComponent(campaign)}` : ''}`
  return <article className="product-card">
    <ProductImage product={item} />
    <div className="product-body">
      <div className="product-meta"><span>{item.sku}</span><Status value={item.stock > 0 ? 'disponible' : 'agotado'} /></div>
      <h3><Link to={detail}>{item.producto}</Link></h3>
      {item.marca && <p className="product-brand">{item.marca}</p>}
      <p className="product-fit" title={item.compatibilidad ?? undefined}>{item.compatibilidad || 'Consulta la compatibilidad con el equipo.'}</p>
      <div className="product-price"><strong>{money(item.price_cop)}</strong><span>COP</span></div>
      <div className="product-actions"><Link className="button secondary small" to={detail}>Ver detalles</Link>
        <Link className="button small" to={quoteLink(item.sku, campaign)}>Cotizar</Link>
        <WhatsApp message={productMessage(item)} iconOnly />
      </div>
    </div>
  </article>
}

function SectionHeading({ title, description, action }: { title: string; description?: string; action?: React.ReactNode }) {
  return <div className="section-heading"><div><h2>{title}</h2>{description && <p>{description}</p>}</div>{action}</div>
}

const steps = [
  { icon: Search, title: 'Encuentra el repuesto', copy: 'Busca por nombre o referencia y revisa la compatibilidad publicada.' },
  { icon: FileText, title: 'Solicita una cotización', copy: 'Elige la cantidad y registra los datos de contacto para tu solicitud.' },
  { icon: ClipboardCheck, title: 'Consulta el estado', copy: 'Usa el identificador y la clave de consulta para seguir tu solicitud.' },
]

export function Home() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { data, error } = useApi<Product[]>('/products')
  const campaign = params.get('c')
  const suffix = campaign ? `?c=${encodeURIComponent(campaign)}` : ''
  const categories = [...new Set(data?.map(item => item.categoria).filter(Boolean))].sort(collator.compare)
  const featured = [...(data ?? [])].sort((a, b) => Number(b.stock > 0) - Number(a.stock > 0)).slice(0, 4)
  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const query = new URLSearchParams()
    const value = String(new FormData(event.currentTarget).get('q') ?? '').trim()
    if (value) query.set('q', value)
    if (campaign) query.set('c', campaign)
    navigate(`/catalogo${query.size ? `?${query}` : ''}`)
  }
  return <>
    <section className="store-hero">
      <div className="hero-photo"><img src={enginePhoto} alt="Compartimiento del motor de un vehículo" fetchPriority="high" /></div>
      <div className="hero-inner"><div className="hero-copy">
        <span className="hero-category"><Wrench size={15} /> Repuestos automotrices</span>
        <h1>Encuentra el repuesto que necesitas, <em>sin perder tiempo</em></h1>
        <p>Revisa referencias, compatibilidad y existencias. Cotiza en línea para tu vehículo o taller.</p>
        <div className="hero-actions">
          <Link className="button" to={`/catalogo${suffix}`}>Explorar catálogo <ArrowUpRight size={18} /></Link>
          <Link className="button hero-secondary" to={`/cotizar${suffix}`}>Cotizar</Link>
          <WhatsApp />
        </div>
      </div></div>
    </section>
    <div className="home-content">
      <form className="search-panel" onSubmit={search}>
        <Search aria-hidden="true" /><label><span>¿Qué repuesto estás buscando?</span>
          <input aria-label="Buscar en el catálogo" name="q" type="search" placeholder="Nombre, marca o referencia" /></label>
        <button className="button" type="submit">Buscar repuestos <ArrowRight size={17} /></button>
      </form>
      <section className="store-section">
        <SectionHeading title="Compra por categoría" action={<Link className="text-link" to={`/catalogo${suffix}`}>Ver catálogo <ArrowRight size={17} /></Link>} />
        <Feedback error={error} />
        {!data && !error && <Skeleton cards count={4} />}
        {data && (categories.length ? <div className="category-grid">{categories.map(category => {
          const Icon = categoryIcon(category)
          const query = new URLSearchParams({ categoria: category })
          if (campaign) query.set('c', campaign)
          return <Link key={category} className="category-tile" to={`/catalogo?${query}`}><span><Icon size={25} /></span>{category}</Link>
        })}</div> : <EmptyState title="El catálogo aún no tiene categorías" />)}
      </section>
      <section className="store-section">
        <SectionHeading title="Repuestos destacados" description="Explora referencias del catálogo y su disponibilidad actual."
          action={<Link className="text-link" to={`/catalogo${suffix}`}>Ver todos <ArrowRight size={17} /></Link>} />
        {!data && !error && <Skeleton cards count={4} />}
        {data && (featured.length ? <div className="product-grid">{featured.map(item => <ProductCard key={item.sku} item={item} campaign={campaign} />)}</div>
          : <EmptyState title="Aún no hay repuestos publicados" />)}
      </section>
      <section className="benefits" aria-label="Herramientas de Carsystem">
        <div><Warehouse /><span><strong>Existencias del catálogo</strong><br />Consulta la disponibilidad por referencia.</span></div>
        <div><CarFront /><span><strong>Compatibilidad documentada</strong><br />Revisa la información disponible para tu vehículo.</span></div>
        <div><ClipboardCheck /><span><strong>Seguimiento en línea</strong><br />Consulta tu solicitud con tu clave de acceso.</span></div>
      </section>
      <section className="store-section">
        <SectionHeading title="Para tu vehículo o tu taller" />
        <div className="audience-grid">
          <article><Wrench /><h3>Talleres</h3><p>Busca por referencia y consulta la cantidad disponible para tus trabajos.</p>
            <Link className="text-link" to={`/cotizar?${new URLSearchParams({ tipo: 'taller', ...(campaign ? { c: campaign } : {}) })}`}>Cotizar para mi taller <ArrowRight size={17} /></Link></article>
          <article><CarFront /><h3>Particulares</h3><p>Busca el repuesto para tu vehículo y revisa su ficha antes de cotizar.</p>
            <Link className="text-link" to={`/catalogo${suffix}`}>Buscar mi repuesto <ArrowRight size={17} /></Link></article>
        </div>
      </section>
      <section className="store-section">
        <SectionHeading title="Cómo cotizar" />
        <ol className="steps-grid">{steps.map(({ icon: Icon, title, copy }) =>
          <li key={title}><Icon /><h3>{title}</h3><p>{copy}</p></li>)}</ol>
      </section>
      <section className="commercial-cta"><div><h2>¿Ya tienes la referencia?</h2><p>Indica el repuesto y la cantidad que necesitas.</p></div>
        <Link className="button" to={`/cotizar${suffix}`}>Solicitar cotización <ArrowRight size={18} /></Link></section>
    </div>
  </>
}

export function Catalog() {
  const [params, updateParams] = useSearchParams()
  const [sort, setSort] = useState('name')
  const { data, error, reload } = useApi<Product[]>('/products')
  const campaign = params.get('c')
  const search = params.get('q') ?? ''
  const category = params.get('categoria') ?? ''
  const brand = params.get('marca') ?? ''
  const year = params.get('anio') ?? ''
  const available = params.get('disponible') === '1'
  const phrase = useDebounced(search)
  const categories = [...new Set(data?.map(item => item.categoria).filter(Boolean))].sort(collator.compare)
  const brands = [...new Set(data?.map(item => item.marca).filter(Boolean))].sort(collator.compare)
  const years = [...new Set(data?.flatMap(item => documentedYears(item.compatibilidad)))].sort().reverse()
  function setFilter(key: string, value: string) {
    updateParams(current => {
      const next = new URLSearchParams(current)
      if (value) next.set(key, value)
      else next.delete(key)
      return next
    }, { replace: true, preventScrollReset: true })
  }
  function clear() {
    updateParams(campaign ? { c: campaign } : {}, { replace: true, preventScrollReset: true })
    setSort('name')
  }
  const active = [['q', search], ['categoria', category], ['marca', brand], ['anio', year], ['disponible', available ? 'Con existencias' : '']]
    .filter(([, value]) => value)
  const items = data?.filter(item => matchesProduct(item, phrase) && (!category || category === item.categoria) &&
    (!brand || brand === item.marca) && (!year || documentedYears(item.compatibilidad).includes(year)) &&
    (!available || item.stock > 0)).sort((a, b) => {
    const byName = collator.compare(a.producto, b.producto)
    if (sort === 'low') return a.price_cop - b.price_cop || byName
    if (sort === 'high') return b.price_cop - a.price_cop || byName
    return sort === 'reverse' ? -byName : byName
  })
  return <Page title="Catálogo de repuestos" intro="Busca por nombre, marca o referencia. Compara precios y disponibilidad antes de cotizar." className="catalog-page">
    <div className="catalog-layout">
      <aside className="catalog-filters" aria-label="Filtros del catálogo">
        <div className="filter-heading"><SlidersHorizontal size={20} /><h2>Filtros</h2></div>
        <label>Categoría<select value={category} onChange={event => setFilter('categoria', event.target.value)}>
          <option value="">Todas</option>{categories.map(item => <option key={item}>{item}</option>)}
        </select></label>
        <label>Marca<select value={brand} onChange={event => setFilter('marca', event.target.value)}>
          <option value="">Todas las marcas</option>{brands.map(item => <option key={item}>{item}</option>)}
        </select></label>
        <label>Año documentado<select value={year} onChange={event => setFilter('anio', event.target.value)}>
          <option value="">Todos los años</option>{years.map(item => <option key={item}>{item}</option>)}
        </select></label>
        <label className="check"><input type="checkbox" checked={available}
          onChange={event => setFilter('disponible', event.target.checked ? '1' : '')} /> Con existencias</label>
        <button type="button" className="text-link" onClick={clear} disabled={!active.length && sort === 'name'}>Limpiar filtros</button>
      </aside>
      <div className="catalog-results">
        <div className="catalog-toolbar">
          <label className="icon-input"><Search size={19} /><input type="search" aria-label="Buscar repuesto"
            placeholder="Busca por nombre, compatibilidad o referencia" value={search} onChange={event => setFilter('q', event.target.value)} /></label>
          <label className="icon-input sort-select"><ArrowDownWideNarrow size={17} /><select aria-label="Ordenar resultados"
            value={sort} onChange={event => setSort(event.target.value)}>
            <option value="name">Nombre A–Z</option><option value="reverse">Nombre Z–A</option>
            <option value="low">Menor precio</option><option value="high">Mayor precio</option>
          </select></label>
        </div>
        <div className="catalog-summary">
          {items && <p role="status">{items.length} {items.length === 1 ? 'resultado' : 'resultados'}</p>}
          {active.length > 0 && <div className="chips">{active.map(([key, value]) =>
            <button type="button" className="chip" key={key} onClick={() => setFilter(key, '')}
              aria-label={`Quitar filtro ${value}`}>{value}<X size={14} /></button>)}</div>}
        </div>
        {error && <><Feedback error={error} /><button className="button secondary" onClick={reload}>Volver a intentar</button></>}
        {!data && !error && <Skeleton cards count={3} />}
        {items && (items.length ? <div className="product-grid catalog-grid">{items.map(item =>
          <ProductCard key={item.sku} item={item} campaign={campaign} />)}</div> :
          <EmptyState title="No encontramos repuestos"><p>Prueba con otra referencia o cambia los filtros.</p>
            <button className="button secondary" onClick={clear}>Limpiar búsqueda</button></EmptyState>)}
      </div>
    </div>
  </Page>
}
