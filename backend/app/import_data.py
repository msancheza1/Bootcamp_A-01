from datetime import date, datetime, time
from hashlib import sha256
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import Column, ForeignKey, Integer, Table, Text, insert, select

from .database import Base, Session, engine, write_lock
from .models import CommercialRule, ImportRun, Inventory, Knowledge
from .quote_schema import upgrade_quote_schema


FIELDS = {
    'clientes': 'cliente_id nombre segmento canal_preferido ciudad zona fecha_registro contacto telefono vehiculo_o_especialidad condicion_pago autoriza_tratamiento_datos',
    'productos': 'sku producto categoria precio_cop marca referencia_fabricante compatibilidad especificacion garantia_meses proveedor',
    'campanas': 'campana_id nombre canal tipo fecha_inicio fecha_fin objetivo_declarado inversion_cop publicaciones alcance interacciones clics mensajes_recibidos_plataforma contactos_registrados cotizaciones_con_origen ventas_con_origen valor_ventas_con_origen_cop nota_medicion',
    'inventario': 'sku producto categoria ubicacion stock_registrado stock_fisico diferencia stock_minimo tiempo_reposicion_dias costo_promedio_cop ultima_actualizacion_hoja fecha_conteo_fisico unidades_vendidas_jul_sep',
    'cotizaciones': 'cotizacion_id fecha cliente_id sku cantidad canal horas_respuesta estado motivo_perdida',
    'ventas': 'venta_id cotizacion_id fecha cliente_id sku cantidad valor_cop',
    'interacciones': 'interaccion_id fecha hora_entrada canal cliente_id origen_contacto campana_id asesor_id motivo cotizacion_id sku_consultado minutos_primera_respuesta minutos_envio_precio resultado',
    'publicaciones': 'post_id fecha red formato tema texto campana_id pagada alcance me_gusta comentarios compartidos guardados interacciones clics_enlace mensajes_directos',
    'pqr': 'pqr_id fecha cliente_id venta_id cotizacion_id sku tipo canal descripcion estado dias_resolucion responsable',
}
INTEGERS = set('precio_cop garantia_meses inversion_cop publicaciones alcance interacciones clics mensajes_recibidos_plataforma contactos_registrados cotizaciones_con_origen ventas_con_origen valor_ventas_con_origen_cop stock_registrado stock_fisico diferencia stock_minimo tiempo_reposicion_dias costo_promedio_cop unidades_vendidas_jul_sep cantidad horas_respuesta valor_cop minutos_primera_respuesta minutos_envio_precio me_gusta comentarios compartidos guardados clics_enlace mensajes_directos dias_resolucion'.split())
FOREIGN_KEYS = {
    'sku': 'productos.sku', 'sku_consultado': 'productos.sku',
    'cliente_id': 'clientes.cliente_id', 'campana_id': 'campanas.campana_id',
    'cotizacion_id': 'cotizaciones.cotizacion_id', 'venta_id': 'ventas.venta_id',
}
TABLES = {}
for sheet, fields in FIELDS.items():
    columns = []
    for position, field in enumerate(fields.split()):
        target = FOREIGN_KEYS.get(field)
        reference = [ForeignKey(f'hist_{target}')] if target and not target.startswith(f'{sheet}.') else []
        columns.append(Column(field, Integer if field in INTEGERS else Text, *reference,
                              primary_key=position == 0, index=bool(reference)))
    TABLES[sheet] = Table(f'hist_{sheet}', Base.metadata, *columns)

FAQ = {
    'Disponibilidad': 'El equipo verifica la disponibilidad física antes de confirmar una venta.',
    'Inventario': 'La existencia operativa parte del último conteo físico validado.',
    'Compatibilidad': 'Confirme línea, año y referencia con el asesor si existe alguna duda.',
    'Precio': 'El precio definitivo es el que aparece en la cotización emitida.',
    'Sin stock': 'Un asesor revisa el caso y confirma las alternativas disponibles.',
    'Reposición': 'El asesor confirma el plazo con el proveedor antes de comprometer una fecha.',
    'Vigencia': 'Revise la fecha de vigencia incluida en su cotización.',
    'Cierre': 'La venta se confirma después de verificar existencias.',
    'Pago': 'El asesor confirma las condiciones de pago por el canal comercial.',
    'Garantía': 'La cobertura depende del producto y se verifica con el asesor.',
    'Seguimiento': 'Los recordatorios requieren autorización y pueden cancelarse.',
    'Privacidad': 'Los datos de contacto se usan para atender la solicitud autorizada.',
}


def normalize(value, field):
    if isinstance(value, str):
        value = value.strip()
    if value is None or value == '':
        return None
    if field in INTEGERS:
        number = int(value)
        if isinstance(value, (int, float)) and value != number:
            raise ValueError('se esperaba un entero')
        return number
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, (time, date)):
        return value.isoformat()
    if field.startswith('fecha_') or field.startswith('ultima_actualizacion_'):
        return date.fromisoformat(value).isoformat()
    return str(value)


def extract(path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    data, report = {}, {}
    try:
        for sheet, fields in FIELDS.items():
            rows = workbook[sheet].values
            headers = next(rows)
            fields = fields.split()
            positions = {field: headers.index(field) for field in fields}
            key = fields[0]
            records, keys = [], set()
            stats = {'filas': 0, 'faltantes': {}, 'referencias_sin_vinculo': {}, 'filas_sin_id': 0}
            for number, row in enumerate(rows, 2):
                if not any(value not in (None, '') for value in row):
                    continue
                try:
                    record = {field: normalize(row[position], field) for field, position in positions.items()}
                except (ValueError, TypeError, OverflowError) as error:
                    raise ValueError(f'{sheet}, fila {number}: formato inválido') from error
                if record[key] is None:
                    if any(value is not None for value in record.values()):
                        raise ValueError(f'{sheet}, fila {number}: falta la clave primaria')
                    stats['filas_sin_id'] += 1
                    continue
                if record[key] in keys:
                    raise ValueError(f'{sheet}, fila {number}: clave primaria duplicada')
                keys.add(record[key])
                for field, value in record.items():
                    if value is None:
                        stats['faltantes'][field] = stats['faltantes'].get(field, 0) + 1
                records.append(record)
            stats['filas'] = len(records)
            stats['columnas_excluidas'] = sum(header not in positions for header in headers)
            report[sheet], data[sheet] = stats, records
    finally:
        workbook.close()

    keys = {table: {row[fields.split()[0]] for row in data[table]} for table, fields in FIELDS.items()}
    for sheet, rows in data.items():
        for row in rows:
            for field, value in row.items():
                reference = FOREIGN_KEYS.get(field)
                if value is None or not reference:
                    continue
                parent = reference.split('.')[0]
                if value not in keys[parent]:
                    # Preserve the source ID in the quality report and leave the relationship empty.
                    key = FIELDS[sheet].split()[0]
                    report[sheet]['referencias_sin_vinculo'].setdefault(field, []).append(
                        {'fila_id': row[key], 'valor': value}
                    )
                    row[field] = None
    return data, report


def initialize(source=None):
    Base.metadata.create_all(engine)
    upgrade_quote_schema(engine)
    workbook = Path(source) if source else None
    digest = sha256(workbook.read_bytes()).hexdigest() if workbook else None
    with Session.begin() as session:
        write_lock(session)
        for segment in ('taller', 'particular', 'sin_segmento'):
            if session.get(CommercialRule, segment) is None:
                session.add(CommercialRule(segment=segment))
        for key, answer in FAQ.items():
            if session.get(Knowledge, key) is None:
                session.add(Knowledge(key=key, answer=answer))
        if workbook is None:
            return None
        previous = session.get(ImportRun, digest)
        if previous:
            return previous.counts
        if session.scalar(select(ImportRun.digest).limit(1)):
            raise ValueError('Ya existe una carga histórica. Use otro archivo de base para validar un Excel distinto.')
        data, report = extract(workbook)
        for table, records in data.items():
            if records:
                session.execute(insert(TABLES[table]), records)
        stock = {row['sku']: row for row in data['inventario']}
        for product in data['productos']:
            row = stock.get(product['sku'])
            if row is not None:
                session.add(Inventory(sku=product['sku'], stock=row['stock_fisico'],
                                      price_cop=product['precio_cop'], cost_cop=row['costo_promedio_cop']))
        session.add(ImportRun(digest=digest, filename=workbook.name, counts=report))
        return report
