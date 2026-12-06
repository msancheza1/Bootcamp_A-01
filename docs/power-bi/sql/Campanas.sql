SELECT campana_id AS Campana, trim(nombre) AS Nombre, trim(canal) AS CanalDeclarado,
       fecha_inicio AS Inicio,fecha_fin AS Fin FROM hist_campanas
UNION ALL SELECT 'Sin atribución','Sin atribución',NULL,NULL,NULL
