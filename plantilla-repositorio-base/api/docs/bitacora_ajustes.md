# Bitácora de ajustes (API de clase)

Escenarios: `api/escenarios.py`. "Antes" y "Después" son escenarios cumplidos sobre el total, medidos el 2026-12-07 con `python ejecutar_escenarios.py --destino memoria` y confirmados por la interfaz de Compose. La línea de base, con el código de `api.zip` tal como llegó, fue 9 de 12.

| Iteración | Qué falló | Palanca | Cambio | Antes | Después | Decisión |
|---|---|---|---|---|---|---|
| 1 | E-04 y E-05: las preguntas con "envío" (con tilde) no encuentran nada | configuración (palabras clave) | agregar "envío" a las palabras del fragmento de envíos en `cadena.py` | 9 de 12 | 11 de 12 | conservar |
| 2 | E-07: la respuesta a una pregunta compuesta tenía una sola parte | prompt (instrucción) | `INSTRUCCION` pide "todo el contexto" y el modelo simulado une los fragmentos | 11 de 12 | 12 de 12 | conservar |
| 3 | E-09: "dónde está mi pedido" respondía "no encuentro" | configuración (palabras clave) | agregar "pedido" al fragmento de envíos | 12 de 12 | 10 de 12 | descartar |
| 4 | E-14 (control nuevo): "despachos a regiones" no encuentra nada | configuración (palabras clave) | agregar "despach" al fragmento de envíos | 13 de 14 | 14 de 14 | conservar |

Notas:

- Iteración 3: "pedido" también aparece en E-10 ("devolver un pedido") y mezcla la respuesta de envíos; se revierte.
- E-13 y E-14 son de control: se agregaron después de ajustar, para detectar sobreajuste. E-14 falló y llevó a la iteración 4.
