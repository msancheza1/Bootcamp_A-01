SELECT date(m.at,'-5 hours') AS Fecha,m.sku AS SKU, m.quantity AS Unidades,
       CASE WHEN m.quantity<0 THEN 'Salida' WHEN m.quantity>0 THEN 'Entrada' ELSE 'Sin cambio' END AS Tipo,
       coalesce(q.calidad,'Sin marca de prueba') AS Calidad
FROM inventory_movements m LEFT JOIN operativas q ON q.id=m.quotation_id
