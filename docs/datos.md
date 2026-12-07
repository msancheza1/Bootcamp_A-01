# Datos, reglas e indicadores

La cabecera `quotations` representa una solicitud y `quotation_items` registra su precio y cantidad por referencia. Para cotizaciones anteriores, la cabecera aporta la única línea. En Power BI, `Cotizaciones` conserva una fila por solicitud y `LineasCotizadas` lleva las cantidades al producto correcto. La tabla analítica `Ventas` reparte el importe por SKU y usa `EsVenta` para contar una sola operación. Regenera el proyecto de Power BI para incorporar la tabla de líneas y su relación.

El importador lee el libro autorizado mediante openpyxl en modo de solo lectura. SQLAlchemy define los tipos, las claves e índices. Se conserva el Excel como fuente y se registra su hash SHA-256, los conteos, los faltantes y las referencias que requieran revisión en `import_runs`. El mismo archivo vuelve a producir el informe sin reinsertar registros. Una segunda fuente distinta requiere una base separada para evitar sobrescribir datos operativos.

| Tabla histórica | Filas | Clave | Relaciones principales |
|---|---:|---|---|
| `hist_clientes` | 12 | cliente_id | Segmento, canal y autorización histórica |
| `hist_productos` | 12 | sku | Nombre, categoría, precio COP, compatibilidad textual |
| `hist_campanas` | 5 | campana_id | Inversión, atribución y embudo |
| `hist_inventario` | 12 | sku | Producto, cantidades, costo y reposición |
| `hist_cotizaciones` | 96 | cotizacion_id | Cliente y producto |
| `hist_ventas` | 44 | venta_id | Cotización, cliente y producto |
| `hist_interacciones` | 204 | interaccion_id | Cliente, campaña, cotización y producto cuando se conocen |
| `hist_publicaciones` | 22 | post_id | Campaña y métricas por publicación |
| `hist_pqr` | 10 | pqr_id | Cliente, venta, cotización y producto |

Los campos de los nueve esquemas se enumeran en `backend/app/import_data.py`. Las claves son texto y el dinero se guarda como enteros COP. Fechas y horas de Excel se normalizan a ISO. Los vacíos se guardan como NULL, incluso los identificadores vacíos representados como texto. Se excluyen columnas de cálculo sin encabezado y las auxiliares `Columna1` y `Columna2`. En PQR hay dos filas auxiliares sin ID. Una fila de datos con clave ausente o duplicada hace fallar la transacción. Una referencia no vacía e inválida queda registrada en el informe local y se importa sin vínculo. La importación real pasó `PRAGMA foreign_key_check`.

El conteo fue de **284 unidades registradas y 127 físicas**. La diferencia física menos registrada es **−157**. `inventory` comienza con el físico. `inventory_movements` y `sales` se actualizan al cerrar la cotización como ganada. El punto de reorden es el techo de unidades vendidas de julio a septiembre × días de reposición ÷ 92 días. La alerta usa el mayor valor entre el punto de reorden y el mínimo del expediente.

El catálogo muestra el precio publicado. En la cotización se aplica el mayor descuento entre la regla del cliente y las ofertas vigentes. El resultado respeta un mínimo de precio calculado como costo ÷ (1 − margen), redondeado hacia arriba. Las reglas comienzan con descuentos y márgenes en cero para que gerencia configure valores aprobados. El perfil de precio se elige por tipo de comprador, mientras que el RFM histórico de clientes está disponible para gerencia. RFM usa la última fecha de venta del expediente como referencia, el número de compras y el valor acumulado. Los clientes con compra hace más de 30 días se clasifican en riesgo. Entre los demás, preferente requiere dos compras y un total igual o superior a la mediana de compradores.

| Indicador | Cálculo y período |
|---|---|
| Mediana de respuesta | Minutos desde creación hasta respuesta, entre solicitudes respondidas. Línea base de la guía de 240 min. Meta menor que 240 min. |
| Automáticas | Respuestas automáticas ÷ solicitudes respondidas. Línea base de 0 % según guía. |
| Tasa de cierre | Ganadas ÷ cerradas. Histórica 44/96, 45,8 %. |
| Canal identificado | Solicitudes con canal conocido ÷ recibidas. Se considera `otro` no identificado en el MVP. |
| Recuperadas | Cotizaciones ganadas después de un recordatorio confirmado por Make. Es una asociación temporal. |
| Venta cruzada | Cotizaciones principales ganadas con complemento sugerido y vendido ÷ principales ganadas con complemento sugerido. |
| Conversión por segmento | Ganadas ÷ cerradas dentro de cada segmento. |
| ROAS | Ingresos atribuidos ÷ inversión del mismo período. El ROAS actual requiere inversión operativa del mismo período. |
| A/B | Cotizaciones ganadas ÷ cotizaciones con entrega confirmada por variante. El cálculo cuenta una exposición por cotización. |

Los valores no observados se presentan como **Sin datos**. Solo dos campañas históricas tienen inversión positiva y ROAS calculable. Las cinco campañas figuran en el panel. El escenario de reducción del 20 % mantiene ingresos constantes y se presenta como hipotético. Cuando el equipo acuerde sus metas, configúralas en `KPI_TARGETS_JSON` como un objeto con el identificador del KPI de la API y su meta en texto. El umbral operativo de alerta ROAS se configura por separado mediante `ROAS_MINIMO`.
