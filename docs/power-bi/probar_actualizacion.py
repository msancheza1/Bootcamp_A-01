"""Comprueba SQL, los permisos Web y el flujo de ventas en una copia desechable."""
import json
import os
import secrets
import sqlite3
import sys
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory

from datos import DATABASE, HERE, connection, export, load, metrics


def run():
    sys.path.insert(0, str(DATABASE.parents[1]))
    with TemporaryDirectory(prefix='carsystem-bi-') as directory, ExitStack() as cleanup:
        path = Path(directory) / 'prueba.db'
        with closing(connection(DATABASE)) as original, closing(sqlite3.connect(path)) as copy:
            original.backup(copy)
        os.environ.update({
            'APP_ENV': 'production', 'DEMO_MODE': 'true', 'GEMINI_API_KEY': '',
            'DATABASE_URL': f'sqlite:///{path.as_posix()}',
            'SECRET_KEY': secrets.token_urlsafe(40), 'ANALYTICS_API_KEY': secrets.token_urlsafe(40),
            'ROAS_MINIMO': '', 'KPI_TARGETS_JSON': '',
        })
        from fastapi.testclient import TestClient
        from backend.app.cli import create_user
        from backend.app.database import engine
        from backend.app.main import app

        cleanup.callback(engine.dispose)
        temporary_user = 'bi-' + secrets.token_hex(6)
        password = secrets.token_urlsafe(24)
        create_user(temporary_user, 'gerencia', password)
        analytics = {'X-Analytics-Key': os.environ['ANALYTICS_API_KEY']}

        def measure_state():
            with closing(connection(path)) as db:
                data = load(db)
            export(data, Path(directory) / 'extracto')
            return data, metrics(data)

        initial_data, initial = measure_state()
        with TestClient(app) as api:
            assert api.get('/api/reports/kpis').status_code == 401
            assert api.get('/api/reports/kpis', headers={'X-Analytics-Key': 'incorrecta'}).status_code == 401
            assert api.get('/api/reports/segments', headers=analytics).status_code == 401
            initial_api = api.get('/api/reports/kpis', headers=analytics)
            assert initial_api.status_code == 200 and len(initial_api.json()) == 9
            assert next(k['linea_base'] for k in initial_api.json() if k['indicador'] == 'tasa_cierre') == round(initial['historico']['tasa_cierre'], 4)
            campaigns = api.get('/api/reports/campaigns', headers=analytics)
            assert campaigns.status_code == 200
            for row in campaigns.json():
                expected = initial['roas_historico'][row['campana_id']]
                assert row['roas_historico'] == (round(expected, 4) if expected is not None else None)

            sign_in = api.post('/api/auth/login', json={'username': temporary_user, 'password': password})
            staff = {'Authorization': f'Bearer {sign_in.json()["access_token"]}'}
            rfm = api.get('/api/reports/segments', headers=staff)
            assert rfm.status_code == 200
            assert len(rfm.json()) == sum(row['Clientes'] for row in initial_data['RFM'])
            items = [item for item in api.get('/api/products').json() if item['stock'] > 0][:2]
            assert len(items) == 2
            issue = api.post('/api/quotations', json={
                'name': 'Verificación BI aislada', 'email': 'bi-verificacion@example.com',
                'phone': '3000000000', 'segment': 'taller', 'channel': 'web',
                'items': [{'sku': item['sku'], 'quantity': 1} for item in items],
                'data_consent': True, 'follow_up': False,
            })
            assert issue.status_code == 201, issue.status_code
            quote = issue.json()
            registered_data, registered = measure_state()
            assert len(registered_data['Cotizaciones']) == len(initial_data['Cotizaciones']) + 1
            assert len(registered_data['LineasCotizadas']) == len(initial_data['LineasCotizadas']) + 2
            assert registered['pruebas_identificadas'] == initial['pruebas_identificadas'] + 1
            assert registered['operativo_sin_marcas'] == initial['operativo_sin_marcas']
            assert registered['inventario']['Operativo'] == initial['inventario']['Operativo']
            closed = api.patch(f'/api/quotations/{quote["id"]}/close', headers=staff,
                               json={'status': 'ganada', 'reason': 'Verificación BI'})
            assert closed.status_code == 200
            updated_data, updated = measure_state()
            assert len(updated_data['Ventas']) == len(initial_data['Ventas']) + 2
            assert sum(row['EsVenta'] for row in updated_data['Ventas']) == sum(
                row['EsVenta'] for row in initial_data['Ventas']) + 1
            assert sum(row['Ingresos'] for row in updated_data['Ventas']) == sum(
                row['Ingresos'] for row in initial_data['Ventas']) + quote['total_cop']
            assert updated['operativo_sin_marcas'] == initial['operativo_sin_marcas']
            assert updated['inventario']['Operativo'] == initial['inventario']['Operativo'] - 2
            assert len(updated_data['Movimientos']) == len(initial_data['Movimientos']) + 2
            assert updated['correos_confirmados'] == initial['correos_confirmados']
            api_rows = api.get('/api/reports/kpis', headers=analytics).json()
            raw_operational = [row for row in updated_data['Cotizaciones'] if row['Origen'] == 'MVP']
            closed_operational = [row for row in raw_operational if row['Estado'] in ('Ganada', 'Perdida')]
            expected = round(sum(row['Estado'] == 'Ganada' for row in closed_operational) / len(closed_operational), 4)
            assert next(row['actual'] for row in api_rows if row['indicador'] == 'tasa_cierre') == expected
    evidence = {'permisos': 'OK', 'comparacion_api_sql': 'OK', 'antes': initial,
                'al_cotizar': registered, 'despues_de_cerrar': updated,
                'filas_cotizaciones': [len(t['Cotizaciones']) for t in (initial_data, registered_data, updated_data)],
                'filas_ventas': [len(t['Ventas']) for t in (initial_data, registered_data, updated_data)],
                'valor_venta_nueva_cop': quote['total_cop'],
                'validacion': 'Extracción regenerada tres veces desde la copia SQLite'}
    target = HERE / 'local' / 'prueba-actualizacion.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    run()
