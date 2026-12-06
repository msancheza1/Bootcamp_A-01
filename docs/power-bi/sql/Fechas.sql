SELECT dia AS Fecha,substr(dia,1,7) AS Mes, cast(substr(dia,1,4) AS integer) AS Anio
FROM fechas WHERE dia IS NOT NULL
