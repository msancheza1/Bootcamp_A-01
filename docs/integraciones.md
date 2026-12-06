# Integraciones

## Gemini

Configura en el entorno privado `GEMINI_API_KEY` con una clave nueva y `GEMINI_MODEL` con el código de un modelo habilitado para el proyecto y con salida estructurada. Reinicia la API. El servicio llama a `generateContent` con JSON Schema, tiempo máximo de 12 segundos y el encabezado de autenticación de Google. El modelo recibe cantidad, stock, segmento y las doce respuestas de la base de conocimiento. Los datos de contacto y el texto libre se excluyen de la petición. Una respuesta inválida mantiene disponible la gestión manual. [Protocolo y salida estructurada de Gemini](https://aistudio.google.com/docs/structured-output)

## Make

1. Crea tres escenarios con Custom Webhook para cotizaciones, recordatorios y alertas. Copia las tres URLs HTTPS a `MAKE_QUOTATION_WEBHOOK_URL`, `MAKE_REMINDER_WEBHOOK_URL` y `MAKE_ROAS_WEBHOOK_URL`.
2. Genera un valor privado de al menos 32 caracteres y configura `MAKE_WEBHOOK_SECRET` en la API. Filtra las solicitudes de cada escenario por el encabezado `X-Webhook-Secret`.
3. Guarda `event_id` como clave única en Data Store antes del envío. Procesa las ejecuciones en secuencia y reutiliza la confirmación cuando el evento ya se procesó. Si el proveedor de correo admite idempotencia, propaga el mismo identificador hasta el proveedor.
4. En cotización automática incluye referencia, cantidad, total y vigencia. Para una respuesta manual usa el campo `respuesta` confirmado por el asesor. En recordatorios usa la variante A o B. El flujo confirma autorización, vigencia y estado antes de despachar. Un correo que ya está en procesamiento podría llegar después de una revocación.
5. Cuando el módulo de correo confirme envío, llama al callback por HTTPS. Si confirma un fallo, envía `fallido`. Una respuesta HTTP exitosa de Make solo establece el estado inicial `aceptado`.
6. En el escenario de ROAS envía el aviso al responsable de marketing. La API compara las campañas históricas con `ROAS_MINIMO` y registra cada alerta y resultado; su fuente es el expediente. El modo de demostración inhibe la entrega real. Cambia `DEMO_MODE=false` al habilitar una prueba con un correo autorizado.

Ejemplo del contrato de envío de cotización, con datos de prueba.

```json
{"event_id":"f34c69307e824d01a6ae282fadd2a434","tipo":"cotizacion","cotizacion_id":"be3d95c112194bdda5cb38d82cfbfac0","secuencia":1,"variante":null,"email":"prueba@example.com","sku":"EL-401","cantidad":1,"total_cop":210000,"respuesta":null,"vigencia_utc":"2026-12-13T18:00:00Z"}
```

`POST /api/webhooks/make` con el encabezado compartido:

```json
{"event_id":"f34c69307e824d01a6ae282fadd2a434","status":"enviado"}
```

Un recordatorio usa los mismos campos con `"tipo":"recordatorio"`, `"secuencia":1` o `2` y `"variante":"A"` o `"B"`. La variante se mantiene estable por cotización. Textos iniciales para revisión del equipo:

- A. «Tu cotización sigue vigente. Si necesitas ayuda para confirmar la referencia, responde a este mensaje».
- B. «¿Te gustaría que revisemos la disponibilidad del repuesto de tu cotización? Responde y te ayudamos».

La alerta usa `tipo=alerta_roas`, `periodo=historico`, `event_id`, `campana_id`, `roas`, `umbral`, `fecha_inicio` y `fecha_fin`. Registra recepción e idempotencia en el escenario de alertas. El callback de correos se reserva para cotizaciones y recordatorios.

## Power BI

Genera una clave analítica privada y asígnala a `ANALYTICS_API_KEY`. En Power BI Desktop crea los parámetros de texto `CarsystemUrl` y `CarsystemAnalyticsKey`. Usa el conector Web con autenticación anónima de origen y el encabezado incorporado por M. Crea dos consultas. Mantén las credenciales y el archivo con datos en un espacio autorizado.

```powerquery
let
    Payload = Json.Document(Web.Contents(CarsystemUrl, [
        RelativePath = "api/reports/kpis",
        Headers = [#"X-Analytics-Key" = CarsystemAnalyticsKey]
    ])),
    KPIs = Table.FromRecords(Payload)
in
    KPIs
```

```powerquery
let
    Payload = Json.Document(Web.Contents(CarsystemUrl, [
        RelativePath = "api/reports/campaigns",
        Headers = [#"X-Analytics-Key" = CarsystemAnalyticsKey]
    ])),
    Campanas = Table.FromRecords(Payload)
in
    Campanas
```

En la consulta KPI, separa los indicadores que devuelven registros (segmentos, ROAS y A/B) antes de convertir la columna `actual` a número en la consulta numérica. Nombra esa consulta `KPI Numerico`. Expande los registros de los indicadores desglosados en tablas para sus visuales. Asigna el tipo numérico fijo a las columnas monetarias de `Campanas`. Medidas:

```dax
Mediana respuesta min =
CALCULATE(MAX('KPI Numerico'[actual]), 'KPI Numerico'[indicador] = "tiempo_respuesta_mediana_min")

Tasa cierre =
CALCULATE(MAX('KPI Numerico'[actual]), 'KPI Numerico'[indicador] = "tasa_cierre")

ROAS historico =
DIVIDE(SUM(Campanas[valor_ventas_con_origen_cop]), SUM(Campanas[inversion_cop]))
```

Muestra línea base, actual y meta en tarjetas y una matriz. Presenta el desglose histórico por campaña y filtra inversión positiva para comparar ROAS de pago. Usa `BLANK()` en medidas sin denominador. El conector dispone de endpoints de solo lectura. El archivo `.pbix` se construye en Power BI Desktop.
