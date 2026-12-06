SELECT grupo AS Grupo,count(*) AS Clientes,sum(valor) AS Valor FROM grupos_rfm GROUP BY grupo
