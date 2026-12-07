import os
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import Field
from sqlalchemy import select

from .automation import enqueue
from .commercial import calculate_price, reorder_point, response_expiration
from .database import Session, write_lock
from .import_data import TABLES
from .models import Audit, CommercialRule, Delivery, Inventory, Movement, Offer, Quotation, Sale, User, now
from .public import Input, quote_view
from .security import actor, dummy_hash, limit, manager, matches, passwords, token

router = APIRouter(prefix='/api')


class Login(Input):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=160)


class ResponseInput(Input):
    response: str = Field(min_length=3, max_length=1200)


class CloseInput(Input):
    status: Literal['ganada', 'perdida']
    reason: str = Field(min_length=3, max_length=500)


class PriceInput(Input):
    price_cop: int = Field(gt=0, le=1000000000)


class RuleInput(Input):
    discount_bps: int = Field(ge=0, lt=10000)
    margin_bps: int = Field(ge=0, lt=10000)


class OfferInput(Input):
    name: str = Field(min_length=2, max_length=100)
    sku: str | None = Field(default=None, max_length=40)
    discount_bps: int = Field(gt=0, lt=10000)
    starts_at: datetime
    ends_at: datetime


class Callback(Input):
    event_id: str = Field(pattern=r'^[0-9a-f]{32}$')
    status: Literal['enviado', 'fallido']


@router.post('/auth/login')
def login(body: Login, request: Request):
    name = body.username.casefold()
    host = request.client.host if request.client else 'unknown'
    limit(('login-ip', host), 25, 300)
    limit(('login-user', host, name), 5, 300)
    with Session() as session:
        user = session.get(User, name)
        correct = passwords.verify(body.password, user.password_hash if user else dummy_hash)
        if not user or not correct:
            raise HTTPException(401, 'Credenciales inválidas')
        return {'access_token': token(user), 'token_type': 'bearer', 'role': user.role}


@router.get('/auth/me')
def me(user: User = Depends(actor)):
    return {'username': user.username, 'role': user.role}


def find_quote(session, identifier):
    item = session.get(Quotation, identifier)
    if item is None:
        raise HTTPException(404, 'Cotización no encontrada')
    return item


@router.get('/quotations')
def quotations(status: Literal['pendiente', 'enviada', 'ganada', 'perdida'] | None = None,
               urgency: Literal['baja', 'media', 'alta'] | None = None,
               customer: Annotated[str, Query(max_length=120)] = '',
               channel: Annotated[str, Query(max_length=25)] = '',
               offset: Annotated[int, Query(ge=0)] = 0, _: User = Depends(actor)):
    query = select(Quotation).order_by(Quotation.created_at.desc()).limit(100).offset(offset)
    if status:
        query = query.where(Quotation.status == status)
    if urgency:
        query = query.where(Quotation.urgency == urgency)
    if customer:
        query = query.where(Quotation.name.icontains(customer, autoescape=True))
    if channel:
        query = query.where(Quotation.channel == channel)
    with Session() as session:
        return [quote_view(item, True) for item in session.scalars(query)]


@router.get('/quotations/{identifier}')
def quotation(identifier: str, _: User = Depends(actor)):
    with Session() as session:
        item = find_quote(session, identifier)
        deliveries = session.scalars(select(Delivery).where(Delivery.quotation_id == identifier)
                                     .order_by(Delivery.created_at))
        history = session.scalars(select(Audit).where(Audit.entity == identifier).order_by(Audit.id))
        return {**quote_view(item, True),
                'deliveries': [{'event_id': event.id, 'kind': event.kind, 'status': event.status, 'variant': event.variant,
                                'at': event.updated_at.isoformat() + 'Z'} for event in deliveries],
                'history': [{'action': log.action, 'actor': log.actor, 'at': log.at.isoformat() + 'Z'}
                            for log in history]}


@router.patch('/quotations/{identifier}/respond')
def respond(identifier: str, body: ResponseInput, user: User = Depends(actor)):
    with Session.begin() as session:
        write_lock(session)
        item = find_quote(session, identifier)
        if item.status != 'pendiente':
            raise HTTPException(409, 'La solicitud ya fue respondida o cerrada')
        item.answered_at = now()
        item.expires_at = response_expiration(item.answered_at)
        item.response = body.response
        item.status = 'enviada'
        enqueue(session, item, 'cotizacion')
        session.add(Audit(actor=user.username, action='respuesta_confirmada', entity=item.id))
    return quote_view(item, True)


@router.patch('/quotations/{identifier}/close')
def close(identifier: str, body: CloseInput, user: User = Depends(actor)):
    with Session.begin() as session:
        write_lock(session)
        item = find_quote(session, identifier)
        if item.status in ('ganada', 'perdida'):
            raise HTTPException(409, 'La cotización ya está cerrada')
        if body.status == 'ganada':
            if item.status != 'enviada' or not item.expires_at or item.expires_at <= now():
                raise HTTPException(409, 'Se requiere una cotización enviada y vigente')
            lines = item.lines
            inventory = {row.sku: row for row in session.scalars(
                select(Inventory).where(Inventory.sku.in_([line.sku for line in lines]))
            )}
            shortages = [line.sku for line in lines if inventory[line.sku].stock < line.quantity]
            if shortages:
                raise HTTPException(409, f'Existencias insuficientes para registrar la venta: {", ".join(shortages)}')
            for line in lines:
                inventory[line.sku].stock -= line.quantity
                session.add(Movement(quotation_id=item.id, sku=line.sku, quantity=-line.quantity, actor=user.username))
            session.add(Sale(quotation_id=item.id, value_cop=item.total_cop))
        item.status = body.status
        item.closed_at = now()
        item.close_reason = body.reason
        session.add(Audit(actor=user.username, action='cierre', entity=item.id, details={'estado': item.status}))
    return quote_view(item, True)


@router.get('/inventory')
def inventory(user: User = Depends(actor)):
    history = TABLES['inventario']
    fields = [history.c.sku, history.c.producto, history.c.stock_registrado, history.c.stock_fisico,
              history.c.diferencia, history.c.stock_minimo, history.c.unidades_vendidas_jul_sep,
              history.c.tiempo_reposicion_dias, Inventory.stock, Inventory.price_cop]
    if user.role == 'gerencia':
        fields.append(Inventory.cost_cop)
    with Session() as session:
        rows = session.execute(select(*fields).join(Inventory, Inventory.sku == history.c.sku)
                               .order_by(history.c.sku)).mappings()
        output = []
        for row in rows:
            point = reorder_point(row['unidades_vendidas_jul_sep'], row['tiempo_reposicion_dias'])
            alert = row['stock'] <= max(row['stock_minimo'] or 0, point or 0)
            output.append({**row, 'punto_reorden': point, 'alerta': alert})
        return output


@router.get('/inventory/movements')
def movements(_: User = Depends(actor)):
    with Session() as session:
        return list(session.scalars(select(Movement).order_by(Movement.id.desc()).limit(100)))


@router.patch('/products/{sku}/price')
def update_price(sku: str, body: PriceInput, user: User = Depends(manager)):
    with Session.begin() as session:
        write_lock(session)
        row = session.get(Inventory, sku)
        if not row:
            raise HTTPException(404, 'Referencia no encontrada')
        margin = max(session.scalars(select(CommercialRule.margin_bps)), default=0)
        if body.price_cop < calculate_price(0, row.cost_cop, 0, margin):
            raise HTTPException(422, 'El precio queda por debajo del margen mínimo')
        session.add(Audit(actor=user.username, action='precio', entity=sku,
                          details={'anterior': row.price_cop, 'actual': body.price_cop}))
        row.price_cop = body.price_cop
    return {'sku': sku, 'price_cop': body.price_cop}


@router.get('/commercial')
def commercial(_: User = Depends(manager)):
    with Session() as session:
        return {'rules': list(session.scalars(select(CommercialRule).order_by(CommercialRule.segment))),
                'offers': list(session.scalars(select(Offer).order_by(Offer.id.desc())))}


@router.put('/commercial/rules/{segment}')
def rule(segment: Literal['taller', 'particular', 'sin_segmento'], body: RuleInput,
         user: User = Depends(manager)):
    with Session.begin() as session:
        write_lock(session)
        item = session.get(CommercialRule, segment)
        item.discount_bps = body.discount_bps
        item.margin_bps = body.margin_bps
        session.add(Audit(actor=user.username, action='regla_comercial', entity=segment, details=body.model_dump()))
    return item


@router.post('/commercial/offers', status_code=201)
def offer(body: OfferInput, user: User = Depends(manager)):
    if body.starts_at.tzinfo is None or body.ends_at.tzinfo is None or body.starts_at >= body.ends_at:
        raise HTTPException(422, 'Ingrese fechas con zona horaria y un final posterior al inicio')
    with Session.begin() as session:
        write_lock(session)
        if body.sku and not session.get(Inventory, body.sku):
            raise HTTPException(404, 'Referencia no encontrada')
        item = Offer(name=body.name, sku=body.sku, discount_bps=body.discount_bps,
                     starts_at=body.starts_at.astimezone(UTC).replace(tzinfo=None),
                     ends_at=body.ends_at.astimezone(UTC).replace(tzinfo=None))
        session.add(item)
        session.flush()
        session.add(Audit(actor=user.username, action='oferta', entity=str(item.id)))
    return item


@router.get('/audit')
def audit(_: User = Depends(manager)):
    with Session() as session:
        return list(session.scalars(select(Audit).order_by(Audit.id.desc()).limit(100)))


@router.post('/webhooks/make')
def callback(body: Callback, authorization: Annotated[str | None, Header(alias='X-Webhook-Secret')] = None):
    if not matches(authorization, os.getenv('MAKE_WEBHOOK_SECRET')):
        raise HTTPException(401, 'Webhook no autorizado')
    with Session.begin() as session:
        write_lock(session)
        event = session.get(Delivery, body.event_id)
        if not event:
            raise HTTPException(404, 'Evento no encontrado')
        if event.status not in ('procesando', 'aceptado', 'sin_confirmar', 'reintento', 'fallido', 'enviado'):
            raise HTTPException(409, 'El evento no está en tránsito')
        if event.status == 'fallido' and event.attempts == 0:
            raise HTTPException(409, 'El evento no fue despachado')
        if event.status != 'enviado' and event.status != body.status:
            event.status = body.status
            event.updated_at = now()
            if body.status == 'enviado':
                event.sent_at = event.updated_at
    return {'status': event.status}
