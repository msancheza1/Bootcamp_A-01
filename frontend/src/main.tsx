import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api, sessionToken, type User, useApi } from './api'
import { Feedback, Page } from './components'
import { Access, Catalog, Home, ProductDetail, QuoteForm, QuoteStatus } from './customer'
import { Commercial, Dashboard, Grid, Inbox, Login, StaffDetail } from './staff'
import './style.css'

function App() {
  const [user, setUser] = useState<User>()
  const [checking, setChecking] = useState(Boolean(sessionToken()))
  const { data: health } = useApi<{ demo_mode: boolean }>('/health')
  const location = useLocation()
  const refresh = useCallback(() => {
    if (!sessionToken()) { setUser(undefined); setChecking(false); return }
    setChecking(true)
    api<User>('/auth/me').then(setUser).catch(() => setUser(undefined)).finally(() => setChecking(false))
  }, [])
  useEffect(() => {
    refresh()
    window.addEventListener('carsystem-auth', refresh)
    return () => window.removeEventListener('carsystem-auth', refresh)
  }, [refresh])
  useEffect(() => { window.scrollTo(0, 0) }, [location.pathname])
  const campaign = new URLSearchParams(location.search).get('c')
  const suffix = campaign ? `?c=${encodeURIComponent(campaign)}` : ''
  function protect(node: ReactNode, leadership = false) {
    if (checking) return <Page title="Acceso al equipo"><Feedback loading /></Page>
    if (!user) return <Navigate to="/ingresar" replace />
    if (leadership && user.role !== 'gerencia') return <Page title="Acceso restringido">
      <p>Esta sección es exclusiva de gerencia.</p><Link to="/bandeja">Volver a la bandeja</Link>
    </Page>
    return node
  }
  return <>
    <a href="#contenido" className="skip">Saltar al contenido</a>
    <header className="site-header"><div className="header-inner">
      <Link className="wordmark" to={`/${suffix}`} aria-label="Carsystem 360, inicio">
        <span aria-hidden="true" className="wordmark-icon"></span>Carsystem<span className="brand-360">360</span>
      </Link>
      <nav aria-label="Principal">
        <NavLink to={`/catalogo${suffix}`}>Catálogo</NavLink><NavLink to={`/cotizar${suffix}`}>Cotizar</NavLink>
        <NavLink to="/seguimiento">Seguimiento</NavLink>
      </nav>
      {user ? <button className="button secondary" onClick={() => {
        sessionStorage.removeItem('carsystem-session'); refresh()
      }}>Salir</button> : <Link className="button secondary" to="/ingresar">Acceso al equipo</Link>}
    </div></header>
    {user && <nav className="staff-nav" aria-label="Gestión interna">
      <NavLink to="/bandeja">Bandeja</NavLink><NavLink to="/inventario">Inventario</NavLink>
      {user.role === 'gerencia' && <>
        <NavLink to="/gestion" end>Gerencia</NavLink><NavLink to="/gestion/precios">Precios y ofertas</NavLink>
        <NavLink to="/gestion/campanas">Campañas</NavLink><NavLink to="/gestion/indicadores">Indicadores</NavLink>
        <NavLink to="/gestion/segmentos">Segmentos</NavLink><NavLink to="/gestion/auditoria">Auditoría</NavLink>
      </>}
    </nav>}
    {health?.demo_mode && <div className="demo" role="status">Modo demostración · los envíos están simulados</div>}
    <main id="contenido"><Routes>
      <Route path="/" element={<Home />} />
      <Route path="/catalogo" element={<Catalog />} />
      <Route path="/repuestos/:sku" element={<ProductDetail />} />
      <Route path="/cotizar" element={<QuoteForm />} />
      <Route path="/seguimiento" element={<Access />} />
      <Route path="/seguimiento/:id" element={<QuoteStatus />} />
      <Route path="/ingresar" element={<Login user={user} onChange={refresh} />} />
      <Route path="/bandeja" element={protect(<Inbox />)} />
      <Route path="/bandeja/:id" element={protect(<StaffDetail />)} />
      <Route path="/inventario" element={protect(<Grid kind="inventario" />)} />
      <Route path="/inventario/movimientos" element={protect(<Grid kind="movimientos" />)} />
      <Route path="/gestion" element={protect(<Dashboard />, true)} />
      <Route path="/gestion/precios" element={protect(<Commercial />, true)} />
      {['campanas', 'indicadores', 'segmentos', 'auditoria'].map(kind =>
        <Route key={kind} path={`/gestion/${kind}`} element={protect(<Grid key={kind} kind={kind} />, true)} />)}
      <Route path="*" element={<Page title="Página no encontrada"><Link to="/">Volver a inicio</Link></Page>} />
    </Routes></main>
    <footer><div><Link to="/">Carsystem 360</Link><span>Repuestos y cotizaciones · Colombia</span></div></footer>
  </>
}

createRoot(document.getElementById('root')!).render(<BrowserRouter><App /></BrowserRouter>)
