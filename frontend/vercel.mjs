const backend = process.env.CARSYSTEM_API_ORIGIN?.trim()

if (!backend) {
  throw new Error('Configura CARSYSTEM_API_ORIGIN con el origen HTTPS de FastAPI en Vercel.')
}

const api = URL.parse(backend)
if (!api || api.protocol !== 'https:' || api.username || api.password || api.pathname !== '/' ||
    api.search || api.hash) {
  throw new Error('CARSYSTEM_API_ORIGIN debe ser un origen HTTPS sin credenciales, ruta ni parámetros.')
}

export const config = {
  framework: 'vite',
  buildCommand: 'npm run build',
  outputDirectory: 'dist',
  rewrites: [
    { source: '/api/:path*', destination: `${api.origin}/api/:path*` },
    {
      source: '/:section(catalogo|repuestos|cotizar|seguimiento|politica-de-privacidad|ingresar|bandeja|inventario|gestion)/:path*',
      destination: '/index.html',
    },
  ],
}
