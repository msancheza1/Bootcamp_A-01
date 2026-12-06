import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { ArrowUpRight, Boxes, CarFront, ChartColumn, ClipboardList, FlaskConical, Gauge, LogOut,
  Megaphone, Menu, Search, ShieldCheck, Store, Tags, UsersRound, X } from 'lucide-react'
import type { User } from './api'
import { WhatsApp } from './components'

export function Brand({ to = '/' }: { to?: string }) {
  return <Link className="wordmark" to={to} aria-label="Carsystem 360, inicio">
    <span className="wordmark-icon"><CarFront size={22} aria-hidden="true" /></span>
    <span>Carsystem<span className="brand-360">360</span></span>
  </Link>
}

function Demo({ visible }: { visible: boolean }) {
  return visible && <div className="demo" role="status"><FlaskConical size={15} />
    Entorno de prueba: las operaciones se guardan en la base de datos, pero las comunicaciones por correo están simuladas.
  </div>
}

export function PublicLayout({ user, demo }: { user?: User; demo: boolean }) {
  const { search } = useLocation()
  const campaign = new URLSearchParams(search).get('c')
  const suffix = campaign ? `?c=${encodeURIComponent(campaign)}` : ''
  return <div className="public-shell">
    <a href="#contenido" className="skip">Saltar al contenido</a>
    <header className="site-header"><div className="header-inner">
      <Brand to={`/${suffix}`} />
      <nav aria-label="Principal"><NavLink to={`/catalogo${suffix}`}>Catálogo</NavLink>
        <NavLink to={`/cotizar${suffix}`}>Cotizar</NavLink><NavLink to="/seguimiento">Seguimiento</NavLink></nav>
      <Link className="button secondary team-link" to={user ? (user.role === 'gerencia' ? '/gestion' : '/bandeja') : '/ingresar'}>
        {user ? 'Portal del equipo' : 'Acceso al equipo'} <ArrowUpRight size={16} /></Link>
    </div></header>
    <Demo visible={demo} />
    <main id="contenido"><Outlet /></main>
    <footer className="site-footer"><div className="footer-inner">
      <div><Brand to={`/${suffix}`} /><p>Catálogo y cotizaciones de repuestos automotrices.</p></div>
      <div><h2>Navegación</h2><Link to={`/catalogo${suffix}`}>Catálogo</Link><Link to={`/cotizar${suffix}`}>Solicitar cotización</Link><Link to="/seguimiento">Consultar cotización</Link></div>
      <div><h2>Contacto</h2><WhatsApp /></div>
      <div><h2>Privacidad</h2><Link to="/politica-de-privacidad">Política de Tratamiento de Datos Personales</Link></div>
    </div></footer>
  </div>
}

const groups = [
  { title: 'Operación', links: [
    { route: '/gestion', title: 'Resumen', icon: Gauge, leader: true, exact: true },
    { route: '/bandeja', title: 'Gestión comercial', icon: ClipboardList },
    { route: '/inventario', title: 'Inventario', icon: Boxes },
    { route: '/gestion/precios', title: 'Precios y ofertas', icon: Tags, leader: true },
  ] },
  { title: 'Negocio', links: [
    { route: '/gestion/segmentos', title: 'Clientes y segmentación', icon: UsersRound, leader: true },
    { route: '/gestion/campanas', title: 'Marketing', icon: Megaphone, leader: true },
    { route: '/gestion/indicadores', title: 'Analítica', icon: ChartColumn, leader: true },
    { route: '/gestion/auditoria', title: 'Seguridad y auditoría', icon: ShieldCheck, leader: true },
  ] },
]

export function AdminLayout({ user, demo, onLogout }: { user: User; demo: boolean; onLogout: () => void }) {
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const isManager = user.role === 'gerencia'
  useEffect(() => setOpen(false), [location.pathname])
  return <div className={`admin-shell ${open ? 'nav-open' : ''}`}>
    <a href="#contenido" className="skip">Saltar al contenido</a>
    <aside className="admin-sidebar" id="admin-sidebar">
      <Brand to={isManager ? '/gestion' : '/bandeja'} />
      <nav aria-label="Portal de trabajo">
        {groups.map(group => {
          const links = group.links.filter(link => !link.leader || isManager)
          return links.length > 0 && <div className="nav-group" key={group.title}><p>{group.title}</p>
            {links.map(({ route, title, icon: Icon, exact }) =>
              <NavLink key={route} to={route} end={exact}><Icon size={19} />{title}</NavLink>)}</div>
        })}
        <div className="nav-group"><p>Tienda</p><Link to="/catalogo"><Store size={19} /> Consultar catálogo <ArrowUpRight size={14} /></Link>
          <Link to="/cotizar"><Search size={19} /> Crear solicitud <ArrowUpRight size={14} /></Link></div>
      </nav>
      <div className="nav-profile">
        <span className="profile-avatar" aria-hidden="true">{user.username.slice(0, 2).toUpperCase()}</span>
        <div><strong>{user.username}</strong><small>{isManager ? 'Gerencia' : 'Asesor'}</small></div>
        <button type="button" onClick={onLogout} className="icon-button" title="Cerrar sesión" aria-label="Cerrar sesión"><LogOut size={19} /></button>
      </div>
    </aside>
    <div className="admin-content">
      <header className="admin-topbar">
        <button className="icon-button nav-toggle" type="button" aria-label={open ? 'Cerrar menú' : 'Abrir menú'}
          aria-expanded={open} aria-controls="admin-sidebar" onClick={() => setOpen(value => !value)}>{open ? <X /> : <Menu />}</button>
        <span>{isManager ? 'Portal de gerencia' : 'Portal del asesor'}</span>
        <Link className="text-link" to="/">Ir a la tienda <ArrowUpRight size={16} /></Link>
      </header>
      <Demo visible={demo} />
      <main id="contenido"><Outlet /></main>
    </div>
  </div>
}
