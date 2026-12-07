from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = 'users'
    __table_args__ = (CheckConstraint("role IN ('asesor', 'gerencia')"),)
    username: Mapped[str] = mapped_column(String(80), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(12))


class Inventory(Base):
    __tablename__ = 'inventory'
    __table_args__ = (CheckConstraint('stock >= 0 AND price_cop >= 0 AND cost_cop >= 0'),)
    sku: Mapped[str] = mapped_column(ForeignKey('hist_productos.sku'), primary_key=True)
    stock: Mapped[int]
    price_cop: Mapped[int]
    cost_cop: Mapped[int]


class CommercialRule(Base):
    __tablename__ = 'commercial_rules'
    __table_args__ = (
        CheckConstraint('discount_bps BETWEEN 0 AND 9999 AND margin_bps BETWEEN 0 AND 9999'),
    )
    segment: Mapped[str] = mapped_column(String(15), primary_key=True)
    discount_bps: Mapped[int] = mapped_column(default=0)
    margin_bps: Mapped[int] = mapped_column(default=0)


class Offer(Base):
    __tablename__ = 'offers'
    __table_args__ = (CheckConstraint('discount_bps BETWEEN 0 AND 9999 AND ends_at > starts_at'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    sku: Mapped[str | None] = mapped_column(ForeignKey('inventory.sku'))
    discount_bps: Mapped[int]
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]


class Quotation(Base):
    __tablename__ = 'quotations'
    __table_args__ = (
        CheckConstraint('quantity > 0 AND unit_price_cop >= 0'),
        CheckConstraint("status IN ('pendiente', 'enviada', 'ganada', 'perdida')"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    access_hash: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    phone: Mapped[str] = mapped_column(String(25))
    segment: Mapped[str] = mapped_column(String(15))
    sku: Mapped[str] = mapped_column(ForeignKey('inventory.sku'))
    quantity: Mapped[int]
    unit_price_cop: Mapped[int]
    channel: Mapped[str] = mapped_column(String(25))
    campaign_id: Mapped[str | None] = mapped_column(ForeignKey('hist_campanas.campana_id'))
    observation: Mapped[str] = mapped_column(Text, default='')
    data_consent: Mapped[bool]
    follow_up: Mapped[bool]
    status: Mapped[str] = mapped_column(String(12), index=True)
    automatic: Mapped[bool]
    cross_sell_sku: Mapped[str | None] = mapped_column(ForeignKey('inventory.sku'))
    created_at: Mapped[datetime] = mapped_column(default=now, index=True)
    answered_at: Mapped[datetime | None]
    expires_at: Mapped[datetime | None]
    closed_at: Mapped[datetime | None]
    close_reason: Mapped[str | None] = mapped_column(String(500))
    response: Mapped[str | None] = mapped_column(Text)
    ai_status: Mapped[str] = mapped_column(String(25), default='no_aplica')
    urgency: Mapped[str | None] = mapped_column(String(12))
    draft: Mapped[str | None] = mapped_column(Text)
    items: Mapped[list['QuotationItem']] = relationship(
        lazy='selectin', order_by='QuotationItem.position', cascade='all, delete-orphan',
    )

    @property
    def lines(self):
        # Older quotations store their only line in the existing header.
        return self.items or [QuotationItem(sku=self.sku, quantity=self.quantity, unit_price_cop=self.unit_price_cop)]

    @property
    def total_cop(self):
        return sum(line.subtotal_cop for line in self.lines)


class QuotationItem(Base):
    __tablename__ = 'quotation_items'
    __table_args__ = (
        UniqueConstraint('quotation_id', 'position'),
        CheckConstraint('quantity BETWEEN 1 AND 1000 AND unit_price_cop >= 0 AND position >= 0'),
    )
    quotation_id: Mapped[str] = mapped_column(ForeignKey('quotations.id', ondelete='CASCADE'), primary_key=True)
    sku: Mapped[str] = mapped_column(ForeignKey('inventory.sku'), primary_key=True)
    position: Mapped[int]
    quantity: Mapped[int]
    unit_price_cop: Mapped[int]

    @property
    def subtotal_cop(self):
        return self.quantity * self.unit_price_cop


class Sale(Base):
    __tablename__ = 'sales'
    quotation_id: Mapped[str] = mapped_column(ForeignKey('quotations.id'), primary_key=True)
    value_cop: Mapped[int]
    at: Mapped[datetime] = mapped_column(default=now)


class CrossSellLink(Base):
    __tablename__ = 'cross_sell_links'
    primary_id: Mapped[str] = mapped_column(ForeignKey('quotations.id'), primary_key=True)
    related_id: Mapped[str] = mapped_column(ForeignKey('quotations.id'), unique=True)


class Movement(Base):
    __tablename__ = 'inventory_movements'
    __table_args__ = (UniqueConstraint('quotation_id', 'sku'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    quotation_id: Mapped[str] = mapped_column(ForeignKey('quotations.id'))
    sku: Mapped[str] = mapped_column(ForeignKey('inventory.sku'), index=True)
    quantity: Mapped[int]
    actor: Mapped[str] = mapped_column(ForeignKey('users.username'))
    at: Mapped[datetime] = mapped_column(default=now)


class Audit(Base):
    __tablename__ = 'audit_logs'
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(100), index=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[datetime] = mapped_column(default=now)


class Delivery(Base):
    __tablename__ = 'deliveries'
    __table_args__ = (UniqueConstraint('quotation_id', 'kind', 'sequence'),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    quotation_id: Mapped[str] = mapped_column(ForeignKey('quotations.id'), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    sequence: Mapped[int] = mapped_column(default=1)
    variant: Mapped[str | None] = mapped_column(String(1))
    status: Mapped[str] = mapped_column(String(20), default='pendiente')
    attempts: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=now)
    updated_at: Mapped[datetime] = mapped_column(default=now)
    sent_at: Mapped[datetime | None]


class Knowledge(Base):
    __tablename__ = 'knowledge_base'
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    answer: Mapped[str] = mapped_column(Text)


class MarketingAlert(Base):
    __tablename__ = 'marketing_alerts'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(20))
    attempts: Mapped[int]
    updated_at: Mapped[datetime]


class ImportRun(Base):
    __tablename__ = 'import_runs'
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    counts: Mapped[dict] = mapped_column(JSON)
    filename: Mapped[str] = mapped_column(String(255))
    at: Mapped[datetime] = mapped_column(default=now)
