import json
import os
from datetime import timedelta
from hashlib import sha256

import httpx

from .automation import demo_mode
from .database import Session, write_lock
from .models import Audit, MarketingAlert, now
from .reports import campaigns_data
from .settings import roas_threshold


def send_roas_alerts():
    url = os.getenv('MAKE_ROAS_WEBHOOK_URL', '')
    secret = os.getenv('MAKE_WEBHOOK_SECRET', '')
    threshold = roas_threshold()
    if demo_mode() or not url.startswith('https://') or not secret or threshold is None:
        return
    with Session() as session:
        data = campaigns_data(session)
    for campaign in data:
        if campaign['alerta']:
            publish(url, secret, {
                'tipo': 'alerta_roas', 'periodo': 'historico', 'campana_id': campaign['campana_id'],
                'roas': campaign['roas_historico'], 'umbral': threshold,
                'fecha_inicio': campaign['fecha_inicio'], 'fecha_fin': campaign['fecha_fin'],
            })


def publish(url, secret, message):
    identifier = sha256(json.dumps(message, sort_keys=True).encode()).hexdigest()
    timestamp = now()
    with Session.begin() as session:
        write_lock(session)
        alert = session.get(MarketingAlert, identifier)
        if not alert:
            alert = MarketingAlert(id=identifier, status='procesando', attempts=0, updated_at=timestamp)
            session.add(alert)
        elif (alert.status == 'aceptado' or alert.attempts >= 3
              or timestamp - alert.updated_at < timedelta(minutes=5)):
            return
        alert.attempts += 1
        alert.status, alert.updated_at = 'procesando', timestamp
        attempt = alert.attempts
    try:
        response = httpx.post(url, json={**message, 'event_id': identifier}, timeout=12,
                              headers={'X-Webhook-Secret': secret, 'Idempotency-Key': identifier})
        response.raise_for_status()
        status = 'aceptado'
    except httpx.HTTPError:
        status = 'fallido'
    with Session.begin() as session:
        write_lock(session)
        alert = session.get(MarketingAlert, identifier)
        if alert.attempts == attempt and alert.status == 'procesando':
            alert.status, alert.updated_at = status, now()
            session.add(Audit(actor='sistema', action='alerta_roas', entity=message['campana_id'],
                              details={'resultado': status, 'intento': attempt}))
