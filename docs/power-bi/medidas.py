"""Definiciones DAX compartidas por el proyecto y su documentación."""
NUMBER = '#,0'
PERCENT = '0.0%'
MONEY = '"$"#,0" COP"'
MINUTES = '0.00" min"'
ROAS = '0.00"x"'

MVP = "KEEPFILTERS(Cotizaciones[Calidad] = \"Sin marca de prueba\")"
HIST = "KEEPFILTERS(Cotizaciones[Origen] = \"Histórico\")"
CLOSED = "KEEPFILTERS(Cotizaciones[Estado] IN {\"Ganada\", \"Perdida\"})"
PAID = "KEEPFILTERS(Marketing[Inversion] > 0)"
MEASURES = {
    'Cotizaciones visibles': ('COUNTROWS(FILTER(Cotizaciones, Cotizaciones[Calidad] <> "Prueba identificada"))', NUMBER),
    'Pruebas identificadas': ('CALCULATE(COUNTROWS(Cotizaciones), Cotizaciones[Calidad] = "Prueba identificada")', NUMBER),
    'Cotizaciones históricas': (f'CALCULATE(COUNTROWS(Cotizaciones), {HIST})', NUMBER),
    'Cotizaciones MVP': (f'CALCULATE(COUNTROWS(Cotizaciones), {MVP})', NUMBER),
    'Cierres visibles': (f'CALCULATE([Cotizaciones visibles], {CLOSED})', NUMBER),
    'Ganadas visibles': ('CALCULATE([Cotizaciones visibles], KEEPFILTERS(Cotizaciones[Estado] = "Ganada"))', NUMBER),
    'Perdidas visibles': ('CALCULATE([Cotizaciones visibles], KEEPFILTERS(Cotizaciones[Estado] = "Perdida"))', NUMBER),
    'Tasa histórica': (f'CALCULATE(DIVIDE([Ganadas visibles], [Cierres visibles]), {HIST})', PERCENT),
    'Tasa MVP': (f'CALCULATE(DIVIDE(COALESCE([Ganadas visibles],0), [Cierres visibles]), {MVP})', PERCENT),
    'Mediana del expediente': (f'CALCULATE(MEDIAN(Cotizaciones[Minutos]), {HIST})', MINUTES),
    'Mediana MVP': (f'CALCULATE(MEDIAN(Cotizaciones[Minutos]), {MVP})', MINUTES),
    'Referencia guía min': ('240', MINUTES),
    'Variación mediana': ('IF(NOT ISBLANK([Mediana MVP]), [Mediana MVP] - [Referencia guía min])', MINUTES),
    'Automáticas MVP': (
        f'VAR Respondidas = CALCULATE(COUNT(Cotizaciones[Automatica]), {MVP}) RETURN '
        f'DIVIDE(CALCULATE(SUM(Cotizaciones[Automatica]), {MVP}), Respondidas)', PERCENT),
    'Canal histórico': (f'CALCULATE(DIVIDE(CALCULATE([Cotizaciones visibles], KEEPFILTERS(Cotizaciones[Canal] <> "Sin identificar")), [Cotizaciones visibles]), {HIST})', PERCENT),
    'Canal MVP': (f'DIVIDE(COALESCE(CALCULATE([Cotizaciones MVP], KEEPFILTERS(Cotizaciones[Canal] <> "Sin identificar")),0), [Cotizaciones MVP])', PERCENT),
    'Recuperadas MVP': (f'VAR Expuestas = CALCULATE(SUM(Cotizaciones[Expuesta]), {MVP}) RETURN IF(Expuestas > 0, CALCULATE(SUM(Cotizaciones[Recuperada]), {MVP}))', NUMBER),
    'Venta cruzada MVP': (f'VAR Elegibles = CALCULATE(SUM(Cotizaciones[CruzadaElegible]), {MVP}) RETURN DIVIDE(COALESCE(CALCULATE(SUM(Cotizaciones[CruzadaGanada]), {MVP}),0), Elegibles)', PERCENT),
    'Conversión A/B': (f'VAR Elegibles = CALCULATE(COUNTROWS(Cotizaciones), {MVP}, KEEPFILTERS(Cotizaciones[Variante] IN {{"A","B"}})) RETURN DIVIDE(COALESCE(CALCULATE([Ganadas visibles], {MVP}, KEEPFILTERS(Cotizaciones[Variante] IN {{"A","B"}})),0), Elegibles)', PERCENT),
    'Ingresos históricos': ('CALCULATE(SUM(Ventas[Ingresos]), KEEPFILTERS(Ventas[Origen] = "Histórico"))', MONEY),
    'Ingresos MVP': ('CALCULATE(SUM(Ventas[Ingresos]), KEEPFILTERS(Ventas[Calidad] = "Sin marca de prueba"))', MONEY),
    'Unidades vendidas': ('CALCULATE(SUM(Ventas[Unidades]), KEEPFILTERS(Ventas[Calidad] <> "Prueba identificada"))', NUMBER),
    'Unidades cotizadas': ('CALCULATE(SUM(LineasCotizadas[Unidades]), KEEPFILTERS(Cotizaciones[Calidad] <> "Prueba identificada"))', NUMBER),
    'Etapa del embudo': ('SWITCH(SELECTEDVALUE(Embudo[Orden]),1,[Cotizaciones visibles],2,[Cierres visibles],3,[Ganadas visibles])', NUMBER),
    'Stock registrado': ('SUM(Inventario[Registrado])', NUMBER),
    'Stock físico inicial': ('SUM(Inventario[Fisico])', NUMBER),
    'Stock operativo': ('SUM(Inventario[Operativo])', NUMBER),
    'Brecha inicial': ('[Stock físico inicial] - [Stock registrado]', '+#,0;-#,0;0'),
    'Referencias en riesgo': ('COALESCE(CALCULATE(COUNTROWS(Inventario), KEEPFILTERS(Inventario[Riesgo] IN {"Agotado","Bajo mínimo","En punto de reorden"})),0)', NUMBER),
    'Referencias bajo mínimo': ('COALESCE(COUNTROWS(FILTER(Inventario, NOT ISBLANK(Inventario[Operativo]) && Inventario[Operativo]<Inventario[Minimo])),0)', NUMBER),
    'Punto de reorden': ('SUM(Inventario[Reorden])', NUMBER),
    'Stock mínimo': ('SUM(Inventario[Minimo])', NUMBER),
    'Movimiento neto': ('SUM(Movimientos[Unidades])', '+#,0;-#,0;0'),
    'Cartera RFM': ('SUM(RFM[Clientes])', NUMBER),
    'Valor de cartera': ('SUM(RFM[Valor])', MONEY),
    'Mediana de envío de precio': ('MEDIAN(Interacciones[EnvioPrecio])', MINUTES),
    'Interacciones históricas': ('COUNTROWS(Interacciones)', NUMBER),
    'Inversión histórica': ('SUM(Marketing[Inversion])', MONEY),
    'Ingresos atribuidos históricos': ('SUM(Marketing[Ingresos])', MONEY),
    'Ingresos atribuidos MVP': ('CALCULATE([Ingresos MVP], KEEPFILTERS(Campanas[Campana] <> "Sin atribución"))', MONEY),
    'ROAS histórico': (f'DIVIDE(CALCULATE(SUM(Marketing[Ingresos]), {PAID}), CALCULATE([Inversión histórica], {PAID}))', ROAS),
    'Costo por venta': (f'DIVIDE(CALCULATE([Inversión histórica], {PAID}), CALCULATE(SUM(Marketing[Ventas]), {PAID}))', MONEY),
    'Inversión simulada': ('SUMX(Marketing, INT(Marketing[Inversion] * 0.8))', MONEY),
    'ROAS simulado': (f'DIVIDE(CALCULATE(SUM(Marketing[Ingresos]), {PAID}), CALCULATE([Inversión simulada], {PAID}))', ROAS),
    'Mensajes de campaña': ('SUM(Marketing[Mensajes])', NUMBER),
    'Contactos de campaña': ('SUM(Marketing[Contactos])', NUMBER),
    'Cotizaciones de campaña': ('SUM(Marketing[Cotizaciones])', NUMBER),
    'Ventas de campaña': ('SUM(Marketing[Ventas])', NUMBER),
    'Recordatorios confirmados': ('CALCULATE(SUM(Comunicaciones[Confirmado]), Comunicaciones[Tipo] = "recordatorio", Comunicaciones[Calidad] <> "Prueba identificada")', NUMBER),
    'Correos simulados': ('COALESCE(CALCULATE(COUNTROWS(Comunicaciones), Comunicaciones[EstadoCorreo] = "simulado"),0)', NUMBER),
    'Estado ROAS': ('IF(ISBLANK([ROAS histórico]), "No aplica", IF(ISBLANK(pUmbralROAS[Umbral seleccionado]), "Sin umbral", IF([ROAS histórico] < pUmbralROAS[Umbral seleccionado], "Bajo umbral", "En meta")))', None),
}

# La selección es un parámetro de modelo con un único valor y no impone una meta comercial.
MEASURES['Estado ROAS'] = (MEASURES['Estado ROAS'][0].replace(
    'pUmbralROAS[Umbral seleccionado]', 'SELECTEDVALUE(Ajustes[UmbralROAS])'), None)

MEASURES.update({
    'Línea base KPI': ('''SWITCH(SELECTEDVALUE(Indicadores[Orden]),
    1, "240 min (guía)", 2, "0 %", 3, FORMAT([Tasa histórica], "0.0%"),
    4, FORMAT([Canal histórico], "0.0%"), 7, "Ver desglose", 8, "Ver campañas", "Sin registro")''', None),
    'Resultado KPI': ('''VAR K = SELECTEDVALUE(Indicadores[Orden])
VAR Numero = SWITCH(K,1,[Mediana MVP],2,[Automáticas MVP],3,[Tasa MVP],4,[Canal MVP],5,[Recuperadas MVP],6,[Venta cruzada MVP])
RETURN SWITCH(TRUE(), K=7, "Ver segmentos", K=8, "Sin inversión MVP", K=9, IF(ISBLANK([Conversión A/B]),"Sin envíos confirmados","Ver A/B"), ISBLANK(Numero),"Sin datos", K=1,FORMAT(Numero,"0.00") & " min", K=5,FORMAT(Numero,"#,0"), FORMAT(Numero,"0.0%"))''', None),
    'Variación KPI': ('''VAR K = SELECTEDVALUE(Indicadores[Orden])
VAR Base = SWITCH(K,2,0,3,[Tasa histórica],4,[Canal histórico])
VAR Actual = SWITCH(K,2,[Automáticas MVP],3,[Tasa MVP],4,[Canal MVP])
RETURN IF(K=1 && NOT ISBLANK([Variación mediana]),FORMAT([Variación mediana],"+0.00;-0.00;0.00") & " min",
    IF(NOT ISBLANK(Actual) && NOT ISBLANK(Base), FORMAT((Actual-Base)*100,"+0.0;-0.0;0.0") & " pp", "—"))''', None),
})
