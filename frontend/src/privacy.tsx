import { ExternalLink, ShieldCheck } from 'lucide-react'
import { Page } from './components'
import { lawUrl, publicConfig } from './public-config'

export function Privacy() {
  const privacy = publicConfig.privacy
  const complete = Boolean(privacy.legalName && privacy.taxId && privacy.address && privacy.email &&
    privacy.phone && privacy.approvedVersion && privacy.approvedDate)
  return <Page title="Política de Tratamiento de Datos Personales" className="policy-page"
    intro={complete ? `Versión ${privacy.approvedVersion} · ${privacy.approvedDate}` : 'Borrador v0.1 · 6 de diciembre de 2026'}>
    {!complete && <aside className="callout warning"><ShieldCheck />
      <div><strong>Pendiente de validación institucional</strong><p>Antes de publicar, Carsystem debe validar este texto, identificar al responsable y habilitar canales para ejercer los derechos.</p></div>
    </aside>}
    <article className="panel policy-body">
      <section><h2>Responsable del tratamiento</h2>
        <p>{privacy.legalName || 'Carsystem. Razón social pendiente de confirmación.'}</p>
        <dl><dt>NIT</dt><dd>{privacy.taxId || 'Pendiente'}</dd><dt>Dirección</dt><dd>{privacy.address || 'Pendiente'}</dd></dl>
      </section>
      <section><h2>Datos recopilados y finalidades</h2>
        <p>Al cotizar solicitamos nombre, correo, teléfono, tipo de cliente, referencia y cantidad. También guardamos las observaciones que decidas enviar, el estado de la solicitud y tus autorizaciones.</p>
        <p>Usamos la información para gestionar solicitudes y cotizaciones, comprobar existencias, responder preguntas y realizar las comunicaciones necesarias para atender cada solicitud. Los recordatorios comerciales requieren una autorización independiente y opcional.</p>
      </section>
      <section><h2>Derechos del titular</h2>
        <p>Puedes conocer, actualizar y rectificar tus datos, pedir prueba de la autorización, conocer el uso de tu información, acceder gratuitamente a tus datos y presentar quejas ante la Superintendencia de Industria y Comercio en los términos legales. También puedes solicitar la revocación de la autorización o la supresión de los datos cuando proceda.</p>
      </section>
      <section><h2>Consultas, correcciones y revocación</h2>
        <p>Presenta tu solicitud por el canal de privacidad indicado abajo. Indica el derecho que deseas ejercer, tu nombre, un medio de respuesta y el identificador de la cotización si lo tienes. El responsable verifica la identidad por un medio seguro, revisa la solicitud y responde dentro del plazo aplicable. Para una corrección, identifica los datos que quieres actualizar. Para una supresión o revocación, indica su alcance.</p>
        <p>Puedes cancelar los recordatorios comerciales desde el seguimiento de la cotización con tu clave de consulta. Para una revocación más amplia, usa el canal de privacidad. La supresión se evalúa según las obligaciones legales o contractuales aplicables.</p>
      </section>
      <section><h2>Seguridad y proveedores tecnológicos</h2>
        <p>El acceso del equipo se controla por roles. La consulta del cliente requiere una clave individual. Se mantienen registros de operaciones y se prevén copias de respaldo con acceso restringido.</p>
        <p>Según la configuración del servicio, Make puede coordinar comunicaciones y el proveedor de correo procesa los datos necesarios para enviarlas. Gemini recibe contexto acotado para generar borradores y el asesor revisa las respuestas. El responsable debe confirmar los proveedores habilitados y sus condiciones de tratamiento antes de publicar.</p>
      </section>
      <section><h2>Canales para ejercer tus derechos</h2>
        <p>Correo de privacidad: {privacy.email ? <a href={`mailto:${privacy.email}`}>{privacy.email}</a> : 'Pendiente de habilitación'}.</p>
        <p>Teléfono de privacidad: {privacy.phone || 'Pendiente de habilitación'}.</p>
      </section>
      <section><h2>Marco legal</h2>
        <p>La Ley 1581 de 2012 establece los derechos del titular en el artículo 8, la autorización previa e informada en el artículo 9 y el deber de informar al solicitar la autorización en el artículo 12.</p>
        <a className="button secondary" href={lawUrl} target="_blank" rel="noopener noreferrer">Consultar Ley 1581 de 2012 <ExternalLink size={16} /></a>
      </section>
    </article>
  </Page>
}
