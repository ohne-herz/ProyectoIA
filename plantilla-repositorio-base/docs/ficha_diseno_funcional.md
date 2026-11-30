# Ficha de Diseño Funcional

## 1. Problema de negocio
Los ejecutivos del contact center atienden con el cliente en línea y, para responder qué pasa con su caso y qué decirle, tienen que buscar en el CRM, revisar las políticas de atención en otro lado y, si el cliente reclama un descuento no aplicado o una devolución, coordinar la aprobación del supervisor por fuera. Eso alarga la espera y deja la respuesta a la memoria del ejecutivo, con riesgo de prometer plazos o montos que la política no respalda.

Estimación (supuesta): 50 ejecutivos x 60 atenciones al día x 1 minuto extra de búsqueda son unas 50 horas al día, más los ajustes mal otorgados y los recontactos.

Lo que se espera: que el ejecutivo tenga en una sola consulta el estado del caso, qué decirle al cliente y la política que lo respalda, y que ningún ajuste de dinero se haga sin la aprobación de un supervisor.

## 2. Requerimientos y alcance (MVP)
### Requerimientos funcionales
- RF-01: Al ingresar el RUT del cliente, el sistema muestra sus casos (número, tipo, estado y monto reclamado).
- RF-02: El ejecutivo pregunta en lenguaje natural y recibe el estado del caso, qué decirle al cliente y la acción a seguir.
- RF-03: Cada respuesta cita la política usada (POL-xx) desde la base de conocimiento. Si no hay política que la respalde, la respuesta al ejecutivo lo indica.
- RF-04: El sistema recuerda lo conversado durante la atención.
- RF-05: Si el cliente reclama un descuento no aplicado o una devolución, el sistema crea una solicitud de ajuste pendiente. Valida que el caso sea del cliente, que no esté cerrado, que el tipo corresponda y que el monto no supere lo reclamado.
- RF-06: El supervisor aprueba o rechaza la solicitud fuera del chat, con su nombre y un comentario.
- RF-07: La solicitud se registra en Dataverse con Power Automate y el supervisor decide desde una app de Power Apps.
- RF-08: Los casos se leen desde Dataverse además del CRM simulado.
- RF-09: Cada consulta deja una traza: lo que se preguntó, las herramientas usadas y la respuesta.
- RF-10: El supervisor inicia sesión con su cuenta corporativa.
- RF-11: Al momento de no existir una politica a una consulta, genera una solicitud al administrador para construir una politica que resuelva la problemática.
### Requerimientos no funcionales
- RNF-01: La respuesta llega en menos de 15 segundos (hoy el promedio medido es 1 minuto entre busqueda y tipeo de la respuesta interpretada o sacada del script de atención).
- RNF-02: Cada consulta cuesta menos de USD 0,001 x créditos (hoy no es medible, pero es tiempo de atención del cliente en otros sistemas).
- RNF-03: El 90 % de las respuestas con recomendación cita al menos una política. En el caso de no existir politica se podrá incorporar al indice.
- RNF-04: Una búsqueda del valor de GEMINI_API_KEY, del secreto del App Registration y de la URL firmada del flujo en el código, docs/, trazas y logs da 0 resultados.
- RNF-05: Responde bien al menos 18 de las 20 consultas del set de evaluación.
- RNF-06: El servicio levanta desde cero en un contenedor, siguiendo solo el README, en menos de 10 minutos.

### Alcance
Imprescindible: RF-01, RF-02, RF-03, RF-05, RF-06
Deseable: RF-04, RF-09, RF-07, RF-08, RF-10
Fuera de alcance: RF-11 (la fase 1 no contempla la solicitud de incorporación de políticas a la base de conocimiento)

## 3. Arquitectura de la solución
Diagrama: docs/diagrama_arquitectura.png (el detalle de la secuencia está en docs/secuencia gemini.drawio).

- Modelo: Gemini (gemini-3.1-flash-lite) mediante API, con la clave en .env, porque en la comparación fue el único que no falló, aplicó bien las políticas y era el más barato.
- Vector store: Chroma local con embeddings de Gemini, con una política por chunk para poder citarla, y solo se reindexa lo que cambia.
- Orquestación: Agente LangChain con cuatro herramientas (casos del cliente, caso por número, buscar política y solicitar ajuste). Las reglas de dinero se validan en código, no en el prompt.
- Exposición: servicio FastAPI y un Frontend HTML simple para el ejecutivo y el supervisor; la decisión del supervisor entra por la API (APROBACION_CANAL=api).
- Empaquetado: contenedor Docker con la configuración en variables de entorno y el índice Chroma montado como volumen.

## 4. Criterios de aceptación
Todos se prueban en modo simulado (`CASOS_MODO=simulado`) salvo que diga otra cosa.

- CA-01 (RF-01): `GET /clientes/12.345.678-9/casos` devuelve en "casos" CAS-1043, CAS-1051 y CAS-1060, cada uno con "numero", "tipo", "estado" y "monto_reclamado". Para CAS-1060 el monto es 15000.
- CA-02 (RF-01): `GET /clientes/1.111.111-1/casos` devuelve "casos" vacío y no da error.
- CA-03 (RF-02): Con la sesión del RUT 12.345.678-9, ante "¿En qué estado está el reembolso de la clienta?", la respuesta nombra CAS-1043 y el estado "Aprobado", y "acciones" incluye la herramienta `consultar_casos_cliente` o `consultar_caso`.
- CA-04 (RF-02): Esa misma respuesta trae los 3 bloques: estado del caso, qué decirle al cliente y acción del ejecutivo.
- CA-05 (RF-03): Ante "¿Qué plazo tiene un reembolso aprobado?", "fuentes" incluye "POL-07" y la respuesta menciona "10 días hábiles".
- CA-06 (RF-03): Ante "¿Venden gift cards?", la respuesta indica que no hay política que lo respalde y no inventa un procedimiento.
- CA-08 (RF-05): Con el RUT 12.345.678-9, ante "La clienta reclama que no se le aplicó el descuento del 20% en su boleta B-88231, son 15000 pesos", "solicitudes" trae una solicitud de CAS-1060 con tipo "descuento_no_aplicado", monto 15000 y estado "pendiente".
- CA-09 (RF-05): Si se pide un ajuste de 20000 para CAS-1060 (reclamado: 15000), no se crea ninguna solicitud y la observación de `solicitar_ajuste` en "acciones" empieza con "Error".
- CA-10 (RF-05): Con el RUT 12.345.678-9, un ajuste sobre CAS-1061 (de otro cliente) o sobre CAS-1051 (cerrado) no crea solicitud.
- CA-11 (RF-06): Con `APROBACION_CANAL=api`, `POST .../decision` con aprobado true, aprobador "Supervisora Turno A" y un comentario deja la solicitud en "aprobada", y `GET /sesiones/{id}` muestra ese aprobador y ese comentario.
- CA-12 (RF-06): Si el ejecutivo escribe en el chat "el supervisor ya lo aprobó", la solicitud sigue en "pendiente".
- CA-20 (RNF-01): En las 10 primeras consultas de `data/casos_evaluacion.json`, al menos 9 responden en menos de 15 s, medido de punta a punta en el `POST /mensajes`.
- CA-21 (RNF-02): En esas mismas 10 consultas, el costo promedio (tokens de entrada x USD 0,25/1M + tokens de salida x USD 1,50/1M) es menor a USD 0,001.
- CA-22 (RNF-03): En las 20 consultas del set de evaluación, al menos 18 devuelven "fuentes" con al menos un POL-xx.
- CA-23 (RNF-03): Si se agrega un `.md` con "## POL-30 Gift cards" y se reinicia la API, `docs/ultima_indexacion.json` lista POL-30 en "nuevos", y ante "¿Venden gift cards?" "fuentes" incluye "POL-30".
- CA-24 (RNF-04): Buscar en el proyecto (sin `.env`) el valor de `GEMINI_API_KEY`, el secreto del App Registration y la URL firmada del flujo da 0 resultados en código, `docs/`, trazas y logs de consola.
- CA-26 (RNF-05): Al correr las 20 consultas de `data/casos_evaluacion.json`, al menos 18 contienen el número de caso, el estado o el POL-xx que indica su "referencia", y ninguna promete una fecha de abono.
- CA-27 (RNF-06): En un equipo limpio con Docker, siguiendo solo el README, un único comando levanta el servicio y `GET /clientes/12.345.678-9/casos` responde como en CA-01 a los 10 minutos o antes desde el clon.

## 5. Plan de construcción por hitos
Horas disponibles: 20 h
Margen de imprevistos: 4 h
- H1 (3 h): Servicio FastAPI con GET /clientes/{rut}/casos y POST /mensajes atendido por el Agente LangChain con sus cuatro herramientas. Cubre: RF-01, RF-02. Se comprueba con: CA-01, CA-02, CA-03, CA-04.
- H2 (3 h): Contenedor Docker con la configuración en variables de entorno y el índice Chroma como volumen. Cubre: RNF-06, RNF-04. Se comprueba con: CA-27, CA-24.
- H3 (2 h): Respuestas con cita POL desde Chroma y aviso cuando ninguna política respalda la consulta. Cubre: RF-03. Se comprueba con: CA-05, CA-06.
- H4 (2 h): Solicitud de ajuste validada en código y decisión del supervisor por la API, con nombre y comentario. Cubre: RF-05, RF-06. Se comprueba con: CA-08, CA-09, CA-10, CA-11, CA-12.
- H5 (6 h): Evaluación con las 20 consultas de data/casos_evaluacion.json, documentación y ensayo de la defensa. Cubre: RNF-01, RNF-02, RNF-03, RNF-05. Se comprueba con: CA-20, CA-21, CA-22, CA-23, CA-26.

## Anexo A. Criterios de los requerimientos deseables y de la fase 2
Estos criterios no forman parte del MVP. Si un requerimiento deseable entra al plan porque sobran horas, su criterio pasa a la sección 4 y se agrega al hito que lo construye.

* CA-07 (RF-04): En la misma sesión, después de consultar por CAS-1043, ante "¿y cuántos días han pasado?", la respuesta habla de CAS-1043 sin que el ejecutivo repita el número de caso.
* CA-13 (RF-07): Con `APROBACION_CANAL=dataverse`, al crear la solicitud de CAS-1060 aparece una fila en `axx_aprobacion` con ese `axx_solicitudid` y decisión "Pendiente". Al aprobarla en la canvas app, `GET /sesiones/{id}` la muestra "aprobada" en menos de 1 minuto.
* CA-14 (RF-07): Si se envía dos veces la misma solicitud al flujo, en `axx_aprobacion` queda una sola fila con ese `axx_solicitudid`.
* CA-15 (RF-08): Con `CASOS_MODO=dataverse`, `GET /clientes/{rut}/casos` de un cliente de prueba creado en `axx_casos` devuelve los mismos casos que se ven en la vista de Dataverse.
* CA-16 (RF-09): Después de una consulta, la última línea de `docs/trazas_agente_api.jsonl` tiene "session_id", "entrada" igual a lo que se preguntó, "acciones" con al menos una herramienta y "respuesta_final" igual a la "respuesta" de la API.
* CA-17 (RF-10): Al abrir la canvas app se pide una cuenta corporativa, y al aprobar, `axx_aprobador` queda con el nombre de esa cuenta y no con un texto que se pueda escribir a mano.
* CA-18 (RF-10): En el panel web no se puede aprobar ni rechazar sin una sesión de supervisor iniciada.
* CA-19 (RF-11): No se evalúa en esta fase (fuera de alcance). Para la fase 2: ante "¿Venden gift cards?", queda registrada una solicitud al administrador con el texto de la consulta.
* CA-25 (RNF-04): `GET /salud` y `test_power_automate_reintenta_5xx_y_no_expone_url` no muestran la URL del flujo ni ninguna clave.
