# Controles y contrato REST

Al crear una cotización, `POST /api/quotations` acepta `items` con pares `sku` y `quantity`, o los campos `sku` y `quantity` en la raíz para las solicitudes de un repuesto existentes. La respuesta incluye las líneas en `items`. El total solo se publica al emitir la cotización.

| Control | Implementación |
|---|---|
| Autenticación | Argon2id para contraseñas, JWT firmado con expiración y límite de intentos en memoria por IP y usuario. |
| Roles | Asesor y gerencia en API. Precio, ofertas, reglas, auditoría y cartera RFM requieren gerencia. |
| Entradas | Pydantic, filtros parametrizados mediante SQLAlchemy, límites para formularios y errores que omiten valores ingresados. |
| Secretos | Archivo de entorno excluido de Git. Clave de Gemini y secretos de integración en backend. |
| Datos | Excel local y autenticación obligatoria para datos del equipo. El catálogo solo publica información comercial. |
| Auditoría | Registra cambios de precio, reglas, consentimientos, estados, respuestas y ventas con actor y UTC. |
| Respaldo | SQLite Backup API y verificación de integridad. La restauración escribe a un archivo nuevo. |
| IA | Hechos controlados, salida estructurada y verificación humana antes de la respuesta al cliente. |

La consulta pública requiere el identificador y una clave aleatoria enviada en `X-Quote-Token`. SQLite guarda el hash de esa clave. React presenta texto de usuarios y borradores como texto. Se sirve en el mismo origen que la API. El despliegue usa HTTPS y deja la base fuera del directorio servido.

| Acceso | Operaciones |
|---|---|
| Público | `GET /api/health`, `GET /api/products`, `GET /api/products/{sku}`, `POST /api/quotations`, `POST /api/auth/login` |
| Clave de cotización | `GET /api/customer/quotations/{id}`, `DELETE /api/customer/quotations/{id}/consent` |
| Asesor y gerencia | `GET /api/auth/me`, `GET /api/quotations`, `GET /api/quotations/{id}`, `PATCH /api/quotations/{id}/respond`, `PATCH /api/quotations/{id}/close`, `GET /api/inventory`, `GET /api/inventory/movements` |
| Gerencia | `PATCH /api/products/{sku}/price`, `GET /api/commercial`, `PUT /api/commercial/rules/{segment}`, `POST /api/commercial/offers`, `GET /api/reports/segments`, `GET /api/audit` |
| Gerencia o clave analítica | `GET /api/reports/kpis`, `GET /api/reports/campaigns` |
| Make autorizado | `POST /api/webhooks/make` con `X-Webhook-Secret` |

Los parámetros de filtro, validaciones y cuerpos están en Swagger bajo `/api/docs`. Para una instalación con múltiples procesos, el límite de autenticación requiere un almacén compartido. Esta entrega configura un solo proceso.
