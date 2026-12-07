# Negocio y contenidos

## Gestión comercial

El cliente particular verifica compatibilidad y total antes de decidir. El taller puede cotizar varias referencias en una sola solicitud. Cada cotización conserva el precio de cada línea y, una vez emitida, tiene vigencia de siete días. Si falta stock en cualquier línea, toda la solicitud queda pendiente para revisión del asesor. Al cerrar como ganada, la API vuelve a verificar todas las existencias y registra, en una transacción, una venta por el total y un movimiento por cada referencia. El motivo queda registrado en la cotización.

Gerencia puede crear la oferta de inauguración desde **Precios y ofertas** con nombre, fechas, descuento y referencia opcional. Acuerda esos valores con el equipo antes de activarla. La venta cruzada sugiere un repuesto en stock de la misma categoría. Se verifica con el asesor la compatibilidad si hace falta. El vínculo registra una segunda solicitud del mismo cliente y permite medir el cierre de ambas.

## Contenidos y tono

- Usa español claro y profesional. Indica moneda, referencia, cantidad y vigencia siempre que correspondan.
- En canales abiertos, comparte el enlace al catálogo y evita nombres, teléfonos o estados de solicitudes.
- El precio confirmado proviene de la API. Garantía, tiempos de reposición y alternativas se comunican con la información verificada por el asesor.
- Los mensajes con fines de seguimiento requieren consentimiento. Respeta la cancelación y el máximo de dos intentos.

| Audiencia | Mensaje base para revisión |
|---|---|
| Particular | «Consulta la referencia de tu vehículo y el precio antes de cotizar. Si tienes dudas de compatibilidad, podemos ayudarte». |
| Taller | «Indícanos referencia y cantidad. Te confirmamos las unidades disponibles y revisamos las alternativas con bodega». |
| RFM preferente | «Consulta con tu asesor las referencias que más compras y la disponibilidad para tu próximo pedido». |
| RFM activo | «Revisa el inventario disponible y solicita una cotización para tu próxima compra». |
| RFM en riesgo | «Si todavía necesitas un repuesto, responde y revisamos las opciones del catálogo contigo». |

| Correo | Asunto | Campos requeridos |
|---|---|---|
| Emisión automática | Tu cotización Carsystem | Referencia, cantidad, total COP, vigencia, identificador. |
| Respuesta del asesor | Respuesta a tu solicitud Carsystem | Identificador y texto confirmado por el asesor. |
| Recordatorio A/B | ¿Necesitas ayuda con tu cotización? | Identificador, vigencia, variante y canal para cancelar el seguimiento. |

## Lanzamiento

En la publicación, presenta el catálogo y el acceso a cotización. En la historia, usa la llamada «Consulta tus repuestos». En el correo, incluye el enlace de campaña y explica cómo consultar el estado de la solicitud. El equipo monta las piezas manualmente en Canva o Figma y deja sus enlaces en [aportes](aportes.md). Los códigos de campaña se pueden usar en enlaces como `/?c=WA-CMP01`.
