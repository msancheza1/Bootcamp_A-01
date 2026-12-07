SELECT fecha AS Fecha, sku AS SKU, canal AS Canal, segmento AS Segmento,
       'Sin atribución' AS Campana, estado AS Estado, 'Histórico' AS Origen, 'Histórico' AS Calidad,
       cantidad AS Unidades, horas_respuesta*60.0 AS Minutos, NULL AS Automatica,
       motivo_perdida AS Motivo, NULL AS Expuesta, NULL AS Variante, NULL AS Recuperada,
       NULL AS CruzadaElegible, NULL AS CruzadaGanada, i.indice AS CotizacionBI
FROM historia h JOIN indices_cotizacion i ON i.origen='H' AND i.id=h.cotizacion_id
UNION ALL
SELECT date(q.created_at,'-5 hours'), q.sku, q.canal, q.segmento, COALESCE(q.campaign_id,'Sin atribución'),
       CASE q.status WHEN 'ganada' THEN 'Ganada' WHEN 'perdida' THEN 'Perdida'
           WHEN 'enviada' THEN 'Emitida' ELSE 'Pendiente' END,
       'MVP',q.calidad,q.quantity,
       CASE WHEN q.answered_at>=q.created_at THEN
           round((julianday(q.answered_at)-julianday(q.created_at))*1440.0,6) END,
       CASE WHEN q.answered_at>=q.created_at THEN q.automatic END,
       CASE WHEN q.status='perdida' THEN CASE WHEN nullif(trim(q.close_reason),'') IS NULL
           THEN 'Sin motivo' ELSE 'Motivo operativo registrado' END END,
       ab.expuesta,ab.variante,CASE WHEN ab.expuesta=1 AND q.status='ganada' THEN 1 ELSE 0 END,
       CASE WHEN q.status='ganada' AND q.cross_sell_sku IS NOT NULL THEN 1 ELSE 0 END,
       CASE WHEN q.status='ganada' AND q.cross_sell_sku IS NOT NULL AND l.status='ganada'
                 AND l.calidad<>'Prueba identificada' THEN 1 ELSE 0 END,
       i.indice
FROM operativas q JOIN primer_ab ab ON ab.id=q.id
JOIN indices_cotizacion i ON i.origen='M' AND i.id=q.id
LEFT JOIN cross_sell_links a ON a.primary_id=q.id LEFT JOIN operativas l ON l.id=a.related_id
