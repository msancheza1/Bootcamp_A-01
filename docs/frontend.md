# Tienda y portales de Carsystem

## Configuración pública

Si cuentas con la autorización de Carsystem, copia `frontend/.env.example` a `frontend/.env.local`. Configura `VITE_WHATSAPP_NUMBER` en formato internacional, con código de país y sin espacios. Al no configurarlo, los botones quedan deshabilitados. Vuelve a compilar Vite después de cambiar estos valores. Las variables con prefijo `VITE_` se incorporan al sitio público.

La política de privacidad en `/politica-de-privacidad` queda marcada como borrador mientras falte la aprobación institucional. Antes de publicarla, confirma la razón social, el NIT, la dirección, el correo de privacidad, el teléfono, los proveedores que intervienen, el procedimiento para solicitudes, la fecha y la versión. Carga los valores institucionales aprobados en las variables `VITE_PRIVACY_*`.

## Fotografías

La fotografía WebP del motor que aparece en el inicio no representa una referencia del inventario. [Fotografía de Cemrecan Yurtman](https://unsplash.com/photos/the-engine-compartment-of-a-car-with-the-hood-open-sk6fOQYIO1o) · [Licencia Unsplash](https://unsplash.com/license).

El catálogo usa iconos de categoría hasta que se disponga de fotos verificadas por SKU. Para habilitar una imagen, guarda el archivo autorizado y optimizado bajo `frontend/src/assets/products/<SKU>.avif` o `<SKU>.webp` y recompila. Comprueba que la foto corresponda a la referencia anunciada.

## Seguimiento y alcances

El seguimiento público consulta el estado del primer correo de cotización mediante el campo adicional `communication_status` del GET autenticado con clave de consulta. Los campos y permisos previos siguen disponibles. El portal conserva el historial de comunicaciones y recordatorios para el equipo. El identificador corto y las cotizaciones de varios repuestos requieren un diseño posterior de API, permisos y datos. La interfaz actual envía un repuesto por solicitud y conserva la autenticación mediante identificador y clave. Para catálogos o volúmenes de CRM grandes, traslada la búsqueda y los totales globales a endpoints paginados en el servidor.

## Pruebas en navegador

Ejecuta Playwright contra una base SQLite de prueba, con `DEMO_MODE=true` y el expediente autorizado. Los escenarios de asesor y gerencia necesitan cuentas de la base aislada. Define las contraseñas en `CARSYSTEM_E2E_ASESOR_PASSWORD` y `CARSYSTEM_E2E_GERENCIA_PASSWORD` en el entorno de prueba. La suite escribe cotizaciones y puede cambiar temporalmente un precio.
