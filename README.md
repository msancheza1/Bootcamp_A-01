# Carsystem 360 · Bootcamp A-02

MVP para consultar repuestos, cotizar, confirmar ventas y reconciliar existencias del caso Carsystem. React, Vite, TypeScript y Tailwind consumen FastAPI. SQLAlchemy gestiona SQLite. FastAPI sirve la interfaz compilada y concentra precios, roles, inventario y conexiones externas.

## Ejecutar el proyecto

Requisitos: Python 3.11 o superior, Node.js 20.19+ o 22.12+ y npm. Desde la raíz del repositorio:

```powershell
.\iniciar.bat "C:\Users\User\Downloads\DATOS.xlsx"
```

```bash
bash iniciar.sh /ruta/autorizada/DATOS.xlsx
```

Abre [Carsystem 360](http://127.0.0.1:8000) o [Swagger](http://127.0.0.1:8000/api/docs). Los scripts también reconocen `data/raw/DATOS.xlsx`. Windows revisa Descargas. El archivo, la base `database/carsystem.db` y el archivo `.env` son locales y están excluidos de Git. Arrancar otra vez con el mismo Excel preserva las cotizaciones y el stock operativo.

El catálogo y la cotización pública quedan disponibles tras cargar el expediente. Para dar acceso al equipo, ejecuta estos comandos desde la raíz. La contraseña se solicita sin mostrarla y debe tener al menos 12 caracteres.

```powershell
.\.venv\Scripts\python.exe -m backend.app.cli user asesor asesor
.\.venv\Scripts\python.exe -m backend.app.cli user gerencia gerencia
```

En Linux usa `.venv/bin/python`. El arranque también admite `CARSYSTEM_INITIAL_ASESOR_PASSWORD` y `CARSYSTEM_INITIAL_GERENCIA_PASSWORD` como variables de entorno de aprovisionamiento. Elimina estas variables del entorno después de crear las cuentas.

## Despliegue web en Vercel

Importa el repositorio en Vercel con **Root Directory** en `frontend` y **Framework Preset** en **Vite**. Configura `CARSYSTEM_API_ORIGIN` con el origen HTTPS público donde se ejecute FastAPI, por ejemplo `https://api.tu-dominio.com`. En Preview usa el origen de una API de pruebas. Vercel sirve React y reenvía `/api/*` a ese origen para conservar el mismo dominio en el navegador.

Ejecuta FastAPI en un servidor con almacenamiento persistente para SQLite y un proceso activo para la cola de Make. Configura las URLs de los webhooks y las credenciales en ese servidor. En Make, apunta el callback a `https://api.tu-dominio.com/api/webhooks/make` con el dominio real de FastAPI.

Verifica que `/catalogo` abra directamente y que `/api/health` responda desde el dominio de Vercel. Antes de activar los envíos a clientes, verifica un evento sintético autorizado desde la cotización hasta Gmail y el estado `enviado` en SQLite.

## Flujo de demostración

1. Abre **Cotizar**, selecciona una referencia y usa **Agregar otro repuesto**. La API emite una sola cotización vigente por siete días si hay existencias para todas las líneas.
2. Solicita más unidades que las disponibles en una línea. Inicia sesión como asesor, revisa las existencias por referencia y confirma una respuesta.
3. Cierra una cotización válida como ganada y comprueba el movimiento de cada referencia. La venta se registra por el total de la cotización. Una cotización perdida conserva el saldo.
4. Entra como gerencia para revisar los nueve indicadores, campañas, reglas, ofertas, segmentos y auditoría.

El modo demostración identifica los envíos simulados. Configura una clave nueva y un modelo habilitado en `GEMINI_API_KEY` y `GEMINI_MODEL` para habilitar borradores. Para correos y alertas reales configura los webhooks, un secreto compartido y `DEMO_MODE=false`. El conector Web de Power BI se configura con `ANALYTICS_API_KEY`. Los detalles están en [integraciones](docs/integraciones.md).

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
$env:CARSYSTEM_TEST_XLSX = "C:\Users\User\Downloads\DATOS.xlsx"
.\.venv\Scripts\python.exe -m pytest -q backend/tests
npm --prefix frontend run build
```

Para probar con navegador, levanta una base SQLite de pruebas con el expediente. Instala Chromium para Playwright con `npx playwright install chromium` desde `frontend`, o usa `CARSYSTEM_BROWSER=msedge` si Edge está instalado. Ejecuta `npm run test:e2e` desde `frontend`. La suite usa `http://127.0.0.1:8000` por defecto y escribe una solicitud de prueba. Cambia el puerto con `CARSYSTEM_E2E_URL`.

## Referencias del equipo

- [Modelo histórico, calidad de datos e indicadores](docs/datos.md)
- [Reglas de negocio, contenidos y lanzamiento](docs/negocio.md)
- [Tienda, portales, fotografías y configuración pública](docs/frontend.md)
- [Seguridad y contrato REST](docs/seguridad.md)
- [Gemini, Make y Power BI](docs/integraciones.md)
- [Despliegue en AWS y respaldo](docs/despliegue.md)
- [Uso de IA, evaluación y casos](docs/uso-ia.md)
- [Aportes del equipo](docs/aportes.md)

En Windows, `powershell -File tools/verificar-sqlexpress.ps1` comprueba la instancia local `.\SQLEXPRESS` con autenticación integrada. En el MVP, la base de datos configurada es SQLite.
