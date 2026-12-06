# Uso de IA y revisión humana

| Uso durante la implementación | Revisión y corrección | Verificación |
|---|---|---|
| Diseño del importador del Excel | Se contrastaron las nueve hojas y se separaron columnas auxiliares de campos de negocio. Los vacíos quedaron como NULL. | Reimportación del archivo original, conteos por tabla, balance de 284 frente a 127 y verificación de claves foráneas. |
| Diseño del flujo de cotizaciones | El stock se descuenta en el cierre transaccional y el precio usa enteros COP. Se agregó una clave independiente de consulta para clientes. | Pruebas de disponibilidad, cierre doble, stock insuficiente, margen, oferta y permisos. |
| Generación y revisión de código para borradores | Se limitaron las entradas a hechos que el backend conoce y se validaron las salidas con Pydantic. El asesor puede revisar y confirmar. | Respuestas simuladas con campos extra, urgencia fuera de rango y texto vacío. También se verificó que el backend no transmite contacto ni observaciones. |

## Ocho casos funcionales para revisar

| Caso | Resultado esperado |
|---|---|
| Solicitud dentro del stock | Precio calculado en la API y estado enviada; Gemini queda fuera del flujo. |
| SKU con stock cero | Cotización pendiente y borrador si el modelo está disponible. |
| Cantidad mayor que las existencias | Cotización pendiente con información de cantidad y stock para Gemini. |
| Contacto y observación en el formulario | Ambos se conservan en SQLite y se excluyen del contexto del modelo. |
| Respuesta con urgencia fuera del catálogo | Se descarta el borrador y continúa la gestión manual. |
| Respuesta con campos extras | Se descarta antes de guardarla como borrador. |
| Error de red o de autenticación de Gemini | La cotización sigue visible para el asesor. |
| Borrador válido | El asesor confirma o edita antes de que la API encole el correo. |

## Evaluación de las diez PQR

El responsable de IA etiqueta cada PQR con la rúbrica de `backend/app/evaluate_ai.py` y guarda un CSV autorizado con encabezados `pqr_id,urgencia_esperada`. El script evalúa el tipo y el canal, sin enviar nombres, identificadores ni descripción libre. Reporta cobertura y exactitud. La exactitud de este conjunto depende de cuánto sustento otorguen esos campos a las etiquetas.

```powershell
.\.venv\Scripts\python.exe -m backend.app.evaluate_ai "C:\ruta\privada\etiquetas.csv"
```

Estado de entrega. Se ejecutaron pruebas de integración simuladas. La evaluación real requiere la etiqueta de referencia de cada caso y una clave vigente. Evita guardar borradores o resultados con datos personales en el repositorio.
