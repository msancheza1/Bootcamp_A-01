import os

import httpx


def webhook_headers(event_id, secret):
    headers = {'Idempotency-Key': event_id}
    if secret:
        headers['X-Webhook-Secret'] = secret
    if api_key := os.getenv('MAKE_API_KEY', '').strip():
        headers['x-make-apikey'] = api_key
    return headers


def quote_payload(delivery, quotation):
    return {
        'event_id': delivery.id, 'tipo': delivery.kind, 'cotizacion_id': quotation.id,
        'secuencia': delivery.sequence, 'variante': delivery.variant, 'email': quotation.email,
        'sku': quotation.sku, 'cantidad': quotation.quantity, 'total_cop': quotation.total_cop,
        'items': [{
            'sku': line.sku, 'cantidad': line.quantity, 'precio_unitario_cop': line.unit_price_cop,
            'subtotal_cop': line.subtotal_cop,
        } for line in quotation.lines],
        'respuesta': quotation.response,
        'vigencia_utc': quotation.expires_at.isoformat() + 'Z' if quotation.expires_at else None,
        'automatica': quotation.automatic,
        'tratamiento_autorizado': quotation.data_consent,
        'seguimiento_autorizado': quotation.follow_up,
    }


def roas_message(campaign, threshold):
    return {
        'tipo': 'alerta_roas', 'periodo': 'historico', 'campana_id': campaign['campana_id'],
        'roas': campaign['roas_historico'], 'umbral': threshold,
        'fecha_inicio': campaign['fecha_inicio'], 'fecha_fin': campaign['fecha_fin'],
    }


def failure_details(error):
    return {
        'error': type(error).__name__,
        'http': error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None,
    }


def dispatch_failure_status(error, attempt):
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
        if code >= 500:
            return 'sin_confirmar'
        safe_to_retry = code == 429
    else:
        safe_to_retry = isinstance(error, (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout))
        if not safe_to_retry:
            return 'sin_confirmar'
    return 'reintento' if safe_to_retry and attempt < 3 else 'fallido'
