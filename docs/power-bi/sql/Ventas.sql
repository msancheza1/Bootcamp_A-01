SELECT v.fecha AS Fecha, v.sku AS SKU, coalesce(q.canal,'Sin identificar') AS Canal,
       coalesce(q.segmento,'Sin identificar') AS Segmento, 'Sin atribución' AS Campana,
       'Histórico' AS Origen,'Histórico' AS Calidad,v.cantidad AS Unidades,v.valor_cop AS Ingresos,1 AS EsVenta
FROM hist_ventas v LEFT JOIN historia q ON q.cotizacion_id=v.cotizacion_id
UNION ALL
SELECT date(v.at,'-5 hours'),l.sku,q.canal,q.segmento,coalesce(q.campaign_id,'Sin atribución'),
       'MVP',q.calidad,l.quantity,
       CASE WHEN NOT EXISTS (SELECT 1 FROM quotation_items i WHERE i.quotation_id=q.id)
         THEN v.value_cop ELSE l.quantity*l.unit_price_cop END,
       CASE WHEN l.position=0 THEN 1 ELSE 0 END
FROM sales v JOIN operativas q ON q.id=v.quotation_id
JOIN lineas_operativas l ON l.quotation_id=q.id
