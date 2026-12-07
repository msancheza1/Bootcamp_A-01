from sqlalchemy import inspect, text
from sqlalchemy.schema import CreateTable

from .models import Movement, QuotationItem


def upgrade_quote_schema(engine):
    """Allow one inventory movement per part and quotation, including on existing databases."""
    movements = Movement.__table__
    with engine.begin() as connection:
        connection.execute(text('BEGIN IMMEDIATE'))
        QuotationItem.__table__.create(connection, checkfirst=True)
        uniques = inspect(connection).get_unique_constraints(movements.name)
        if not any(constraint['column_names'] == ['quotation_id'] for constraint in uniques):
            return
        connection.execute(text('ALTER TABLE inventory_movements RENAME TO inventory_movements_previous'))
        connection.execute(CreateTable(movements))
        connection.execute(text(
            'INSERT INTO inventory_movements (id, quotation_id, sku, quantity, actor, at) '
            'SELECT id, quotation_id, sku, quantity, actor, at FROM inventory_movements_previous'
        ))
        connection.execute(text('DROP TABLE inventory_movements_previous'))
        for index in movements.indexes:
            index.create(connection)
