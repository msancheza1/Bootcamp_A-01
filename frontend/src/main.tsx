import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { api, sessionToken, type User, useApi } from './api'
import { Feedback, Page, ToastProvider } from './components'
import { Catalog, Home } from './catalog'
import { Access, ProductDetail, QuoteForm, QuoteStatus } from './customer'
import { Commercial, Dashboard, Grid, Inbox, Login, StaffDetail } from './staff'
import { AdminLayout, PublicLayout } from './layouts'
import { Privacy } from './privacy'
import '@fontsource-variable/inter'
import './style.css'

function App() {
  const [user, setUser] = useState<User>()
  const [checking, setChecking] = useState(Boolean(sessionToken()))
  const { data: health } = useApi<{ demo_mode: boolean }>('/health')
  const { pathname, search } = useLocation()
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
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])
  function manager(node: ReactNode) {
    return user?.role === 'gerencia' ? node : <Page title="Acceso restringido">
      <p>Esta sección es exclusiva de gerencia.</p><Link className="text-link" to="/bandeja">Volver a la bandeja</Link>
    </Page>
  }
  const demo = Boolean(health?.demo_mode)
  const portal = checking ? <Page title="Acceso al equipo"><Feedback loading /></Page> : user ?
    <AdminLayout user={user} demo={demo} onLogout={() => { sessionStorage.removeItem('carsystem-session'); refresh() }} /> :
    <Navigate to="/ingresar" replace />
  return <Routes>
    <Route element={<PublicLayout user={user} demo={demo} />}>
      <Route path="/" element={<Home />} />
      <Route path="/catalogo" element={<Catalog />} />
      <Route path="/repuestos/:sku" element={<ProductDetail />} />
      <Route path="/cotizar" element={<QuoteForm key={search} />} />
      <Route path="/cotizar/confirmacion/:id" element={<QuoteStatus confirmation />} />
      <Route path="/seguimiento" element={<Access />} />
      <Route path="/seguimiento/:id" element={<QuoteStatus />} />
      <Route path="/politica-de-privacidad" element={<Privacy />} />
      <Route path="/ingresar" element={<Login user={user} onChange={refresh} />} />
      <Route path="*" element={<Page title="Página no encontrada"><Link className="text-link" to="/">Volver a inicio</Link></Page>} />
    </Route>
    <Route element={portal}>
      <Route path="/bandeja" element={<Inbox />} />
      <Route path="/bandeja/:id" element={<StaffDetail key={pathname} />} />
      <Route path="/inventario" element={<Grid kind="inventario" />} />
      <Route path="/inventario/movimientos" element={<Grid kind="movimientos" />} />
      <Route path="/gestion" element={manager(<Dashboard />)} />
      <Route path="/gestion/precios" element={manager(<Commercial />)} />
      {['campanas', 'indicadores', 'segmentos', 'auditoria'].map(kind =>
        <Route key={kind} path={`/gestion/${kind}`} element={manager(<Grid key={kind} kind={kind} />)} />)}
    </Route>
  </Routes>
}

createRoot(document.getElementById('root')!).render(<BrowserRouter><ToastProvider><App /></ToastProvider></BrowserRouter>)
