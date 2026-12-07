WITH RECURSIVE
operativas AS (
    SELECT q.id, q.sku, q.quantity, q.campaign_id, q.created_at, q.closed_at, q.answered_at,
           q.status, q.automatic, q.cross_sell_sku, q.close_reason, q.unit_price_cop,
           CASE lower(trim(q.segment))
               WHEN 'taller' THEN 'Taller' WHEN 'particular' THEN 'Particular'
               ELSE 'Sin identificar' END AS segmento,
           CASE lower(trim(q.channel))
               WHEN 'web' THEN 'Web' WHEN 'whatsapp' THEN 'WhatsApp'
               WHEN 'instagram' THEN 'Instagram' WHEN 'tienda' THEN 'Mostrador'
               ELSE 'Sin identificar' END AS canal,
           CASE WHEN lower(substr(q.email, instr(q.email, '@') + 1)) IN ('example.com','example.org','example.net')
                     OR lower(q.email) LIKE '%.test' OR lower(q.email) LIKE '%.invalid'
                THEN 'Prueba identificada' ELSE 'Sin marca de prueba' END AS calidad
    FROM quotations q
),
historia AS (
    SELECT q.cotizacion_id, q.fecha, q.sku, q.cantidad, trim(q.estado) AS estado, q.horas_respuesta,
           CASE lower(trim(c.segmento))
               WHEN 'taller' THEN 'Taller' WHEN 'particular' THEN 'Particular'
               ELSE 'Sin identificar' END AS segmento,
           CASE lower(trim(q.canal))
               WHEN 'whatsapp' THEN 'WhatsApp' WHEN 'instagram' THEN 'Instagram'
               WHEN 'correo' THEN 'Correo' WHEN 'teléfono' THEN 'Teléfono'
               WHEN 'mostrador' THEN 'Mostrador' WHEN 'web' THEN 'Web'
               ELSE 'Sin identificar' END AS canal,
           q.motivo_perdida
    FROM hist_cotizaciones q LEFT JOIN hist_clientes c USING (cliente_id)
),
lineas_operativas AS (
    SELECT quotation_id, sku, position, quantity, unit_price_cop FROM quotation_items
    UNION ALL
    SELECT q.id, q.sku, 0, q.quantity, q.unit_price_cop FROM operativas q
    WHERE NOT EXISTS (SELECT 1 FROM quotation_items i WHERE i.quotation_id=q.id)
),
origen_cotizaciones AS (
    SELECT 'H' AS origen, cotizacion_id AS id FROM historia
    UNION ALL SELECT 'M',id FROM operativas
),
indices_cotizacion AS (
    SELECT origen,id,row_number() OVER (ORDER BY origen,id) AS indice FROM origen_cotizaciones
),
primer_ab AS (
    SELECT q.id, (
        SELECT d.variant FROM deliveries d
        WHERE d.quotation_id=q.id AND d.kind='recordatorio' AND d.status='enviado'
          AND d.sent_at IS NOT NULL AND (q.closed_at IS NULL OR d.sent_at<=q.closed_at)
          AND d.variant IN ('A','B')
        ORDER BY d.sent_at,d.sequence,d.id LIMIT 1
    ) AS variante,
    EXISTS (
        SELECT 1 FROM deliveries d
        WHERE d.quotation_id=q.id AND d.kind='recordatorio' AND d.status='enviado'
          AND d.sent_at IS NOT NULL AND (q.closed_at IS NULL OR d.sent_at<=q.closed_at)
    ) AS expuesta
    FROM operativas q
),
ventas_rfm AS (
    SELECT cliente_id, max(fecha) AS ultima, count(*) AS frecuencia, sum(valor_cop) AS valor
    FROM hist_ventas WHERE cliente_id IS NOT NULL AND fecha IS NOT NULL AND valor_cop IS NOT NULL
    GROUP BY cliente_id
),
valores_rfm AS (
    SELECT valor, row_number() OVER (ORDER BY valor) AS orden, count(*) OVER () AS total FROM ventas_rfm
),
corte_rfm AS (
    SELECT max(ultima) AS fecha_corte,
           (SELECT avg(valor) FROM valores_rfm WHERE orden IN ((total+1)/2,(total+2)/2)) AS mediana
    FROM ventas_rfm
),
grupos_rfm AS (
    SELECT CASE WHEN v.ultima IS NULL THEN 'Sin compras'
                WHEN julianday(c.fecha_corte)-julianday(v.ultima)>30 THEN 'En riesgo'
                WHEN v.frecuencia>=2 AND v.valor>=c.mediana THEN 'Preferente'
                ELSE 'Activo' END AS grupo,
           COALESCE(v.valor,0) AS valor
    FROM hist_clientes h LEFT JOIN ventas_rfm v USING (cliente_id) CROSS JOIN corte_rfm c
),
fechas_fuente AS (
    SELECT fecha AS dia FROM hist_cotizaciones UNION ALL SELECT fecha FROM hist_ventas
    UNION ALL SELECT fecha FROM hist_interacciones UNION ALL SELECT fecha_inicio FROM hist_campanas
    UNION ALL SELECT fecha_fin FROM hist_campanas UNION ALL SELECT date(created_at,'-5 hours') FROM quotations
    UNION ALL SELECT date(at,'-5 hours') FROM sales UNION ALL SELECT date(at,'-5 hours') FROM inventory_movements
    UNION ALL SELECT date(created_at,'-5 hours') FROM deliveries UNION ALL SELECT date(sent_at,'-5 hours') FROM deliveries
),
fechas AS (
    SELECT min(dia) AS dia FROM fechas_fuente UNION ALL
    SELECT date(dia,'+1 day') FROM fechas WHERE dia<(SELECT max(dia) FROM fechas_fuente)
)
