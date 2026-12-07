"""Diagnostica la configuración y prueba webhooks de Make en escenarios aislados."""
import argparse
import json
import os
import re
import sys
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))

from backend.app.make_contract import quote_payload, roas_message, webhook_headers


SCENARIOS = {
    'cliente': ('MAKE_QUOTATION_WEBHOOK_URL', 'MAKE_CLIENTE_URL'),
    'cliente-manual': ('MAKE_QUOTATION_WEBHOOK_URL', 'MAKE_CLIENTE_URL'),
    'recordatorio': ('MAKE_REMINDER_WEBHOOK_URL',),
    'alertas': ('MAKE_ROAS_WEBHOOK_URL', 'MAKE_ALERTA_URL'),
}


def selected_url(scenario):
    for variable in SCENARIOS[scenario]:
        if value := os.getenv(variable, '').strip():
            return variable, value
    return None, None


def sample(scenario):
    now = datetime.now(UTC).replace(tzinfo=None)
    if scenario == 'alertas':
        campaign = {
            'campana_id': 'CMP-PRUEBA', 'roas_historico': 0.5,
            'fecha_inicio': (now - timedelta(days=7)).date().isoformat(),
            'fecha_fin': now.date().isoformat(),
        }
        return {**roas_message(campaign, 1.0), 'event_id': sha256(uuid4().bytes).hexdigest()}

    reminder = scenario == 'recordatorio'
    manual = scenario == 'cliente-manual'
    lines = [
        SimpleNamespace(sku=sku, quantity=quantity, unit_price_cop=price, subtotal_cop=quantity * price)
        for sku, quantity, price in [('MO-201', 2, 30000), ('FI-601', 1, 25000)]
    ]
    delivery = SimpleNamespace(id=uuid4().hex, kind='recordatorio' if reminder else 'cotizacion',
                               sequence=1, variant='A' if reminder else None)
    quotation = SimpleNamespace(
        id=uuid4().hex, email='carsystem-prueba@example.com', sku=lines[0].sku, quantity=lines[0].quantity,
        lines=lines, total_cop=sum(line.subtotal_cop for line in lines),
        response='Confirmación sintética del asesor.' if manual else None,
        expires_at=now + timedelta(days=7), automatic=not manual, data_consent=True, follow_up=reminder,
    )
    return quote_payload(delivery, quotation)


def check_response(response, event_id):
    result = {'evento': event_id, 'http': response.status_code,
              'resultado': 'aceptado por el webhook' if response.is_success else 'solicitud no confirmada'}
    if response.status_code == 400:
        validation = re.search(r'validation failed for (\d{1,3}) parameter', response.text[:1500], re.IGNORECASE)
        if validation:
            result['parametros_rechazados'] = int(validation.group(1))
    if response.is_success:
        try:
            receipt = response.json()
        except ValueError:
            receipt = None
        result['procesado_en_escenario_de_prueba'] = (isinstance(receipt, dict)
            and receipt.get('event_id') == event_id and receipt.get('procesado') is True
            and receipt.get('modo') == 'prueba')
        result['comprobante_escenario'] = (
            'verificado' if result['procesado_en_escenario_de_prueba'] else 'no verificado; revisa el historial de Make'
        )
    return result


def check(scenario, send):
    variable, url = selected_url(scenario)
    if not url:
        return {'escenario': scenario, 'resultado': 'sin URL configurada'}
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ''
        if (parsed.scheme != 'https' or not host.endswith('.make.com') or not parsed.path.strip('/')
                or parsed.username or parsed.password or parsed.port not in (None, 443) or parsed.fragment):
            return {'escenario': scenario, 'variable': variable, 'resultado': 'URL de Make inválida'}
    except ValueError:
        return {'escenario': scenario, 'variable': variable, 'resultado': 'URL de Make inválida'}
    result = {'escenario': scenario, 'variable': variable, 'host': host,
              'leida_por_carsystem': variable == SCENARIOS[scenario][0]}
    if not send:
        return {**result, 'resultado': 'configurado; sin prueba HTTP'}

    secret = os.getenv('MAKE_WEBHOOK_SECRET', '')
    if not secret:
        return {**result, 'resultado': 'falta MAKE_WEBHOOK_SECRET'}
    payload = sample(scenario)
    event_id = payload['event_id']
    headers = webhook_headers(event_id, secret)
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=12, follow_redirects=False)
    except httpx.RequestError as error:
        return {**result, 'evento': event_id, 'resultado': type(error).__name__}
    return {**result, **check_response(response, event_id)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('escenario', choices=SCENARIOS, nargs='?')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--enviar', action='store_true',
                      help='Envía un evento sintético. Antes, aísla los módulos de salida del escenario.')
    mode.add_argument('--mostrar-payload', action='store_true', help='Muestra una muestra sintética sin enviarla.')
    args = parser.parse_args()
    if (args.enviar or args.mostrar_payload) and not args.escenario:
        parser.error('Indica un escenario para preparar una única prueba.')
    if args.mostrar_payload:
        print(json.dumps(sample(args.escenario), ensure_ascii=False, indent=2))
        return
    load_dotenv(ROOT / '.env')
    output = [check(scenario, args.enviar) for scenario in ([args.escenario] if args.escenario else SCENARIOS)]
    print(json.dumps(output, ensure_ascii=False, indent=2))
    if args.enviar and not 200 <= output[0].get('http', 0) < 300:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
