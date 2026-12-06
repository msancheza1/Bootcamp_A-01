from hashlib import sha256
from secrets import compare_digest, token_urlsafe
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import or_, select

from . import ai
from .automation import enqueue
from .commercial import quote_price, response_expiration, suggest_cross_sell
from .database import Session, write_lock
from .import_data import TABLES
from .models import Audit, CrossSellLink, Delivery, Inventory, Quotation, now
from .security import limit

router = APIRouter(prefix='/api')


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class QuoteInput(Input):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(pattern=r'^\+?[0-9 ()-]{7,25}$')
    segment: Literal['taller', 'particular']
    sku: str = Field(min_length=1, max_length=40)
    quantity: int = Field(gt=0, le=1000)
    channel: Literal['web', 'whatsapp', 'instagram', 'tienda', 'otro'] = 'web'
    campaign: str | None = Field(default=None, max_length=40)
    observation: str = Field(default='', max_length=1000)
    related_to: str | None = Field(default=None, pattern=r'^[0-9a-f]{32}$')
    data_consent: Literal[True]
    follow_up: bool = False


def catalog_query():
    product = TABLES['productos']
    return select(product.c.sku, product.c.producto, product.c.categoria, product.c.marca,
                  product.c.referencia_fabricante, product.c.compatibilidad, product.c.especificacion,
                  product.c.garantia_meses, Inventory.stock, Inventory.price_cop).join(
        Inventory, product.c.sku == Inventory.sku)


@router.get('/products')
def products(q: Annotated[str, Query(max_length=100)] = '', category: Annotated[str, Query(max_length=100)] = '',
             vehicle: Annotated[str, Query(max_length=100)] = '', year: Annotated[str, Query(max_length=4)] = '',
             available: bool = False):
    product = TABLES['productos'].c
    query = catalog_query()
    if q:
        query = query.where(or_(*(column.icontains(q, autoescape=True) for column in (
            product.sku, product.producto, product.marca, product.referencia_fabricante
        ))))
    if category:
        query = query.where(product.categoria.icontains(category, autoescape=True))
    for value in (vehicle, year):
        if value:
            query = query.where(product.compatibilidad.icontains(value, autoescape=True))
    if available:
        query = query.where(Inventory.stock > 0)
    with Session() as session:
        return list(session.execute(query.order_by(product.producto)).mappings())


@router.get('/products/{sku}')
def product(sku: str):
    with Session() as session:
        row = session.execute(catalog_query().where(Inventory.sku == sku)).mappings().one_or_none()
        if row is None:
            raise HTTPException(404, 'Referencia no encontrada')
        return row


def quote_view(quotation, internal=False):
    result = {key: getattr(quotation, key) for key in (
        'id', 'sku', 'quantity', 'status', 'automatic', 'cross_sell_sku', 'follow_up', 'response'
    )}
    for key in ('created_at', 'answered_at', 'expires_at', 'closed_at'):
        value = getattr(quotation, key)
        result[key] = value.isoformat() + 'Z' if value else None
    result['total_cop'] = (quotation.unit_price_cop * quotation.quantity
                           if quotation.answered_at else None)
    if internal:
        result.update({key: getattr(quotation, key) for key in (
            'name', 'email', 'phone', 'segment', 'channel', 'campaign_id', 'observation',
            'close_reason', 'ai_status', 'urgency', 'draft'
        )})
    return result


def prepare_ai(identifier, quantity, stock, segment):
    status, draft = ai.suggest(quantity, stock, segment)
    with Session.begin() as session:
        write_lock(session)
        quotation = session.get(Quotation, identifier)
        if quotation and quotation.status == 'pendiente':
            quotation.ai_status = status
            if draft:
                quotation.urgency = draft.urgency
                quotation.draft = draft.draft
            session.add(Audit(actor='sistema', action='borrador_clasificado', entity=identifier,
                              details={'resultado': status, 'prompt_version': ai.PROMPT_VERSION}))


@router.post('/quotations', status_code=201)
def create_quote(body: QuoteInput, request: Request, background: BackgroundTasks,
                 related_token: Annotated[str | None, Header(alias='X-Quote-Token')] = None):
    limit(('quote-ip', request.client.host if request.client else 'unknown'), 30, 300)
    access = token_urlsafe(32)
    with Session.begin() as session:
        write_lock(session)
        item = session.get(Inventory, body.sku)
        if item is None:
            raise HTTPException(404, 'Referencia no encontrada')
        related = None
        if body.related_to:
            related = customer_quote(session, body.related_to, related_token)
            if (related.cross_sell_sku != body.sku or related.email.casefold() != body.email.casefold()
                    or related.status == 'perdida' or session.get(CrossSellLink, related.id)):
                raise HTTPException(409, 'No se puede asociar esta solicitud al repuesto sugerido')
        campaign = None
        if body.campaign:
            table = TABLES['campanas']
            code = body.campaign.upper().replace('WA-', '', 1) if body.campaign.upper().startswith('WA-') else body.campaign.upper()
            candidates = [code, code.replace('CMP', 'CMP-', 1)] if code.startswith('CMP') and not code.startswith('CMP-') else [code]
            campaign = session.scalar(select(table.c.campana_id).where(table.c.campana_id.in_(candidates)))
        available = item.stock >= body.quantity
        timestamp = now()
        quotation = Quotation(
            id=uuid4().hex, access_hash=sha256(access.encode()).hexdigest(), name=body.name,
            email=body.email, phone=body.phone, segment=body.segment, sku=item.sku,
            quantity=body.quantity, unit_price_cop=quote_price(session, item, body.segment),
            channel=body.channel, campaign_id=campaign, observation=body.observation,
            data_consent=True, follow_up=body.follow_up, status='enviada' if available else 'pendiente',
            automatic=available, created_at=timestamp, answered_at=timestamp if available else None,
            expires_at=response_expiration(timestamp) if available else None,
            cross_sell_sku=suggest_cross_sell(session, item.sku) if available and not related else None,
            ai_status='no_aplica' if available else 'pendiente',
        )
        session.add(quotation)
        session.flush()
        if related:
            session.add(CrossSellLink(primary_id=related.id, related_id=quotation.id))
        if available:
            enqueue(session, quotation, 'cotizacion')
        else:
            background.add_task(prepare_ai, quotation.id, body.quantity, item.stock, body.segment)
        session.add(Audit(actor='cliente', action='solicitud', entity=quotation.id,
                          details={'tratamiento': True, 'seguimiento': body.follow_up}))
    return {**quote_view(quotation), 'access_token': access}


def customer_quote(session, identifier, access):
    quotation = session.get(Quotation, identifier)
    if not quotation or not access or not compare_digest(quotation.access_hash, sha256(access.encode()).hexdigest()):
        raise HTTPException(404, 'Cotización no encontrada')
    return quotation


@router.get('/customer/quotations/{identifier}')
def get_customer_quote(identifier: str, access: Annotated[str | None, Header(alias='X-Quote-Token')] = None):
    with Session() as session:
        quotation = customer_quote(session, identifier, access)
        status = session.scalar(select(Delivery.status).where(
            Delivery.quotation_id == quotation.id, Delivery.kind == 'cotizacion', Delivery.sequence == 1,
        ))
        return {**quote_view(quotation), 'communication_status': status}


@router.delete('/customer/quotations/{identifier}/consent')
def revoke(identifier: str, access: Annotated[str | None, Header(alias='X-Quote-Token')] = None):
    with Session.begin() as session:
        write_lock(session)
        quotation = customer_quote(session, identifier, access)
        if quotation.follow_up:
            quotation.follow_up = False
            session.add(Audit(actor='cliente', action='revocar_seguimiento', entity=identifier))
    return quote_view(quotation)
