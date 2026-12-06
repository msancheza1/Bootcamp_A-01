SELECT date(coalesce(d.sent_at,d.created_at),'-5 hours') AS Fecha,q.sku AS SKU,
       q.canal AS Canal,q.segmento AS Segmento,coalesce(q.campaign_id,'Sin atribución') AS Campana,
       q.calidad AS Calidad,d.kind AS Tipo,d.status AS EstadoCorreo,d.variant AS Variante,
       CASE WHEN d.status='enviado' AND d.sent_at IS NOT NULL THEN 1 ELSE 0 END AS Confirmado
FROM deliveries d JOIN operativas q ON q.id=d.quotation_id
