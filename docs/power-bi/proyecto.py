"""Genera PBIP/PBIR y el modelo de Power BI a partir de las consultas SQL."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from datos import EXTRACTS, HERE, STATIC, TABLES, analytical_sql, columns
from medidas import MEASURES, MONEY

SCHEMA = 'https://developer.microsoft.com/json-schemas/fabric/item/'
NAVY, ORANGE, WHITE, GRAY, GREEN, RED = '#082F49', '#F97316', '#FFFFFF', '#F1F5F9', '#147D64', '#B12B42'


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def mstr(value):
    return '"' + str(value).replace('#', '#(#)').replace('"', '""').replace('\n', '#(lf)') + '"'


def expressions(table, mode, folder):
    if mode == 'odbc' and table not in STATIC:
        source = f'Odbc.Query("dsn=Carsystem360", {mstr(analytical_sql(table))})'
    elif table in STATIC:
        fields = '{' + ', '.join(mstr(name) for name, _ in columns(table)) + '}'
        records = ', '.join('{' + ', '.join(mstr(value) if isinstance(value, str) else str(value)
                          for value in row) + '}' for row in STATIC[table])
        source = f'#table({fields}, {{{records}}})'
    else:
        source = (f'Table.PromoteHeaders(Csv.Document(File.Contents({mstr(folder / (table + ".csv"))}), '
                  '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]), [PromoteAllScalars=true])')
    types = {'s': 'type text', 'i': 'Int64.Type', 'n': 'type number', 'd': 'type date', 'm': 'Currency.Type'}
    conversions = ', '.join('{' + mstr(name) + ', ' + types[kind] + '}' for name, kind in columns(table))
    return [
        'let', f'    Origen = {source},',
        '    Vacios = Table.ReplaceValue(Origen, "", null, Replacer.ReplaceValue, Table.ColumnNames(Origen)),',
        f'    Tipos = Table.TransformColumnTypes(Vacios, {{{conversions}}}, "en-US")',
        'in', '    Tipos',
    ]


def model(folder, mode, data_folder, threshold):
    tables = []
    formats = {'s': 'string', 'i': 'int64', 'n': 'double', 'd': 'dateTime', 'm': 'decimal'}
    keys = {'Fechas': 'Fecha', 'Productos': 'SKU', 'Segmentos': 'Segmento', 'Canales': 'Canal',
            'Campanas': 'Campana', 'Cotizaciones': 'CotizacionBI'}
    sort_columns = {('Indicadores', 'Indicador'): 'Orden', ('Embudo', 'Etapa'): 'Orden'}
    for table in TABLES:
        cols = []
        for name, kind in columns(table):
            col = {'name': name, 'dataType': formats[kind], 'sourceColumn': name, 'summarizeBy': 'none'}
            if kind == 'd':
                col['formatString'] = 'dd/MM/yyyy'
            if kind == 'm':
                col['formatString'] = MONEY
            if keys.get(table) == name:
                col['isKey'] = True
            if name == 'CotizacionBI' or (table == 'Cotizaciones' and name in ('SKU', 'Unidades')):
                col['isHidden'] = True
            if (table, name) in sort_columns:
                col['sortByColumn'] = sort_columns[table, name]
            cols.append(col)
        item = {'name': table, 'columns': cols, 'partitions': [
            {'name': table, 'mode': 'import', 'source': {'type': 'm', 'expression': expressions(table, mode, data_folder)}}]}
        if table == 'Indicadores':
            item['measures'] = [
                {'name': name, 'expression': dax.splitlines(), **({'formatString': fmt} if fmt else {})}
                for name, (dax, fmt) in MEASURES.items()]
        tables.append(item)
    tables.append({
        'name': 'Ajustes', 'isHidden': True,
        'columns': [{'name': 'UmbralROAS', 'dataType': 'double', 'sourceColumn': 'UmbralROAS'}],
        'partitions': [{'name': 'Ajustes', 'mode': 'import', 'source': {
            'type': 'm', 'expression': f'#table(type table [UmbralROAS=nullable number], {{{{{threshold or "null"}}}}})'}}],
    })
    relations = []
    dimensions = {'SKU': 'Productos', 'Fecha': 'Fechas', 'Segmento': 'Segmentos', 'Canal': 'Canales', 'Campana': 'Campanas'}
    for fact in ('Cotizaciones', 'LineasCotizadas', 'Ventas', 'Inventario', 'Movimientos',
                 'Comunicaciones', 'Interacciones', 'Marketing'):
        for name, _ in columns(fact):
            if name in dimensions and (fact, name) != ('Cotizaciones', 'SKU'):
                dim = dimensions[name]
                relations.append({'name': f'{fact}_{dim}', 'fromTable': fact, 'fromColumn': name,
                                  'toTable': dim, 'toColumn': name, 'fromCardinality': 'many',
                                  'toCardinality': 'one', 'crossFilteringBehavior': 'oneDirection'})
    relations.append({'name': 'LineasCotizadas_Cotizaciones', 'fromTable': 'LineasCotizadas',
                      'fromColumn': 'CotizacionBI', 'toTable': 'Cotizaciones', 'toColumn': 'CotizacionBI',
                      'fromCardinality': 'many', 'toCardinality': 'one', 'crossFilteringBehavior': 'bothDirections'})
    put(folder / 'definition.pbism', {
        '$schema': SCHEMA+'semanticModel/definitionProperties/1.0.0/schema.json', 'version': '1.0', 'settings': {}})
    put(folder / 'model.bim', {'name': 'Carsystem360', 'compatibilityLevel': 1601, 'model': {
        'culture': 'es-CO', 'sourceQueryCulture': 'es-CO', 'defaultPowerBIDataSourceVersion': 'powerBI_V3',
        'tables': tables, 'relationships': relations, 'annotations': [
            {'name': '__PBI_TimeIntelligenceEnabled', 'value': '0'},
            {'name': 'PBI_QueryOrder', 'value': json.dumps(list(TABLES) + ['Ajustes'])},
        ]}})
    return tables, relations


def literal(value):
    if isinstance(value, bool):
        value = str(value).lower()
    elif isinstance(value, int):
        value = str(value) + 'D'
    else:
        value = "'" + value.replace("'", "''") + "'"
    return {'expr': {'Literal': {'Value': value}}}


def fill(color):
    return {'solid': {'color': literal(color)}}


def obj(**properties):
    return [{'properties': properties}]


def column(table, name, display=None):
    return (table, name, 'Column', display)


def measure(name, display=None):
    return ('Indicadores', name, 'Measure', display)


def field(spec):
    table, name, kind, display = spec
    return {'field': {kind: {'Expression': {'SourceRef': {'Entity': table}}, 'Property': name}},
            'queryRef': f'{table}.{name}', 'nativeQueryRef': display or name}


class Page:
    def __init__(self, root, name, title, description):
        self.name = name
        self.folder = root / name
        self.visuals = 0
        put(self.folder / 'page.json', {
            '$schema': SCHEMA+'report/definition/page/2.0.0/schema.json',
            'name': name, 'displayName': title, 'displayOption': 'FitToPage', 'height': 900, 'width': 1440,
            'objects': {'background': obj(color=fill(GRAY), transparency=literal(0))},
        })
        self.text(24, 18, 1392, 94, [(title, 28, WHITE, True), (description, 11, '#DCE9F3', False)], NAVY)

    def save(self, kind, x, y, w, h, spec, title=None, objects=None, background=WHITE, sort=None):
        self.visuals += 1
        name = hashlib.sha1(f'{self.name}/{self.visuals}'.encode()).hexdigest()[:20]
        visual = {'visualType': kind, 'drillFilterOtherVisuals': True}
        if spec:
            visual['query'] = {'queryState': {role: {'projections': [field(value) for value in values]}
                                              for role, values in spec.items()}}
        if sort:
            value, direction = sort
            visual['query']['sortDefinition'] = {'sort': [{'field': field(value)['field'], 'direction': direction}],
                                                 'isDefaultSort': False}
        if objects:
            visual['objects'] = objects
        visual['visualContainerObjects'] = {
            'title': obj(show=literal(bool(title)), **({'text': literal(title), 'fontColor': fill(NAVY),
                    'fontSize': literal(12), 'fontFamily': literal('Segoe UI Semibold')} if title else {})),
            'background': obj(show=literal(True), color=fill(background), transparency=literal(0)),
        }
        put(self.folder / 'visuals' / name / 'visual.json', {
            '$schema': SCHEMA+'report/definition/visualContainer/2.7.0/schema.json',
            'name': name, 'position': {'x': x, 'y': y, 'z': 1000*self.visuals,
                                       'width': w, 'height': h, 'tabOrder': 1000*self.visuals},
            'visual': visual,
        })

    def text(self, x, y, w, h, lines, background=WHITE):
        paragraphs = [{'textRuns': [{'value': value, 'textStyle': {
            'fontFamily': 'Segoe UI Semibold' if bold else 'Segoe UI',
            'fontSize': f'{size}pt', 'color': color, **({'fontWeight': 'bold'} if bold else {})
        }}]} for value, size, color, bold in lines]
        self.save('textbox', x, y, w, h, None, objects={'general': obj(paragraphs=paragraphs)}, background=background)

    def card(self, index, name, title):
        self.save('card', 24 + 279*index, 195, 267, 105, {'Values': [measure(name)]}, title,
                  objects={'labels': obj(color=fill(NAVY), fontSize=literal(27)),
                           'categoryLabels': obj(show=literal(False))})

    def slicers(self, *specs):
        for index, (table, field_name, title) in enumerate(specs):
            self.save('slicer', 24 + 279 * index, 122, 267, 61,
                      {'Values': [column(table, field_name)]}, title,
                      objects={'data': obj(mode=literal('Dropdown')), 'header': obj(show=literal(False))})

    def chart(self, kind, title, bounds, category, *names, sort=None):
        self.save(kind, *bounds, {'Category': [category], 'Y': [measure(name) for name in names]}, title, sort=sort)

    def table(self, title, bounds, *cols):
        self.save('tableEx', *bounds, {'Values': list(cols)}, title)

    def foot(self, text):
        self.text(24, 850, 1392, 32, [(text, 9, '#37536A', False)], GRAY)


def report(root):
    report_folder = root / 'definition'
    pages = report_folder / 'pages'
    put(root / 'definition.pbir', {'$schema': SCHEMA+'report/definitionProperties/2.0.0/schema.json',
        'version': '4.0', 'datasetReference': {'byPath': {'path': '../Carsystem360.SemanticModel'}}})
    put(report_folder / 'version.json', {'$schema': SCHEMA+'report/definition/versionMetadata/1.0.0/schema.json', 'version': '2.0.0'})
    version = {'visual': '1.8.95', 'report': '2.0.95', 'page': '1.3.95'}
    put(report_folder / 'report.json', {'$schema': SCHEMA+'report/definition/report/3.0.0/schema.json',
        'themeCollection': {
            'baseTheme': {'name': 'CY24SU10', 'reportVersionAtImport': version, 'type': 'SharedResources'},
            'customTheme': {'name': 'Carsystem.json', 'reportVersionAtImport': version, 'type': 'RegisteredResources'}},
        'resourcePackages': [
            {'name': 'SharedResources', 'type': 'SharedResources', 'items': [
                {'name': 'CY24SU10', 'path': 'BaseThemes/CY24SU10.json', 'type': 'BaseTheme'}]},
            {'name': 'RegisteredResources', 'type': 'RegisteredResources', 'items': [
                {'name': 'Carsystem.json', 'path': 'Carsystem.json', 'type': 'CustomTheme'}]}],
        'settings': {'defaultDrillFilterOtherVisuals': True, 'useEnhancedTooltips': True, 'exportDataMode': 'AllowSummarized'}})
    put(root / 'StaticResources' / 'RegisteredResources' / 'Carsystem.json', {
        'name': 'Carsystem 360', 'dataColors': [NAVY, ORANGE, GREEN, '#3B82A6', RED, '#94A3B8'],
        'background': WHITE, 'foreground': NAVY, 'tableAccent': ORANGE,
        'good': GREEN, 'neutral': '#B45309', 'bad': RED})
    dates = ('Fechas', 'Mes', 'Mes')
    product = ('Productos', 'Producto', 'Repuesto')
    category = ('Productos', 'Categoria', 'Categoría')
    channel = ('Canales', 'Canal', 'Canal')
    segment = ('Segmentos', 'Segmento', 'Segmento')
    campaign = ('Campanas', 'Nombre', 'Campaña')

    a = Page(pages, 'Resumen', 'Resumen ejecutivo', 'CARSYSTEM 360  /  Operación comercial · Histórico y MVP')
    a.slicers(dates, category, channel, segment)
    for i, (name, title) in enumerate([
        ('Cotizaciones históricas','Cotizaciones históricas'), ('Cotizaciones MVP','Cotizaciones MVP'),
        ('Tasa histórica','Cierre histórico'), ('Tasa MVP','Cierre MVP'), ('Ingresos históricos','Ingresos históricos')]):
        a.card(i, name, title)
    a.chart('columnChart', 'Cotizaciones por mes · histórico y MVP', (24, 312, 839, 228), column('Fechas','Mes'),
            'Cotizaciones históricas','Cotizaciones MVP', sort=(column('Fechas','Mes'),'Ascending'))
    a.chart('barChart', 'Embudo comercial · solicitudes, cierres y ventas', (875,312,541,228),
            column('Embudo','Etapa'), 'Etapa del embudo', sort=(column('Embudo','Etapa'),'Ascending'))
    a.table('Indicadores del bootcamp · línea base, resultado y meta', (24, 552, 930, 286),
            column('Indicadores','Indicador'), measure('Línea base KPI'), measure('Resultado KPI'),
            column('Indicadores','Meta'), measure('Variación KPI'))
    a.table('Medición y calidad del dato', (966,552,450,142), measure('Mediana del expediente','Mediana Excel'),
            measure('Mediana MVP'), measure('Pruebas identificadas'))
    a.table('Actividad comercial', (966,706,450,132), measure('Ganadas visibles'), measure('Perdidas visibles'), measure('Ingresos MVP'))
    a.foot('La guía fija 240 min como referencia. La mediana observada del Excel se informa por separado. Los resultados MVP excluyen pruebas identificadas.')

    b = Page(pages, 'Inventario', 'Inventario y abastecimiento', 'CARSYSTEM 360  /  Conteo inicial · Stock del sistema · Riesgo')
    b.slicers(category, product, ('Inventario','Riesgo','Riesgo'))
    for i, (name, title) in enumerate([
        ('Stock registrado','Registrado histórico'), ('Stock físico inicial','Físico inicial'),
        ('Stock operativo','Operativo actual'), ('Brecha inicial','Brecha inicial'), ('Referencias en riesgo','Referencias en riesgo')]):
        b.card(i, name, title)
    b.chart('columnChart','Registrado, físico y operativo por categoría',(24,312,810,242),
            column('Productos','Categoria','Categoría'),'Stock registrado','Stock físico inicial','Stock operativo')
    b.chart('barChart','Demanda por repuesto · unidades',(846,312,570,242),
            column('Productos','Producto'),'Unidades cotizadas','Unidades vendidas')
    b.table('Detalle de inventario', (24,566,882,272),column('Productos','Producto'),measure('Stock registrado'),
            measure('Stock físico inicial'),measure('Stock operativo'),measure('Stock mínimo'),measure('Punto de reorden'),
            column('Inventario','Riesgo'))
    b.table('Movimientos registrados · incluye pruebas identificadas',(918,566,498,272),
            column('Movimientos','Fecha'),column('Movimientos','Tipo'),column('Movimientos','Calidad'),measure('Movimiento neto'))
    b.foot('El saldo operativo es el que está en SQLite e incluye movimientos de prueba efectuados sobre esa base. El punto de reorden usa 92 días.')

    c = Page(pages, 'Comercial', 'Gestión comercial y clientes', 'CARSYSTEM 360  /  Conversión por canal y segmento · Demanda · Pérdidas')
    c.slicers(dates,channel,segment,('Cotizaciones','Estado','Estado de cotización'),product)
    for i, (name, title) in enumerate([
        ('Ganadas visibles','Ganadas'),('Perdidas visibles','Perdidas'),('Mediana MVP','Mediana MVP'),
        ('Venta cruzada MVP','Venta cruzada MVP'),('Mediana de envío de precio','Mediana envío de precio')]):
        c.card(i,name,title)
    c.chart('barChart','Conversión por segmento',(24,312,465,250),column('Segmentos','Segmento'),'Tasa histórica','Tasa MVP')
    c.chart('barChart','Conversión por canal',(501,312,465,250),column('Canales','Canal'),'Tasa histórica','Tasa MVP')
    c.chart('barChart','Motivos de pérdida',(978,312,438,250),column('Cotizaciones','Motivo'),'Perdidas visibles',
            sort=(measure('Perdidas visibles'),'Descending'))
    c.chart('columnChart','Cotizaciones por estado comercial',(24,574,650,264),column('Cotizaciones','Estado'),'Cotizaciones visibles')
    c.table('Cartera histórica RFM · grupos agregados',(686,574,730,264),
            column('RFM','Grupo'),measure('Cartera RFM'),measure('Valor de cartera'))
    c.foot('RFM es histórico y agregado. El motivo operativo se muestra en categoría general para evitar importar texto personal.')

    d = Page(pages, 'Marketing', 'Marketing y automatizaciones', 'CARSYSTEM 360  /  Campañas históricas · Comunicaciones del MVP · Escenario −20 %')
    d.slicers(campaign, channel, ('Cotizaciones','Variante','Versión de recordatorio'))
    for i,(name,title) in enumerate([
        ('Inversión histórica','Inversión histórica'),('ROAS histórico','ROAS histórico de pago'),
        ('Recordatorios confirmados','Recordatorios confirmados'),('Recuperadas MVP','Recuperadas MVP'),
        ('Correos simulados','Correos simulados')]):
        d.card(i,name,title)
    d.chart('columnChart','Inversión e ingresos históricos por campaña',(24,312,752,253),
            column('Campanas','Campana'),'Inversión histórica','Ingresos atribuidos históricos')
    d.chart('columnChart','Embudo de atribución por campaña',(788,312,628,253),
            column('Campanas','Campana'),'Mensajes de campaña','Contactos de campaña','Cotizaciones de campaña','Ventas de campaña')
    d.table('ROAS e inversión · histórico y simulación −20 %',(24,577,921,261),
            column('Campanas','Campana'),measure('ROAS histórico'),measure('Costo por venta'),measure('Inversión simulada'),
            measure('ROAS simulado'),measure('Estado ROAS'),measure('Ingresos atribuidos MVP'))
    d.table('Recordatorios válidos · comparación A/B',(957,577,459,261),
            column('Cotizaciones','Variante'),measure('Conversión A/B'),measure('Recuperadas MVP'))
    d.foot('El ROAS de pago excluye inversión cero. La simulación conserva ingresos históricos. Un recordatorio anterior al cierre indica asociación temporal.')
    put(pages / 'pages.json', {'$schema': SCHEMA+'report/definition/pagesMetadata/1.0.0/schema.json',
                              'pageOrder': [p.name for p in (a,b,c,d)], 'activePageName': a.name})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--modo', choices=('extracto','odbc'), default='extracto')
    parser.add_argument('--datos', type=Path, default=EXTRACTS)
    parser.add_argument('--salida', type=Path, default=HERE / 'local' / 'proyecto')
    parser.add_argument('--umbral-roas', type=float)
    args = parser.parse_args()
    if args.umbral_roas is not None and (not math.isfinite(args.umbral_roas) or args.umbral_roas <= 0):
        parser.error('El umbral debe ser positivo')
    output = args.salida.resolve()
    if (output / 'Carsystem360.pbip').exists():
        parser.error('Usa una carpeta nueva para conservar cualquier edición realizada en Power BI.')
    put(output / 'Carsystem360.pbip', {'$schema': 'https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json',
        'version': '1.0', 'artifacts': [{'report': {'path': 'Carsystem360.Report'}}],
        'settings': {'enableAutoRecovery': True}})
    tables, relations = model(output / 'Carsystem360.SemanticModel', args.modo, args.datos.resolve(), args.umbral_roas)
    report(output / 'Carsystem360.Report')
    print(f'{output} | {len(tables)} tablas, {len(relations)} relaciones, {len(MEASURES)} medidas, 4 páginas')


if __name__ == '__main__':
    main()
