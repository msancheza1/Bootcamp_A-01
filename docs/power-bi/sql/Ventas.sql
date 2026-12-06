SELECT v.fecha AS Fecha, v.sku AS SKU, coalesce(q.canal,'Sin identificar') AS Canal,
       coalesce(q.segmento,'Sin identificar') AS Segmento, 'Sin atribución' AS Campana,
       'Histórico' AS Origen,'Histórico' AS Calidad,v.cantidad AS Unidades,v.valor_cop AS Ingresos
FROM hist_ventas v LEFT JOIN historia q ON q.cotizacion_id=v.cotizacion_id
UNION ALL
SELECT date(v.at,'-5 hours'),q.sku,q.canal,q.segmento,coalesce(q.campaign_id,'Sin atribución'),
       'MVP',q.calidad,q.quantity,v.value_cop
FROM sales v JOIN operativas q ON q.id=v.quotation_id
