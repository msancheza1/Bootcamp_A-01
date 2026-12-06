SELECT campana_id AS Campana,inversion_cop AS Inversion,valor_ventas_con_origen_cop AS Ingresos,
       ventas_con_origen AS Ventas,cotizaciones_con_origen AS Cotizaciones,contactos_registrados AS Contactos,
       mensajes_recibidos_plataforma AS Mensajes,clics AS Clics,alcance AS Alcance
FROM hist_campanas
