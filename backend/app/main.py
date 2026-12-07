import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import public, reports, staff
from .automation import demo_mode, work_once
from .database import ROOT, engine
from .marketing import send_roas_alerts
from .quote_schema import upgrade_quote_schema
from .security import secret
from .settings import kpi_targets, roas_threshold

logger = logging.getLogger(__name__)
dist = ROOT / 'frontend' / 'dist'


async def run_deliveries(stop):
    loop = asyncio.get_running_loop()
    next_alert = loop.time()
    while not stop.is_set():
        try:
            await asyncio.to_thread(work_once)
        except Exception:
            logger.error('No se pudo procesar la cola de entregas')
        if loop.time() >= next_alert:
            next_alert = loop.time() + 300
            try:
                await asyncio.to_thread(send_roas_alerts)
            except Exception:
                logger.error('No se pudieron procesar las alertas de ROAS')
        try:
            await asyncio.wait_for(stop.wait(), timeout=2)
        except TimeoutError:
            pass


@asynccontextmanager
async def lifespan(_):
    secret()
    roas_threshold()
    kpi_targets()
    expiry = int(os.getenv('ACCESS_TOKEN_EXPIRE_MINUTES', '60'))
    delay = int(os.getenv('REMINDER_DELAY_MINUTES', '2'))
    if not 1 <= expiry <= 1440 or not 1 <= delay <= 10080:
        raise RuntimeError('Configure tiempos válidos para los tokens y recordatorios')
    if not demo_mode():
        urls = [os.getenv(f'MAKE_{kind}_WEBHOOK_URL', '') for kind in ('QUOTATION', 'REMINDER', 'ROAS')]
        if any(url and not url.startswith('https://') for url in urls):
            raise RuntimeError('Los webhooks de Make deben usar HTTPS')
        if any(urls) and len(os.getenv('MAKE_WEBHOOK_SECRET', '')) < 32:
            raise RuntimeError('Configure MAKE_WEBHOOK_SECRET con al menos 32 caracteres')
    with engine.connect() as connection:
        connection.execute(text('SELECT COUNT(*) FROM inventory'))
    upgrade_quote_schema(engine)
    stop = asyncio.Event()
    worker = asyncio.create_task(run_deliveries(stop))
    try:
        yield
    finally:
        stop.set()
        await worker


app = FastAPI(title='Carsystem 360', version='0.1.0', lifespan=lifespan, docs_url='/api/docs',
              openapi_url='/api/openapi.json', redoc_url='/api/redoc',
              swagger_ui_oauth2_redirect_url='/api/docs/oauth2-redirect')
for router in (public.router, staff.router, reports.router):
    app.include_router(router)


@app.middleware('http')
async def add_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    if request.url.path.startswith('/api'):
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_, exception):
    errors = [{'campo': '.'.join(str(part) for part in error['loc']), 'tipo': error['type']}
              for error in exception.errors()]
    return JSONResponse({'detail': 'Revise los campos del formulario', 'errores': errors}, status_code=422)


@app.get('/api/health')
def health():
    with engine.connect() as connection:
        connection.execute(text('SELECT 1'))
    return {'status': 'ok', 'database': 'sqlite', 'demo_mode': demo_mode()}


if (dist / 'assets').is_dir():
    app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')


@app.get('/{path:path}', include_in_schema=False)
def frontend(path: str):
    if path == 'api' or path.startswith('api/') or '.' in path.rsplit('/', 1)[-1]:
        raise HTTPException(404, 'Recurso no encontrado')
    index = dist / 'index.html'
    if not index.is_file():
        raise HTTPException(503, 'Compile el frontend con npm run build')
    return FileResponse(index, headers={'Cache-Control': 'no-cache'})
