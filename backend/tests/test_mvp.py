import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select, text
from sqlalchemy.orm import sessionmaker

from backend.app import ai, automation, cli, import_data, main, marketing, public, reports, security, staff
from backend.app.commercial import calculate_price
from backend.app.database import database_engine
from backend.app.import_data import TABLES
from backend.app.models import Delivery, Inventory, MarketingAlert, Offer, Quotation, Sale, now
from backend.app.quote_schema import upgrade_quote_schema


@pytest.fixture
def database(tmp_path, monkeypatch):
    engine = database_engine(f'sqlite:///{(tmp_path / "mvp.db").as_posix()}')
    session = sessionmaker(bind=engine, expire_on_commit=False)
    for module in (ai, automation, cli, import_data, marketing, public, reports, security, staff):
        monkeypatch.setattr(module, 'Session', session)
    monkeypatch.setattr(import_data, 'engine', engine)
    monkeypatch.setattr(main, 'engine', engine)
    monkeypatch.setattr(security, 'attempts', {})
    monkeypatch.setenv('SECRET_KEY', uuid4().hex + uuid4().hex)
    monkeypatch.setenv('DEMO_MODE', 'true')
    monkeypatch.setenv('ANALYTICS_API_KEY', 'fixture-analytics')
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    monkeypatch.delenv('MAKE_API_KEY', raising=False)
    monkeypatch.delenv('ROAS_MINIMO', raising=False)
    try:
        yield engine, session
    finally:
        engine.dispose()


@pytest.fixture
def client(database, monkeypatch):
    _, session = database
    import_data.initialize()
    monkeypatch.setattr(main, 'work_once', lambda: None)
    with session.begin() as db:
        db.execute(insert(TABLES['productos']), [
            {'sku': 'DEMO-1', 'producto': 'Repuesto de prueba', 'categoria': 'Pruebas', 'marca': 'Prueba',
             'precio_cop': 150, 'compatibilidad': 'Vehículo de prueba 2024'},
            {'sku': 'DEMO-2', 'producto': 'Complemento de prueba', 'categoria': 'Pruebas', 'marca': 'Prueba',
             'precio_cop': 120, 'compatibilidad': 'Vehículo de prueba 2024'},
        ])
        db.execute(insert(TABLES['inventario']), [
            {'sku': 'DEMO-1', 'producto': 'Repuesto de prueba', 'stock_fisico': 3, 'stock_registrado': 5},
            {'sku': 'DEMO-2', 'producto': 'Complemento de prueba', 'stock_fisico': 2, 'stock_registrado': 2},
        ])
        db.add_all([Inventory(sku='DEMO-1', stock=3, price_cop=150, cost_cop=100),
                    Inventory(sku='DEMO-2', stock=2, price_cop=120, cost_cop=70)])
    credentials = {}
    for role in ('asesor', 'gerencia'):
        credentials[role] = uuid4().hex
        cli.create_user(role, role, credentials[role])
    with TestClient(main.app) as api:
        def login(role):
            response = api.post('/api/auth/login', json={'username': role, 'password': credentials[role]})
            assert response.status_code == 200
            return {'Authorization': f'Bearer {response.json()["access_token"]}'}
        yield api, login


def request_quote(api, quantity=1, **overrides):
    headers = overrides.pop('headers', {})
    return api.post('/api/quotations', headers=headers, json={
        'name': 'Cliente de prueba', 'email': 'cliente@example.com', 'phone': '3000000000',
        'segment': 'taller', 'sku': 'DEMO-1', 'quantity': quantity, 'data_consent': True,
        'follow_up': True, **overrides,
    })


def request_multi(api, first=2, second=1):
    return request_quote(api, quantity=None, sku=None, items=[
        {'sku': 'DEMO-1', 'quantity': first}, {'sku': 'DEMO-2', 'quantity': second},
    ])


def test_multi_quote_prices_delivery_and_atomic_sale(client, database, monkeypatch):
    api, login = client
    manager = login('gerencia')
    assert api.put('/api/commercial/rules/taller', headers=manager,
                   json={'discount_bps': 1000, 'margin_bps': 1000}).status_code == 200
    offer = {
        'sku': 'DEMO-2', 'name': 'Oferta para segunda referencia', 'discount_bps': 2500,
        'starts_at': (now() - timedelta(minutes=1)).isoformat() + 'Z',
        'ends_at': (now() + timedelta(minutes=1)).isoformat() + 'Z',
    }
    assert api.post('/api/commercial/offers', headers=manager, json=offer).status_code == 201
    response = request_multi(api)
    assert response.status_code == 201
    quote = response.json()
    assert quote['status'] == 'enviada' and quote['automatic'] and quote['total_cop'] == 360
    assert quote['items'] == [
        {'sku': 'DEMO-1', 'quantity': 2, 'unit_price_cop': 135, 'subtotal_cop': 270},
        {'sku': 'DEMO-2', 'quantity': 1, 'unit_price_cop': 90, 'subtotal_cop': 90},
    ]
    assert quote['cross_sell_sku'] is None
    assert [api.get(f'/api/products/DEMO-{i}').json()['stock'] for i in (1, 2)] == [3, 2]
    public_path = f'/api/customer/quotations/{quote["id"]}'
    assert api.get(public_path).status_code == 404
    assert api.get(public_path, headers={'X-Quote-Token': quote['access_token']}).json()['items'] == quote['items']

    sent = []
    def fake_post(url, *, json, headers, timeout):
        sent.append(json)
        return httpx.Response(202, request=httpx.Request('POST', url))

    monkeypatch.setenv('DEMO_MODE', 'false')
    monkeypatch.setenv('MAKE_WEBHOOK_SECRET', 'fixture-only')
    monkeypatch.setenv('MAKE_QUOTATION_WEBHOOK_URL', 'https://example.com/test')
    monkeypatch.setattr(automation.httpx, 'post', fake_post)
    automation.work_once()
    assert len(sent) == 1 and sent[0]['total_cop'] == 360
    assert [part['subtotal_cop'] for part in sent[0]['items']] == [270, 90]

    path = f'/api/quotations/{quote["id"]}/close'
    decision = {'status': 'ganada', 'reason': 'Venta de ambos repuestos'}
    assert api.patch(path, headers=manager, json=decision).status_code == 200
    assert api.patch(path, headers=manager, json=decision).status_code == 409
    assert [api.get(f'/api/products/DEMO-{i}').json()['stock'] for i in (1, 2)] == [1, 1]
    movements = api.get('/api/inventory/movements', headers=manager).json()
    assert {(line['sku'], line['quantity']) for line in movements} == {('DEMO-1', -2), ('DEMO-2', -1)}
    with database[1]() as db:
        sale = db.get(Sale, quote['id'])
        assert sale.value_cop == 360 and len(list(db.scalars(select(Sale)))) == 1


def test_multi_quote_with_shortage_cannot_partially_close(client):
    api, login = client
    quote = request_multi(api, second=3).json()
    assert quote['status'] == 'pendiente' and not quote['automatic'] and quote['total_cop'] is None
    assert all(line['unit_price_cop'] is None for line in quote['items'])
    staff_headers = login('asesor')
    path = f'/api/quotations/{quote["id"]}'
    assert api.patch(f'{path}/respond', headers=staff_headers, json={'response': 'Pendiente de reposición'}).status_code == 200
    response = api.patch(f'{path}/close', headers=staff_headers, json={'status': 'ganada', 'reason': 'Prueba'})
    assert response.status_code == 409 and 'DEMO-2' in response.json()['detail']
    assert [api.get(f'/api/products/DEMO-{i}').json()['stock'] for i in (1, 2)] == [3, 2]
    assert api.get('/api/inventory/movements', headers=staff_headers).json() == []


def test_quote_rejects_invalid_lines_without_creating_request(client):
    api, login = client
    assert request_quote(api, items=[{'sku': 'DEMO-2', 'quantity': 1}]).status_code == 422
    for entries, expected in (
        ([], 422),
        ([{'sku': 'DEMO-1', 'quantity': 1}, {'sku': 'DEMO-1', 'quantity': 2}], 422),
        ([{'sku': 'DEMO-1', 'quantity': 1}, {'sku': 'DEMO-2', 'quantity': 1001}], 422),
        ([{'sku': 'DEMO-1', 'quantity': 1}, {'sku': 'NO-EXISTE', 'quantity': 1}], 404),
    ):
        assert request_quote(api, quantity=None, sku=None, items=entries).status_code == expected
    assert api.get('/api/quotations', headers=login('asesor')).json() == []


def test_migration_preserves_legacy_movements_and_quote(client, database):
    api, login = client
    headers = login('asesor')
    old = request_quote(api).json()
    close = {'status': 'ganada', 'reason': 'Venta anterior'}
    assert api.patch(f'/api/quotations/{old["id"]}/close', headers=headers, json=close).status_code == 200
    previous = api.get('/api/inventory/movements', headers=headers).json()[0]
    engine, _ = database
    with engine.begin() as connection:
        connection.execute(text('BEGIN IMMEDIATE'))
        connection.execute(text('DROP TABLE quotation_items'))
        connection.execute(text('ALTER TABLE inventory_movements RENAME TO test_current_movements'))
        connection.execute(text(
            'CREATE TABLE inventory_movements ('
            'id INTEGER PRIMARY KEY, quotation_id TEXT NOT NULL UNIQUE REFERENCES quotations(id), '
            'sku TEXT NOT NULL REFERENCES inventory(sku), quantity INTEGER NOT NULL, '
            'actor TEXT NOT NULL REFERENCES users(username), at DATETIME NOT NULL)'
        ))
        connection.execute(text('INSERT INTO inventory_movements SELECT * FROM test_current_movements'))
        connection.execute(text('DROP TABLE test_current_movements'))
    upgrade_quote_schema(engine)
    upgrade_quote_schema(engine)
    viewed = api.get(f'/api/quotations/{old["id"]}', headers=headers).json()
    assert viewed['items'] == old['items'] and viewed['total_cop'] == old['total_cop']
    new = request_multi(api, first=1, second=1).json()
    assert api.patch(f'/api/quotations/{new["id"]}/close', headers=headers, json=close).status_code == 200
    movements = api.get('/api/inventory/movements', headers=headers).json()
    assert len(movements) == 3 and previous in movements
    with engine.connect() as connection:
        assert connection.execute(text('PRAGMA foreign_key_check')).all() == []


@pytest.mark.parametrize('price,cost,discount,margin,expected', [
    (150, 100, 0, 0, 150),
    (150, 100, 1000, 0, 135),
    (150, 100, 4000, 1000, 112),
    (101, 0, 5000, 0, 51),
    (100, 80, 9999, 2000, 100),
])
def test_pricing(price, cost, discount, margin, expected):
    assert calculate_price(price, cost, discount, margin) == expected


def test_stock_quote_and_close_once(client):
    api, login = client
    assert api.get('/api/health').json()['database'] == 'sqlite'
    assert api.get('/api/openapi.json').status_code == 200
    assert len(api.get('/api/products?vehicle=prueba&year=2024&available=true').json()) == 2
    answer = request_quote(api, 2)
    assert answer.status_code == 201, answer.text
    quote = answer.json()
    assert quote['status'] == 'enviada' and quote['total_cop'] == 300
    assert api.get('/api/products/DEMO-1').json()['stock'] == 3
    assert api.get(f'/api/customer/quotations/{quote["id"]}').status_code == 404
    key = {'X-Quote-Token': quote['access_token']}
    public_status = api.get(f'/api/customer/quotations/{quote["id"]}', headers=key)
    assert public_status.status_code == 200
    assert public_status.json()['communication_status'] == 'pendiente'
    assert 'email' not in public_status.json()
    assert api.delete(f'/api/customer/quotations/{quote["id"]}/consent', headers=key).json()['follow_up'] is False
    staff = login('asesor')
    path = f'/api/quotations/{quote["id"]}/close'
    won = {'status': 'ganada', 'reason': 'Venta confirmada'}
    assert api.patch(path, headers=staff, json=won).status_code == 200
    assert api.patch(path, headers=staff, json=won).status_code == 409
    assert api.get('/api/products/DEMO-1').json()['stock'] == 1
    assert len(api.get('/api/inventory/movements', headers=staff).json()) == 1


def test_insufficient_stock_and_lost_quote(client):
    api, login = client
    quote = request_quote(api, 4).json()
    assert quote['status'] == 'pendiente' and quote['total_cop'] is None
    staff = login('asesor')
    path = f'/api/quotations/{quote["id"]}'
    detail = api.get(path, headers=staff).json()
    assert detail['ai_status'] == 'manual' and not detail['deliveries']
    assert api.patch(f'{path}/respond', headers=staff, json={'response': 'Confirmamos con bodega.'}).status_code == 200
    assert api.patch(f'{path}/close', headers=staff, json={'status': 'ganada', 'reason': 'Venta'}).status_code == 409
    assert api.patch(f'{path}/close', headers=staff, json={'status': 'perdida', 'reason': 'Sin stock'}).status_code == 200
    assert api.get('/api/products/DEMO-1').json()['stock'] == 3


def test_concurrent_sales_cannot_oversell(client):
    api, login = client
    first, second = [request_quote(api, 2).json() for _ in range(2)]
    staff = login('asesor')

    def sell(quote):
        response = api.patch(f'/api/quotations/{quote["id"]}/close', headers=staff,
                             json={'status': 'ganada', 'reason': 'Venta confirmada en prueba'})
        return response.status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(sell, (first, second))) == [200, 409]
    assert api.get('/api/products/DEMO-1').json()['stock'] == 1
    assert len(api.get('/api/inventory/movements', headers=staff).json()) == 1


def test_authorization_and_offer(client, database):
    api, login = client
    staff, manager = login('asesor'), login('gerencia')
    assert api.get('/api/audit').status_code == 401
    assert api.get('/api/audit', headers=staff).status_code == 403
    assert api.get('/api/reports/segments', headers={'X-Analytics-Key': 'fixture-analytics'}).status_code == 401
    assert len(api.get('/api/reports/kpis', headers={'X-Analytics-Key': 'fixture-analytics'}).json()) == 9
    change = {'price_cop': 200}
    assert api.patch('/api/products/DEMO-1/price', json=change, headers=staff).status_code == 403
    assert api.patch('/api/products/DEMO-1/price', json=change, headers=manager).status_code == 200
    assert api.put('/api/commercial/rules/taller', headers=manager,
                   json={'discount_bps': 1000, 'margin_bps': 2000}).status_code == 200
    offer = {'name': 'Oferta temporal', 'sku': 'DEMO-1', 'discount_bps': 5000,
             'starts_at': (now() - timedelta(hours=1)).isoformat() + 'Z',
             'ends_at': (now() + timedelta(hours=1)).isoformat() + 'Z'}
    assert api.post('/api/commercial/offers', json=offer, headers=manager).status_code == 201
    assert request_quote(api).json()['total_cop'] == 125
    _, session = database
    with session.begin() as db:
        stored = db.scalar(select(Offer))
        stored.starts_at, stored.ends_at = now() - timedelta(days=2), now() - timedelta(days=1)
    assert request_quote(api).json()['total_cop'] == 180
    assert api.get('/api/audit', headers=manager).status_code == 200


def test_cross_sell_requires_customer_key(client):
    api, login = client
    first = request_quote(api).json()
    assert first['cross_sell_sku'] == 'DEMO-2'
    assert request_quote(api, sku='DEMO-2', related_to=first['id']).status_code == 404
    linked = request_quote(api, sku='DEMO-2', related_to=first['id'],
                           headers={'X-Quote-Token': first['access_token']})
    assert linked.status_code == 201, linked.text
    staff = login('asesor')
    for quote in (first, linked.json()):
        assert api.patch(f'/api/quotations/{quote["id"]}/close', headers=staff,
                         json={'status': 'ganada', 'reason': 'Venta'}).status_code == 200
    metrics = api.get('/api/reports/kpis', headers={'X-Analytics-Key': 'fixture-analytics'}).json()
    assert next(row['actual'] for row in metrics if row['indicador'] == 'venta_cruzada') == 1


def test_make_confirmations_and_reminder_limit(client, database, monkeypatch):
    api, _ = client
    _, session = database
    quote = request_quote(api).json()
    monkeypatch.setenv('DEMO_MODE', 'false')
    monkeypatch.setenv('MAKE_WEBHOOK_SECRET', 'fixture-only')
    monkeypatch.setenv('MAKE_API_KEY', 'fixture-make-api-key')
    for name in ('QUOTATION', 'REMINDER'):
        monkeypatch.setenv(f'MAKE_{name}_WEBHOOK_URL', 'https://example.com/test')
    sent = []
    def fake_post(url, *, json, headers, timeout):
        sent.append((json, headers))
        return httpx.Response(202, request=httpx.Request('POST', url))
    monkeypatch.setattr(automation.httpx, 'post', fake_post)
    for index in range(3):
        automation.work_once()
        event, headers = sent[index]
        assert event['event_id'] == headers['Idempotency-Key']
        assert headers['x-make-apikey'] == 'fixture-make-api-key'
        assert headers['X-Webhook-Secret'] == 'fixture-only'
        assert event['cotizacion_id'] == quote['id'] and event['automatica']
        assert event['tratamiento_autorizado'] and event['seguimiento_autorizado']
        assert event['tipo'] == ('cotizacion' if index == 0 else 'recordatorio')
        assert event['secuencia'] == max(1, index)
        assert 'baja_url' not in event
        with session() as db:
            assert db.get(Delivery, event['event_id']).status == 'aceptado'
        payload = {'event_id': event['event_id'], 'status': 'enviado'}
        assert api.post('/api/webhooks/make', json=payload).status_code == 401
        assert api.post('/api/webhooks/make', json=payload,
                        headers={'X-Webhook-Secret': 'fixture-only'}).json()['status'] == 'enviado'
        public_status = api.get(f'/api/customer/quotations/{quote["id"]}',
                                headers={'X-Quote-Token': quote['access_token']})
        assert public_status.json()['communication_status'] == 'enviado'
        assert 'deliveries' not in public_status.json()
        with session.begin() as db:
            db.get(Delivery, event['event_id']).sent_at = now() - timedelta(minutes=3)
    automation.work_once()
    assert len(sent) == 3 and sent[1][0]['variante'] in ('A', 'B')
    assert sent[1][0]['variante'] == sent[2][0]['variante']
    with session() as db:
        assert db.get(Quotation, quote['id']).follow_up


def test_make_manual_dispatch_retries_http_error_without_logging_secrets(client, database, monkeypatch, caplog):
    api, login = client
    _, session = database
    quote = request_quote(api, 4, follow_up=False).json()
    adviser = login('asesor')
    assert api.patch(f'/api/quotations/{quote["id"]}/respond', headers=adviser,
                     json={'response': 'Respuesta sintética de asesor.'}).status_code == 200
    monkeypatch.setenv('DEMO_MODE', 'false')
    monkeypatch.setenv('MAKE_WEBHOOK_SECRET', 'fixture-only')
    monkeypatch.setenv('MAKE_QUOTATION_WEBHOOK_URL', 'https://example.com/private-hook-token')
    sent = []

    def fake_post(url, *, json, headers, timeout):
        sent.append((json, headers))
        return httpx.Response(429 if len(sent) == 1 else 200,
                              text='body-containing-private-data', request=httpx.Request('POST', url))

    monkeypatch.setattr(automation.httpx, 'post', fake_post)
    automation.work_once()
    event, headers = sent[0]
    assert event['tipo'] == 'cotizacion' and not event['automatica']
    assert event['tratamiento_autorizado'] and not event['seguimiento_autorizado']
    assert event['respuesta'] == 'Respuesta sintética de asesor.'
    assert 'x-make-apikey' not in headers
    with session.begin() as db:
        delivery = db.get(Delivery, event['event_id'])
        assert delivery.status == 'reintento'
        delivery.updated_at = now() - timedelta(seconds=31)
    assert 'http=429' in caplog.text
    for secret in ('private-hook-token', 'body-containing-private-data', 'fixture-only', event['email']):
        assert secret not in caplog.text
    automation.work_once()
    assert sent[0] == sent[1]
    payload = {'event_id': event['event_id'], 'status': 'enviado'}
    headers = {'X-Webhook-Secret': 'fixture-only'}
    assert api.post('/api/webhooks/make', json=payload, headers=headers).json()['status'] == 'enviado'
    assert api.post('/api/webhooks/make', json={**payload, 'status': 'fallido'}, headers=headers).json()['status'] == 'enviado'


@pytest.mark.parametrize('outcome', ['timeout', 'restart', 'callback', 'validation'])
def test_make_resolves_ambiguous_dispatch_without_resending(client, database, monkeypatch, outcome):
    api, _ = client
    _, session = database
    quote_id = request_quote(api, follow_up=False).json()['id']
    monkeypatch.setenv('DEMO_MODE', 'false')
    monkeypatch.setenv('MAKE_WEBHOOK_SECRET', 'fixture-only')
    monkeypatch.setenv('MAKE_QUOTATION_WEBHOOK_URL', 'https://example.com/test')
    headers = {'X-Webhook-Secret': 'fixture-only'}
    with session.begin() as db:
        delivery = db.scalar(select(Delivery).where(Delivery.quotation_id == quote_id))
        event_id = delivery.id
        if outcome == 'restart':
            delivery.status = 'procesando'
            delivery.attempts = 1
            delivery.updated_at = now() - timedelta(minutes=3)
    payload = {'event_id': event_id, 'status': 'enviado'}
    sent = []

    def fake_post(url, *, json, headers, timeout):
        sent.append(json)
        request = httpx.Request('POST', url)
        if outcome == 'callback':
            assert api.post('/api/webhooks/make', json=payload, headers=headers).status_code == 200
        if outcome == 'validation':
            return httpx.Response(400, request=request)
        raise httpx.ReadTimeout('fixture timeout', request=request)

    monkeypatch.setattr(automation.httpx, 'post', fake_post)
    automation.work_once()
    with session() as db:
        expected = {'callback': 'enviado', 'validation': 'fallido'}.get(outcome, 'sin_confirmar')
        assert db.get(Delivery, event_id).status == expected
    automation.work_once()
    assert len(sent) == (0 if outcome == 'restart' else 1)
    assert api.post('/api/webhooks/make', json={**payload, 'event_id': uuid4().hex},
                    headers=headers).status_code == 404
    if outcome != 'validation':
        for _ in range(2):
            assert api.post('/api/webhooks/make', json=payload, headers=headers).json()['status'] == 'enviado'
        with session() as db:
            assert db.get(Delivery, event_id).sent_at is not None


def test_make_cancels_a_queued_reminder_after_consent_revocation(client, database, monkeypatch):
    api, _ = client
    _, session = database
    quote = request_quote(api).json()
    with session.begin() as db:
        initial = db.scalar(select(Delivery).where(Delivery.quotation_id == quote['id']))
        initial.status, initial.sent_at = 'enviado', now() - timedelta(minutes=3)
        reminder = automation.enqueue(db, db.get(Quotation, quote['id']), 'recordatorio', variant='A')
        identifier = reminder.id
    api.delete(f'/api/customer/quotations/{quote["id"]}/consent', headers={'X-Quote-Token': quote['access_token']})
    monkeypatch.setenv('DEMO_MODE', 'false')
    monkeypatch.setenv('MAKE_WEBHOOK_SECRET', 'fixture-only')
    monkeypatch.setenv('MAKE_REMINDER_WEBHOOK_URL', 'https://example.com/test')
    monkeypatch.setattr(automation.httpx, 'post', lambda *args, **kwargs: pytest.fail('Consenso revocado'))
    automation.work_once()
    with session() as db:
        assert db.get(Delivery, identifier).status == 'cancelado'


def test_make_demo_records_simulation_without_http_or_confirmation(client, database, monkeypatch):
    api, _ = client
    _, session = database
    quote = request_quote(api).json()
    monkeypatch.setenv('MAKE_WEBHOOK_SECRET', 'fixture-only')
    monkeypatch.setenv('MAKE_API_KEY', 'fixture-make-api-key')
    monkeypatch.setenv('MAKE_QUOTATION_WEBHOOK_URL', 'https://example.com/test')
    monkeypatch.setattr(automation.httpx, 'post', lambda *args, **kwargs: pytest.fail('Solicitud en DEMO_MODE'))
    automation.work_once()
    with session() as db:
        delivery = db.scalar(select(Delivery).where(Delivery.quotation_id == quote['id']))
        assert delivery.status == 'simulado' and delivery.sent_at is None
    assert api.post('/api/webhooks/make', headers={'X-Webhook-Secret': 'fixture-only'},
                    json={'event_id': delivery.id, 'status': 'enviado'}).status_code == 409


def test_roas_alert_once(client, database, monkeypatch):
    _, session = database
    with session.begin() as db:
        db.execute(insert(TABLES['campanas']), [
            {'campana_id': 'TEST-1', 'inversion_cop': 1000, 'valor_ventas_con_origen_cop': 700},
            {'campana_id': 'TEST-2', 'inversion_cop': 0, 'valor_ventas_con_origen_cop': 700},
        ])
    monkeypatch.setenv('DEMO_MODE', 'false')
    monkeypatch.setenv('ROAS_MINIMO', '1')
    monkeypatch.setenv('MAKE_WEBHOOK_SECRET', 'fixture-only')
    monkeypatch.setenv('MAKE_API_KEY', 'fixture-make-api-key')
    monkeypatch.setenv('MAKE_ROAS_WEBHOOK_URL', 'https://example.com/test')
    sent = []
    def fake_post(url, *, json, headers, timeout):
        sent.append((json, headers))
        return httpx.Response(202, request=httpx.Request('POST', url))
    monkeypatch.setattr(marketing.httpx, 'post', fake_post)
    marketing.send_roas_alerts()
    marketing.send_roas_alerts()
    assert len(sent) == 1 and sent[0][0]['campana_id'] == 'TEST-1'
    assert sent[0][0]['event_id'] == sent[0][1]['Idempotency-Key']
    assert sent[0][1]['x-make-apikey'] == 'fixture-make-api-key'
    assert sent[0][1]['X-Webhook-Secret'] == 'fixture-only'
    with session() as db:
        assert db.get(MarketingAlert, sent[0][0]['event_id']).status == 'aceptado'


def test_rejects_invalid_values_and_limits_logins(client):
    api, _ = client
    assert request_quote(api, 0).status_code == 422
    assert request_quote(api, data_consent=False).status_code == 422
    assert len(api.get('/api/products?q=%25').json()) == 0
    invalid = {'username': 'asesor', 'password': 'intento de prueba'}
    assert all(api.post('/api/auth/login', json=invalid).status_code == 401 for _ in range(5))
    assert api.post('/api/auth/login', json=invalid).status_code == 429


@pytest.mark.parametrize('result', [
    '{"urgency":"inmediata","draft":"Revise el expediente."}',
    '{"urgency":"alta","draft":"Revise el expediente.","accion":"actualizar"}',
    '{"urgency":"alta","draft":""}',
])
def test_ai_rejects_responses_outside_contract(client, monkeypatch, result):
    api, login = client
    monkeypatch.setenv('GEMINI_API_KEY', 'fixture')
    monkeypatch.setenv('GEMINI_MODEL', 'test-model')
    seen = []
    def fake_post(url, *, json, headers, timeout):
        seen.append(str(json))
        return httpx.Response(200, request=httpx.Request('POST', url), json={
            'candidates': [{'content': {'parts': [{'text': result}]}}]})
    monkeypatch.setattr(ai.httpx, 'post', fake_post)
    quote = request_quote(api, 4, observation='OBSERVACION_EXCLUIDA').json()
    assert 'OBSERVACION_EXCLUIDA' not in seen[0] and 'cliente@example.com' not in seen[0]
    detail = api.get(f'/api/quotations/{quote["id"]}', headers=login('asesor')).json()
    assert detail['ai_status'] == 'manual' and detail['draft'] is None and not detail['deliveries']


def test_workbook_and_backup(database, tmp_path):
    file = os.getenv('CARSYSTEM_TEST_XLSX')
    if not file:
        pytest.skip('Configure CARSYSTEM_TEST_XLSX para probar el expediente real')
    engine, _ = database
    report = import_data.initialize(file)
    assert {key: value['filas'] for key, value in report.items()} == {
        'clientes': 12, 'productos': 12, 'campanas': 5, 'inventario': 12, 'cotizaciones': 96, 'ventas': 44,
        'interacciones': 204, 'publicaciones': 22, 'pqr': 10,
    }
    assert import_data.initialize(file) == report
    with engine.connect() as db:
        assert db.execute(text('PRAGMA foreign_key_check')).all() == []
        assert db.execute(text('SELECT SUM(stock_registrado), SUM(stock_fisico), SUM(diferencia) FROM hist_inventario')).one() == (284, 127, -157)
        assert db.execute(text('SELECT SUM(stock) FROM inventory')).scalar_one() == 127
    backup, destination = tmp_path / 'backup.db', tmp_path / 'restored.db'
    cli.copy_db(Path(engine.url.database), backup)
    cli.copy_db(backup, destination)
    assert destination.is_file()
    with pytest.raises(ValueError):
        cli.copy_db(backup, destination)
