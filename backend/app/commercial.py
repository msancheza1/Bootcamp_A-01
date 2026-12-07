from datetime import timedelta

from sqlalchemy import or_, select

from .import_data import TABLES
from .models import CommercialRule, Inventory, Offer, now


def calculate_price(price, cost, discount_bps, margin_bps):
    discounted = (price * (10000 - discount_bps) + 5000) // 10000
    denominator = 10000 - margin_bps
    minimum = (cost * 10000 + denominator - 1) // denominator
    return max(discounted, minimum)


def quote_price(session, item, segment, timestamp=None):
    rule = session.get(CommercialRule, segment)
    timestamp = timestamp or now()
    offers = session.scalars(select(Offer).where(
        or_(Offer.sku == item.sku, Offer.sku.is_(None)),
        Offer.starts_at <= timestamp,
        Offer.ends_at > timestamp,
    ))
    discount = max([rule.discount_bps, *(offer.discount_bps for offer in offers)])
    return calculate_price(item.price_cop, item.cost_cop, discount, rule.margin_bps)


def suggest_cross_sell(session, sku, requested=()):
    products = TABLES['productos']
    category = session.scalar(select(products.c.categoria).where(products.c.sku == sku))
    return session.scalar(select(Inventory.sku).join(products, products.c.sku == Inventory.sku)
                          .where(Inventory.sku.not_in({sku, *requested}), Inventory.stock > 0,
                                 products.c.categoria == category)
                          .order_by(Inventory.sku).limit(1))


def response_expiration(timestamp):
    return timestamp + timedelta(days=7)


def reorder_point(units_sold, lead_time):
    # The July–September period has 92 calendar days. Round the expected demand up.
    return (units_sold * lead_time + 91) // 92 if units_sold is not None and lead_time is not None else None
