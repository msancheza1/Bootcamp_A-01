SELECT fecha AS Fecha, sku_consultado AS SKU, coalesce(campana_id,'Sin atribución') AS Campana,
       CASE lower(trim(canal))
           WHEN 'whatsapp' THEN 'WhatsApp' WHEN 'instagram' THEN 'Instagram'
           WHEN 'correo' THEN 'Correo' WHEN 'teléfono' THEN 'Teléfono'
           WHEN 'mostrador' THEN 'Mostrador' WHEN 'web' THEN 'Web'
           ELSE 'Sin identificar' END AS Canal,
       minutos_primera_respuesta AS PrimeraRespuesta,minutos_envio_precio AS EnvioPrecio
FROM hist_interacciones
