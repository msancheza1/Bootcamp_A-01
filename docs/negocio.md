# Negocio y contenidos

## Gestión comercial

El cliente particular verifica compatibilidad y total antes de decidir. El taller puede solicitar varias unidades y confirmar con el asesor plazo y disponibilidad. Cada cotización congela el precio calculado en COP por siete días. La cotización con unidades suficientes se emite de inmediato. Si las existencias son insuficientes, el asesor puede editar o redactar y confirmar la respuesta. Al cerrar una venta, la API vuelve a verificar inventario. El motivo queda en la cotización y la operación genera un movimiento y una venta.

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
