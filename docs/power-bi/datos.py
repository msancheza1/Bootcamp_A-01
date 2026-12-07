"""Auditoría y extractos analíticos de Carsystem en modo de solo lectura."""
import argparse
import csv
import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
DATABASE = HERE.parents[1] / 'database' / 'carsystem.db'
EXTRACTS = HERE / 'local' / 'datos'

# s = texto; i = entero; n = decimal; d = fecha; m = importe entero en COP.
TABLES = {
    'Productos': 'SKU:s Producto:s Categoria:s Marca:s',
    'Fechas': 'Fecha:d Mes:s Anio:i',
    'Canales': 'Canal:s',
    'Segmentos': 'Segmento:s',
    'Campanas': 'Campana:s Nombre:s CanalDeclarado:s Inicio:d Fin:d',
    'Cotizaciones': 'Fecha:d SKU:s Canal:s Segmento:s Campana:s Estado:s Origen:s Calidad:s Unidades:i Minutos:n Automatica:i Motivo:s Expuesta:i Variante:s Recuperada:i CruzadaElegible:i CruzadaGanada:i CotizacionBI:i',
    'LineasCotizadas': 'CotizacionBI:i SKU:s Unidades:i',
    'Ventas': 'Fecha:d SKU:s Canal:s Segmento:s Campana:s Origen:s Calidad:s Unidades:i Ingresos:m EsVenta:i',
    'Inventario': 'SKU:s Registrado:i Fisico:i Operativo:i Minimo:i DiasReposicion:i Reorden:i Riesgo:s',
    'Movimientos': 'Fecha:d SKU:s Unidades:i Tipo:s Calidad:s',
    'Comunicaciones': 'Fecha:d SKU:s Canal:s Segmento:s Campana:s Calidad:s Tipo:s EstadoCorreo:s Variante:s Confirmado:i',
    'Interacciones': 'Fecha:d SKU:s Campana:s Canal:s PrimeraRespuesta:i EnvioPrecio:i',
    'Marketing': 'Campana:s Inversion:m Ingresos:m Ventas:i Cotizaciones:i Contactos:i Mensajes:i Clics:i Alcance:i',
    'RFM': 'Grupo:s Clientes:i Valor:m',
    'Indicadores': 'Orden:i Indicador:s Unidad:s Meta:s',
    'Embudo': 'Orden:i Etapa:s',
}
STATIC = {
    'Canales': [(name,) for name in ('Web','WhatsApp','Instagram','Mostrador','Teléfono','Correo','Sin identificar')],
    'Segmentos': [('Taller',), ('Particular',), ('Sin identificar',)],
    'Indicadores': [
        (1, 'Mediana de respuesta', 'min', '< 240 min'),
        (2, 'Respuestas automáticas', '%', 'Por acordar'),
        (3, 'Tasa de cierre', '%', '≥ 45,8 %'),
        (4, 'Canal identificado', '%', '100 %'),
        (5, 'Recuperadas tras recordatorio', 'cotizaciones', 'Por acordar'),
        (6, 'Venta cruzada', '%', 'Por acordar'),
        (7, 'Conversión por segmento', '%', 'Por segmento'),
        (8, 'ROAS por campaña', 'x', 'Según umbral de marketing'),
        (9, 'Conversión por versión A/B', '%', 'Mayor conversión'),
    ],
    'Embudo': [(1, 'Solicitudes'), (2, 'Cerradas'), (3, 'Ganadas')],
}


def columns(table):
    return [tuple(field.split(':')) for field in TABLES[table].split()]


def analytical_sql(table):
    if table in STATIC:
        names = [name for name, _ in columns(table)]
        select = []
        for row in STATIC[table]:
            values = [str(x) if isinstance(x, int) else "'" + x.replace("'", "''") + "'" for x in row]
            select.append('SELECT ' + ','.join(f'{v} AS "{key}"' for v, key in zip(values, names)))
        return ' UNION ALL '.join(select)
    base = (HERE / 'sql' / 'base.sql').read_text(encoding='utf-8')
    return base + '\n' + (HERE / 'sql' / f'{table}.sql').read_text(encoding='utf-8')


def connection(database):
    db = sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA query_only=ON')
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('BEGIN')
    return db


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


def audit(db):
    details = {}
    for name, in db.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        name_sql = identifier(name)
        fields = [dict(row) for row in db.execute(f'PRAGMA table_info({name_sql})')]
        pks = [row['name'] for row in sorted(fields, key=lambda col: col['pk']) if row['pk']]
        grouping = ','.join(map(identifier, pks))
        duplicates = (db.execute(f'SELECT COUNT(*) FROM (SELECT 1 FROM {name_sql} GROUP BY {grouping} HAVING count(*)>1)').fetchone()[0]
                      if pks else None)
        profiles = {}
        for col in fields:
            field = identifier(col['name'])
            profile = {storage: count for storage, count in db.execute(
                f'SELECT typeof({field}),count(*) FROM {name_sql} GROUP BY typeof({field})')}
            invalid = 0
            if col['name'].endswith('_cop'):
                invalid = db.execute(f"SELECT count(*) FROM {name_sql} WHERE {field} IS NOT NULL AND (typeof({field})<>'integer' OR {field}<0)").fetchone()[0]
            elif col['name'] == 'fecha' or col['name'].startswith('fecha_') or col['type'] in ('DATE', 'DATETIME'):
                invalid = db.execute(f'SELECT count(*) FROM {name_sql} WHERE {field} IS NOT NULL AND date({field}) IS NULL').fetchone()[0]
            profiles[col['name']] = {'tipo': col['type'], 'almacenamiento': profile, 'nulos': profile.get('null', 0),
                                    'formatos_fecha_o_monto_invalidos': invalid}
        details[name] = {
            'filas': db.execute(f'SELECT count(*) FROM {name_sql}').fetchone()[0],
            'claves_primarias': pks, 'duplicados_por_clave': duplicates, 'columnas': profiles,
            'claves_foraneas': [{'columna': row['from'], 'tabla': row['table'], 'referencia': row['to']}
                               for row in db.execute(f'PRAGMA foreign_key_list({name_sql})')],
        }
    return {'integridad': db.execute('PRAGMA integrity_check').fetchone()[0],
            'errores_referenciales': len(db.execute('PRAGMA foreign_key_check').fetchall()), 'tablas': details}


def metrics(tables):
    quotes = tables['Cotizaciones']
    sales = tables['Ventas']
    history = [q for q in quotes if q['Origen'] == 'Histórico']
    live = [q for q in quotes if q['Calidad'] == 'Sin marca de prueba']

    def summary(rows, source_sales):
        answered = [row['Minutos'] for row in rows if row['Minutos'] is not None]
        won = sum(row['Estado'] == 'Ganada' for row in rows)
        lost = sum(row['Estado'] == 'Perdida' for row in rows)
        return {'cotizaciones': len(rows), 'ganadas': won, 'perdidas': lost,
                'tasa_cierre': won / (won + lost) if won + lost else None,
                'mediana_minutos': median(answered) if answered else None,
                'ventas': sum(row['EsVenta'] for row in source_sales),
                'ingresos_cop': sum(row['Ingresos'] for row in source_sales)}
    return {
        'historico': summary(history, [sale for sale in sales if sale['Origen'] == 'Histórico']),
        'operativo_sin_marcas': summary(live, [sale for sale in sales if sale['Calidad'] == 'Sin marca de prueba']),
        'pruebas_identificadas': sum(q['Calidad'] == 'Prueba identificada' for q in quotes),
        'inventario': {key: sum(row[key] or 0 for row in tables['Inventario']) for key in ('Registrado', 'Fisico', 'Operativo')},
        'correos_confirmados': sum(row['Confirmado'] for row in tables['Comunicaciones']),
        'correos_simulados': sum(row['EstadoCorreo'] == 'simulado' for row in tables['Comunicaciones']),
        'roas_historico': {row['Campana']: row['Ingresos']/row['Inversion'] if row['Inversion'] and row['Ingresos'] is not None else None
                           for row in tables['Marketing']},
    }


def load(db):
    tables = {}
    for table in TABLES:
        cursor = db.execute(analytical_sql(table))
        expected = [name for name, _ in columns(table)]
        if [field[0] for field in cursor.description] != expected:
            raise ValueError(f'Columnas inesperadas en {table}')
        tables[table] = [dict(row) for row in cursor]
        for row in tables[table]:
            for field, kind in columns(table):
                value = row[field]
                if value is None:
                    continue
                if kind == 'd':
                    date.fromisoformat(value)
                elif kind in ('i', 'm') and not isinstance(value, int):
                    raise ValueError(f'Se esperaba entero en {table}.{field}')
                elif kind == 'n' and not isinstance(value, (int, float)):
                    raise ValueError(f'Se esperaba número en {table}.{field}')
    return tables


def export(tables, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for table, rows in tables.items():
        target = folder / f'{table}.csv'
        temporary = target.with_suffix('.tmp')
        with temporary.open('w', encoding='utf-8', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=[name for name, _ in columns(table)])
            writer.writeheader()
            writer.writerows(rows)
        temporary.replace(target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', type=Path, default=DATABASE)
    parser.add_argument('--salida', type=Path, default=EXTRACTS)
    arguments = parser.parse_args()
    with closing(connection(arguments.base)) as db:
        quality = audit(db)
        if quality['integridad'] != 'ok' or quality['errores_referenciales']:
            raise SystemExit('SQLite no pasó la comprobación de integridad')
        tables = load(db)
    export(tables, arguments.salida)
    summary = metrics(tables)
    (arguments.salida.parent / 'auditoria.json').write_text(
        json.dumps({**quality, 'metricas': summary}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
