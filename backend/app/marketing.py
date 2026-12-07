import json
import logging
import os
from datetime import timedelta
from hashlib import sha256

import httpx

from .automation import demo_mode
from .database import Session, write_lock
from .make_contract import dispatch_failure_status, failure_details, roas_message, webhook_headers
from .models import Audit, MarketingAlert, now
from .reports import campaigns_data
from .settings import roas_threshold

logger = logging.getLogger(__name__)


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
            publish(url, secret, roas_message(campaign, threshold))


def publish(url, secret, message):
    identifier = sha256(json.dumps(message, sort_keys=True).encode()).hexdigest()
    timestamp = now()
    with Session.begin() as session:
        write_lock(session)
        alert = session.get(MarketingAlert, identifier)
        if not alert:
            alert = MarketingAlert(id=identifier, status='procesando', attempts=0, updated_at=timestamp)
            session.add(alert)
        else:
            if timestamp - alert.updated_at < timedelta(minutes=5):
                return
            if alert.status == 'procesando':
                alert.status, alert.updated_at = 'sin_confirmar', timestamp
            if alert.status != 'reintento' or alert.attempts >= 3:
                return
        alert.attempts += 1
        alert.status, alert.updated_at = 'procesando', timestamp
        attempt = alert.attempts
    try:
        response = httpx.post(url, json={**message, 'event_id': identifier}, timeout=12,
                              headers=webhook_headers(identifier, secret))
        response.raise_for_status()
        status = 'aceptado'
    except httpx.HTTPError as error:
        status = dispatch_failure_status(error, attempt)
        failure = failure_details(error)
        logger.warning('Make alerta_roas evento=%s intento=%s http=%s error=%s',
                       identifier, attempt, failure['http'], failure['error'])
    with Session.begin() as session:
        write_lock(session)
        alert = session.get(MarketingAlert, identifier)
        if alert.attempts == attempt and alert.status == 'procesando':
            alert.status, alert.updated_at = status, now()
            session.add(Audit(actor='sistema', action='alerta_roas', entity=message['campana_id'],
                              details={'resultado': status, 'intento': attempt}))
