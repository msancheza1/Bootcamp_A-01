import os
from collections import Counter, defaultdict
from datetime import date
from statistics import median
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from sqlalchemy import select

from .settings import kpi_targets, roas_threshold
from .database import Session
from .import_data import TABLES
from .models import CrossSellLink, Delivery, Quotation, Sale
from .security import actor, bearer, manager, matches

router = APIRouter(prefix='/api/reports')


def read_access(key: Annotated[str | None, Header(alias='X-Analytics-Key')] = None,
                credentials=Depends(bearer)):
    if matches(key, os.getenv('ANALYTICS_API_KEY')):
        return
    manager(actor(credentials))


def ratio(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else None


def historical_won(status):
    return status.casefold().startswith('ganad') if status else False


def campaigns_data(session):
    table = TABLES['campanas']
    rows = session.execute(select(table).order_by(table.c.campana_id)).mappings()
    active = defaultdict(lambda: {'cotizaciones': 0, 'ventas': 0, 'ingresos_cop': 0})
    for campaign, value in session.execute(select(Quotation.campaign_id, Sale.value_cop).outerjoin(
        Sale, Quotation.id == Sale.quotation_id).where(Quotation.campaign_id.is_not(None))):
        current = active[campaign]
        current['cotizaciones'] += 1
        if value is not None:
            current['ventas'] += 1
            current['ingresos_cop'] += value
    output = []
    for row in rows:
        investment, count, revenue = (row[key] for key in (
            'inversion_cop', 'ventas_con_origen', 'valor_ventas_con_origen_cop'))
        roas = ratio(revenue, investment) if revenue is not None else None
        current = active.get(row['campana_id'])
        reduced = investment * 4 // 5 if investment is not None else None
        threshold = roas_threshold()
        output.append({**row, 'roas_historico': roas, 'actual': current, 'meta_roas': threshold,
                       'alerta': roas < threshold if roas is not None and threshold is not None else None,
                       'costo_por_venta_cop': ratio(investment, count) if investment is not None else None,
                       'costo_maximo_por_venta_cop': (round(revenue / count / threshold)
                           if revenue is not None and count and threshold else None),
                       'escenario_inversion_reducida_cop': reduced,
                       'escenario_roas_ingresos_constantes': ratio(revenue, reduced) if revenue is not None else None})
    return output


@router.get('/campaigns', dependencies=[Depends(read_access)])
def campaigns():
    with Session() as session:
        return campaigns_data(session)


@router.get('/segments', dependencies=[Depends(manager)])
def segments():
    sales = TABLES['ventas']
    customers = TABLES['clientes']
    with Session() as session:
        records = list(session.execute(select(sales.c.cliente_id, sales.c.fecha, sales.c.valor_cop)))
        ids = session.scalars(select(customers.c.cliente_id).order_by(customers.c.cliente_id)).all()
    per_customer = defaultdict(list)
    for client, day, amount in records:
        if client and day and amount is not None:
            per_customer[client].append((date.fromisoformat(day), amount))
    reference = max((max(day for day, _ in entries) for entries in per_customer.values()), default=None)
    value_cutoff = median([sum(value for _, value in items) for items in per_customer.values()]) if per_customer else None
    result = []
    for client in ids:
        items = per_customer[client]
        recency = (reference - max(day for day, _ in items)).days if items and reference else None
        value = sum(amount for _, amount in items)
        segment = 'sin compras' if recency is None else 'en riesgo'
        if recency is not None and recency <= 30:
            segment = 'preferente' if len(items) >= 2 and value >= value_cutoff else 'activo'
        result.append({'cliente_id': client, 'recencia_dias': recency, 'frecuencia': len(items),
                       'valor_cop': value, 'segmento': segment})
    return result


@router.get('/kpis', dependencies=[Depends(read_access)])
def kpis():
    historical = TABLES['cotizaciones']
    customer = TABLES['clientes']
    with Session() as session:
        history = list(session.execute(select(historical.c.estado, historical.c.canal, customer.c.segmento)
                                       .outerjoin(customer, historical.c.cliente_id == customer.c.cliente_id)))
        quotes = list(session.scalars(select(Quotation)))
        deliveries = list(session.scalars(select(Delivery).where(
            Delivery.kind == 'recordatorio', Delivery.sent_at.is_not(None))))
        links = list(session.scalars(select(CrossSellLink)))
        marketing = campaigns_data(session)

    def conversion(group):
        counts = Counter(segment for segment, _ in group if segment)
        wins = Counter(segment for segment, won in group if segment and won)
        return {segment: ratio(wins[segment], count) for segment, count in sorted(counts.items())} or None

    by_id = {quote.id: quote for quote in quotes}
    answered = [(quote.answered_at - quote.created_at).total_seconds() / 60
                for quote in quotes if quote.answered_at]
    exposed = {}
    for event in deliveries:
        quote = by_id[event.quotation_id]
        if not quote.closed_at or quote.closed_at >= event.sent_at:
            exposed[quote.id] = (event.variant, quote.status == 'ganada')
    closed = [quote for quote in quotes if quote.status in ('ganada', 'perdida')]
    cross_eligible = {quote.id for quote in closed if quote.status == 'ganada' and quote.cross_sell_sku}
    cross_won = sum(link.primary_id in cross_eligible and by_id[link.related_id].status == 'ganada'
                    for link in links)
    rows = [
        ('tiempo_respuesta_mediana_min', 240, round(median(answered), 2) if answered else None, '< 240'),
        ('respuestas_automaticas', 0, ratio(sum(quote.automatic for quote in quotes), len(answered)), None),
        ('tasa_cierre', ratio(sum(historical_won(status) for status, _, _ in history), len(history)),
         ratio(sum(quote.status == 'ganada' for quote in closed), len(closed)), '>= 45,8 %'),
        ('canal_identificado', ratio(sum(bool(channel) for _, channel, _ in history), len(history)),
         ratio(sum(quote.channel != 'otro' for quote in quotes), len(quotes)), '100 %'),
        ('recuperadas_tras_recordatorio', None, sum(won for _, won in exposed.values()) if exposed else None, None),
        ('venta_cruzada', None, ratio(cross_won, len(cross_eligible)), None),
        ('conversion_por_segmento', conversion([(segment, historical_won(status)) for status, _, segment in history]),
         conversion([(quote.segment, quote.status == 'ganada') for quote in closed]), None),
        ('roas_por_campana', {row['campana_id']: row['roas_historico'] for row in marketing} or None,
         None, roas_threshold()),
        ('conversion_recordatorio_ab', None, conversion(list(exposed.values())), 'Mayor conversión'),
    ]
    overrides = kpi_targets()
    return [{'indicador': name, 'linea_base': baseline, 'actual': current, 'meta': overrides.get(name, target)}
            for name, baseline, current, target in rows]
