SELECT h.sku AS SKU,h.stock_registrado AS Registrado,h.stock_fisico AS Fisico,i.stock AS Operativo,
       h.stock_minimo AS Minimo,h.tiempo_reposicion_dias AS DiasReposicion,
       (h.unidades_vendidas_jul_sep*h.tiempo_reposicion_dias+91)/92 AS Reorden,
       CASE WHEN i.stock IS NULL THEN 'Sin stock informado' WHEN i.stock=0 THEN 'Agotado'
            WHEN i.stock<coalesce(h.stock_minimo,0) THEN 'Bajo mínimo'
            WHEN i.stock<=coalesce((h.unidades_vendidas_jul_sep*h.tiempo_reposicion_dias+91)/92,0)
                 THEN 'En punto de reorden' ELSE 'Estable' END AS Riesgo
FROM hist_inventario h LEFT JOIN inventory i USING (sku)
