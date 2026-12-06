import os
from datetime import timedelta
from uuid import uuid4

import httpx
from sqlalchemy import or_, select

from .database import Session, write_lock
from .models import Delivery, Quotation, now

OPEN = ('pendiente', 'enviada')
WEBHOOKS = {'cotizacion': 'MAKE_QUOTATION_WEBHOOK_URL', 'recordatorio': 'MAKE_REMINDER_WEBHOOK_URL'}


def demo_mode():
    return os.getenv('DEMO_MODE', 'true').lower() == 'true'


def enqueue(session, quotation, kind, sequence=1, variant=None):
    delivery = Delivery(id=uuid4().hex, quotation_id=quotation.id, kind=kind,
                        sequence=sequence, variant=variant)
    session.add(delivery)
    return delivery


def schedule_reminders(session, timestamp):
    delay = timedelta(minutes=int(os.getenv('REMINDER_DELAY_MINUTES', '2')))
    quotations = session.scalars(select(Quotation).where(
        Quotation.status == 'enviada', Quotation.follow_up.is_(True),
        Quotation.expires_at > timestamp,
    ))
    for quotation in quotations:
        deliveries = list(session.scalars(select(Delivery).where(Delivery.quotation_id == quotation.id)
                                          .order_by(Delivery.kind, Delivery.sequence)))
        previous = deliveries[-1] if deliveries else None
        count = sum(delivery.kind == 'recordatorio' for delivery in deliveries)
        if count < 2 and previous and previous.sent_at and previous.sent_at <= timestamp - delay:
            variant = 'A' if int(quotation.id[-1], 16) % 2 == 0 else 'B'
            enqueue(session, quotation, 'recordatorio', count + 1, variant)


def work_once():
    timestamp = now()
    with Session.begin() as session:
        write_lock(session)
        schedule_reminders(session, timestamp)
        query = select(Delivery).where(
            or_(Delivery.status == 'pendiente',
                (Delivery.status == 'procesando') & (Delivery.updated_at <= timestamp - timedelta(minutes=2)),
                (Delivery.status == 'reintento') & (Delivery.updated_at <= timestamp - timedelta(seconds=30))),
        ).order_by(Delivery.created_at, Delivery.id).limit(1)
        delivery = session.scalar(query)
        if delivery is None:
            return
        quotation = session.get(Quotation, delivery.quotation_id)
        if quotation.status not in OPEN or (delivery.kind == 'recordatorio' and (
            not quotation.follow_up or not quotation.expires_at or quotation.expires_at <= timestamp
        )):
            delivery.status = 'cancelado'
            return
        url = os.getenv(WEBHOOKS[delivery.kind], '')
        shared_secret = os.getenv('MAKE_WEBHOOK_SECRET', '')
        if demo_mode() or not url or not shared_secret:
            delivery.status = 'simulado' if demo_mode() else 'sin_configurar'
            return
        if not url.startswith('https://') or delivery.attempts >= 3:
            delivery.status = 'fallido'
            return
        delivery.status = 'procesando'
        delivery.attempts += 1
        delivery.updated_at = timestamp
        identifier, attempt = delivery.id, delivery.attempts
        payload = {
            'event_id': identifier, 'tipo': delivery.kind, 'cotizacion_id': quotation.id,
            'secuencia': delivery.sequence, 'variante': delivery.variant, 'email': quotation.email,
            'sku': quotation.sku, 'cantidad': quotation.quantity,
            'total_cop': quotation.unit_price_cop * quotation.quantity,
            'respuesta': quotation.response,
            'vigencia_utc': quotation.expires_at.isoformat() + 'Z' if quotation.expires_at else None,
        }
    try:
        response = httpx.post(url, json=payload, timeout=12,
                              headers={'X-Webhook-Secret': shared_secret, 'Idempotency-Key': identifier})
        response.raise_for_status()
        status = 'aceptado'
    except httpx.HTTPError:
        status = 'reintento' if attempt < 3 else 'fallido'
    with Session.begin() as session:
        write_lock(session)
        delivery = session.get(Delivery, identifier)
        if delivery.status == 'procesando' and delivery.attempts == attempt:
            delivery.status = status
            delivery.updated_at = now()
