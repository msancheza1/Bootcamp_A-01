# Integraciones

## Gemini

Configura en el entorno privado `GEMINI_API_KEY` con una clave nueva y `GEMINI_MODEL` con el código de un modelo habilitado para el proyecto y con salida estructurada. Reinicia la API. El servicio llama a `generateContent` con JSON Schema, tiempo máximo de 12 segundos y el encabezado de autenticación de Google. El modelo recibe cantidad, stock, segmento y las doce respuestas de la base de conocimiento. Los datos de contacto y el texto libre se excluyen de la petición. Una respuesta inválida mantiene disponible la gestión manual. [Protocolo y salida estructurada de Gemini](https://aistudio.google.com/docs/structured-output)

## Make

### Actualizar la estructura de datos en Make

El HTTP 400 corresponde a una validación del webhook. La estructura anterior y el contrato de FastAPI tienen diferencias de nombres, tipos y obligatoriedad. El mensaje genérico no identifica qué dos parámetros fueron rechazados. Los detalles disponibles se pueden consultar en **Webhooks → Logs**. [Webhooks de Make](https://help.make.com/webhooks)

| Estructura anterior | Configuración definitiva |
|---|---|
| `evento=respuesta_automatica` | `tipo=cotizacion` y `automatica=true`. Una respuesta del asesor tiene `automatica=false`. |
| `cotizacion_id=101` como número | `cotizacion_id` es texto, con 32 caracteres hexadecimales. Conserva el UUID en todo el flujo. |
| `cliente_nombre`, `cliente_email` | Mapea el destinatario a `email` como dirección de correo simple. Quita `cliente_nombre` de los campos requeridos. |
| `referencia`, `precio_texto`, `vigencia_texto` | Usa `items[].sku`, `total_cop` numérico y `vigencia_utc` como texto ISO 8601. Formatea precio y fecha en Make. |
| `numero`, `variante` obligatoria | Usa `secuencia` numérica. En cotizaciones, `variante` admite nulo. En recordatorios se usa `A` o `B`. |
| `autorizado` | Usa los booleanos separados `tratamiento_autorizado` y `seguimiento_autorizado`. |
| `baja_url`, `codigo_campana` | Elimina su obligatoriedad del esquema de correo. El cliente puede cancelar recordatorios desde **Seguimiento** con su identificador y clave. Las alertas incluyen `campana_id`. |
| Sin identificador de evento | Guarda `event_id` como clave idempotente y usa el mismo valor para el callback. |

En cada módulo **Custom webhook**, reemplaza la estructura anterior en **Advanced settings → Data structure** y remapea los módulos siguientes. Configura los identificadores como texto, las cantidades e importes como números, las autorizaciones como booleanos e `items` como arreglo de objetos. Permite nulos en `variante`, `respuesta` y `vigencia_utc`. La detección de campos con una muestra permite remapear; si hay una estructura de validación seleccionada, actualízala también. [Configuración del módulo en Make](https://apps.make.com/gateway)

### Encabezados y escenarios

Configura `MAKE_QUOTATION_WEBHOOK_URL` y `MAKE_ROAS_WEBHOOK_URL` con los webhooks HTTPS de clientes y campañas. Usa la URL de clientes también para `MAKE_REMINDER_WEBHOOK_URL` si el router separa ambos tipos de evento. Carsystem envía `X-Webhook-Secret` y `Idempotency-Key` en todas las solicitudes, y añade `x-make-apikey` cuando existe `MAKE_API_KEY`. Si activas autenticación por API key en el webhook de Make, registra la misma clave en el módulo. Habilita la lectura de encabezados en Make para validar `X-Webhook-Secret`. Las URLs de webhook y las claves permanecen en el entorno privado. [Autenticación y encabezados de Make](https://apps.make.com/gateway)

**Cotizaciones**. Procesa `tipo=cotizacion` con `tratamiento_autorizado=true`. Envía una comunicación por cotización y recorre `items` para enumerar cada repuesto. `sku` y `cantidad` en la raíz describen la primera línea y se conservan por compatibilidad. Para una respuesta manual usa `automatica=false` y el texto en `respuesta`.

```json
{
  "event_id": "f34c69307e824d01a6ae282fadd2a434",
  "tipo": "cotizacion",
  "cotizacion_id": "be3d95c112194bdda5cb38d82cfbfac0",
  "secuencia": 1,
  "variante": null,
  "email": "carsystem-prueba@example.com",
  "sku": "MO-201",
  "cantidad": 2,
  "total_cop": 85000,
  "items": [
    {"sku": "MO-201", "cantidad": 2, "precio_unitario_cop": 30000, "subtotal_cop": 60000},
    {"sku": "FI-601", "cantidad": 1, "precio_unitario_cop": 25000, "subtotal_cop": 25000}
  ],
  "respuesta": null,
  "vigencia_utc": "2026-12-13T18:00:00Z",
  "automatica": true,
  "tratamiento_autorizado": true,
  "seguimiento_autorizado": false
}
```

**Recordatorios**. Usan el mismo objeto de cotización con un `event_id` nuevo por recordatorio, `"tipo":"recordatorio"`, `"secuencia":1` o `2`, y `"variante":"A"` o `"B"`. Conservan el UUID de la cotización original. Exige que ambos booleanos de autorización sean verdaderos y que la vigencia sea futura. La API vuelve a revisar el consentimiento y el estado antes de despachar.

**Alertas ROAS**. Procesa el siguiente esquema en su propio webhook. El umbral se configura en `ROAS_MINIMO`. El `event_id` de la alerta es texto hexadecimal de 64 caracteres y se mantiene en los reintentos. El callback de comunicaciones se reserva para cotizaciones y recordatorios.

```json
{
  "event_id": "9e04bd67fd7fc1919c13af34279e41c879e101f7b81d0db2f3040e420e4e91de",
  "tipo": "alerta_roas",
  "periodo": "historico",
  "campana_id": "CMP-PRUEBA",
  "roas": 0.5,
  "umbral": 1.0,
  "fecha_inicio": "2026-11-29",
  "fecha_fin": "2026-12-06"
}
```

### Idempotencia, estados y comprobación

Guarda `event_id` como clave única en Make antes del envío. Si recibes el mismo identificador después de haberlo procesado, devuelve su resultado anterior. Cada escenario puede usar **Webhook response** al final para registrar el procesamiento. La respuesta HTTP 2xx inicial solo deja el despacho en `aceptado`. Tras confirmar el envío, Make llama por HTTPS a `POST /api/webhooks/make` con `X-Webhook-Secret`. Usa `fallido` cuando el proveedor confirme un fallo. FastAPI correlaciona el evento existente y conserva el primer envío confirmado.

```json
{"event_id":"f34c69307e824d01a6ae282fadd2a434","status":"enviado"}
```

En el escenario de clientes, aplica estos filtros en **Router 3** y mapea el campo **To** de cada Gmail al `email` de **Custom Webhook 1**.

| Rama | Filtro | Cuerpo de Gmail |
|---|---|---|
| Gmail 4 | `tipo=cotizacion` y `tratamiento_autorizado=true` | Repuestos de `items`, `total_cop` y `vigencia_utc`. Incluye `respuesta` cuando esté presente. |
| Gmail 5 | `tipo=recordatorio`, `variante=A` y ambos consentimientos verdaderos | Plantilla A con los repuestos, total y vigencia. |
| Gmail 6 | `tipo=recordatorio`, `variante=B` y ambos consentimientos verdaderos | Plantilla B con los repuestos, total y vigencia. |

Para formar el cuerpo, agrega las líneas de `items` en un solo texto antes de Gmail. Si usas un iterador, agrega su salida antes del envío para que Gmail reciba un solo paquete por evento.

**HTTP 7** debe ejecutarse después de Gmail 4. Añade módulos HTTP equivalentes después de Gmail 5 y 6. Usa método **POST**, URL `https://<dominio-activo>/api/webhooks/make`, tipo de contenido **application/json**, encabezado **X-Webhook-Secret** con el valor privado de `MAKE_WEBHOOK_SECRET`, y mapea `event_id` desde **Custom Webhook 1** en el cuerpo JSON. En la ruta de éxito usa `status=enviado`. En la ruta de error definitivo de Gmail usa `status=fallido`. Si falla el módulo HTTP posterior a Gmail, recupera solo el callback con el mismo identificador para evitar duplicar el correo. El estado `enviado` refleja la confirmación del proveedor y la recepción del callback. La entrega en bandeja se verifica por separado.

En el escenario de alertas, filtra `tipo=alerta_roas` y `roas<umbral`. Asigna **To** al responsable autorizado y usa `campana_id`, `roas`, `umbral`, `fecha_inicio` y `fecha_fin` en el cuerpo. Revisa Gmail en el historial del escenario para confirmar el aviso. SQLite registra la aceptación del webhook de alertas.

En producción usa `DEMO_MODE=false` y reinicia FastAPI tras editar `.env`. El worker arranca con FastAPI y programa los recordatorios. En modo demostración la cola registra `simulado` y omite el POST externo. Una conexión rechazada antes de transmitir o un HTTP 429 tiene hasta tres intentos. Una lectura interrumpida, un HTTP 5xx o un despacho interrumpido por reinicio se registra como `sin_confirmar` y requiere revisar el historial de Make. El callback puede resolver ese estado. El panel de comunicaciones muestra el `event_id` para buscar la ejecución. Los logs omiten los cuerpos de respuesta, URLs y credenciales.

Con ngrok, conserva el túnel HTTPS al puerto local 8000 durante la operación y actualiza las URLs de callback en Make si el dominio cambia. La ruta local de inicio es `.\iniciar.bat "C:\Users\User\Downloads\DATOS.xlsx"`. Para un despliegue posterior en AWS configura un dominio HTTPS estable, inyecta los secretos desde un almacén privado y mantén SQLite en almacenamiento persistente si se ejecuta una sola instancia. Actualiza los callbacks de Make al migrar el dominio.

```powershell
./.venv/Scripts/python.exe tools/probar_make.py
./.venv/Scripts/python.exe tools/probar_make.py cliente --mostrar-payload
./.venv/Scripts/python.exe tools/probar_make.py cliente --enviar
```

- El primer comando revisa configuración. `--mostrar-payload` genera una muestra sintética fuera de línea. Los escenarios disponibles son `cliente`, `cliente-manual`, `recordatorio` y `alertas`.
- Antes de usar `--enviar`, deja **Ejecutar una vez** en un escenario de prueba con las salidas reales aisladas. El script usa únicamente el destinatario reservado `carsystem-prueba@example.com` y omite cuerpos de respuesta, claves y enlaces de sus diagnósticos.
- Confirma la recepción en **Logs**. Confirma el procesamiento en el historial de ejecuciones o devuelve, al final de la rama aislada, `{"event_id":"ID_RECIBIDO","procesado":true,"modo":"prueba"}`, mapeando el identificador recibido. El script distingue esa respuesta de un simple HTTP 2xx.
- La muestra directa del script carece de registro de despacho en FastAPI. Para verificar el callback de extremo a extremo usa una instancia de pruebas accesible por HTTPS desde Make, crea la cotización sintética a través de esa instancia y verifica el estado del mismo evento. Conserva la base operativa fuera de esa prueba. [Historial y respuestas de webhooks](https://help.make.com/webhooks)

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
