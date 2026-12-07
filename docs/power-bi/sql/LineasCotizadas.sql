SELECT i.indice AS CotizacionBI, h.sku AS SKU, h.cantidad AS Unidades
FROM historia h JOIN indices_cotizacion i ON i.origen='H' AND i.id=h.cotizacion_id
UNION ALL
SELECT i.indice, l.sku, l.quantity FROM lineas_operativas l
JOIN indices_cotizacion i ON i.origen='M' AND i.id=l.quotation_id
