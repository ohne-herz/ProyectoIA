# Asistente RAG para ejecutivos de contact center (Alejandro Orrego)

Proyecto de la Especialización en Desarrollo con IA Generativa, para el contact center de una empresa de retail / e-commerce. Responde la pregunta del ejecutivo **"¿qué le respondo a este cliente y en qué estado está su caso?"** cruzando dos fuentes (todos los datos son simulados):

| Fuente | Cómo se usa | Por qué |
|---|---|---|
| Políticas de atención (`src/corpus/politicas_atencion.md`) | RAG: índice Chroma persistido, con citas | Cambian poco y deben citarse |
| Estado del caso (`src/corpus/crm_simulado.json`) | Consulta directa en cada pregunta (CRM simulado) | Cambia en cada interacción: indexarlo dejaría datos viejos |
| Reglas de montos y elegibilidad (POL-15, 16, 20, 21) | Calculadas en código (`evaluar_ajuste`) | Un monto de dinero no debe depender de la interpretación del modelo |

**Casos de prueba del CRM:** `CAS-1043` reembolso vencido (escalamiento POL-12) · `CAS-1060` descuento no aplicado con tope (ajuste POL-15 + aprobación POL-20) · `CAS-1072` devolución de dinero (POL-16) · `CAS-1080` caso cerrado (POL-21) · `CAS-1085` ajuste ya generado (POL-20) · `CAS-1090` reembolso dentro de plazo (POL-07).

## Instalación (de cero)

```bash
git clone <url-del-repositorio>
cd plantilla-repositorio-base
python -m venv venv
# Windows: venv\Scripts\activate     macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
# Edita .env y completa GEMINI_API_KEY (sin clave, el servicio corre en modo --simulado)
python verificar_entorno.py
```

## Indexar el corpus y correr una consulta de punta a punta

El índice se crea solo en la primera corrida y se **reutiliza** en las siguientes. Si editas `src/corpus/politicas_atencion.md`, solo se re-embeben las políticas nuevas o modificadas.

```bash
python src/servicio_rag.py                    # Gemini real (usa GEMINI_API_KEY) -> indice_gate2/
python src/servicio_rag.py --simulado         # sin API ni costo               -> indice_gate2_simulado/
python src/servicio_rag.py --pregunta "¿Que le respondo al cliente del caso CAS-1060?"
python src/servicio_rag.py --interactivo      # el supervisor aprueba o rechaza por teclado
python src/servicio_rag.py --proponer-prompt  # despliegue de una nueva versión de prompt con aprobación
```

Salida esperada (resumen): eventos JSON con el mismo `trace_id` (`consulta_recibida` → `crm_consultado` → `documentos_recuperados` → `consumo_llm` → `respuesta_generada`), la respuesta con `Fuentes: [1] politicas_atencion.md (POL-12)…`, la pausa del punto de supervisión humana y `Proceso terminado sin errores.` Hay un ejemplo completo en `docs/corrida_documentada.md`.

## Verificar el Gate 2

```bash
pytest tests/test_gate2.py -v            # 4 criterios no compensables (modo simulado, sin API)
python src/evaluar_corpus.py --simulado  # precisión / exhaustividad sobre el corpus propio
pytest                                   # suite completa (test_orquestacion requiere GEMINI_API_KEY en .env)
```

## Mapa de la entrega (Gate 2)

| Pieza | Dónde está |
|---|---|
| Indexación persistida + actualización incremental (B25) | `src/servicio_rag.py`: `cargar_corpus`, `sincronizar_indice`, `cargar_indice` |
| Recuperación con citación + métricas sobre el corpus propio (B27) | `responder()` (campo `fuentes`) · `src/evaluar_corpus.py` · `docs/evaluacion_recuperacion.md` |
| Costo y latencia (B28) | `logs/consumo_llm.jsonl` (se genera) · corridas reales previas: `src/registros_latencia_costo.jsonl` |
| Decisión de personalización (B30) | `docs/decision_personalizacion.md` |
| Logging estructurado con `trace_id` + registro de consumo (B31) | `evento()` en `src/servicio_rag.py` → `logs/servicio_rag.jsonl` |
| Filtro de inyección sobre `Document` (B31) | `filtrar_documentos_sospechosos()` + patrones de `src/prevencion_prompt_injection.py` |
| Versionado de prompt + supervisión humana con `interrupt()`/`Command` (B32) | `src/gobernanza.py`: aprobación de escalamiento (POL-12), de ajuste económico (POL-20) y de despliegue de prompt · `src/prompts/registro_prompts.json` |
| Banco de prompts con salida estructurada | `src/prompts/banco.py` · se evalúa con `python -m src.consistencia` |
| Matriz de riesgos (método del Bloque 32) | `src/matriz_riesgos.py` (fuente, valida las reglas de la actividad) → `docs/matriz_riesgos.md` (generado con `--markdown`) |
| Costo, latencia y checklist operativo | `docs/checklist_operativo.md` · resumen de costo/latencia/alertas: `python src/resumen_operativo.py` |
| Autoevaluación | `docs/autoevaluacion_gate2.md` |

## API de ejemplos de clase (`api/`)

Ejemplo del curso (Unidades 3.2 a 3.4): un RAG mínimo con contratos entre componentes, errores con formato común, dos contenedores (API e interfaz) y escenarios de extremo a extremo. Es independiente de `servicio/` (la API propia del contact center) y se ejecuta **desde la carpeta `api/`**.

| Pieza | Archivo |
|---|---|
| Endpoints (`/bienvenido`, `/consultas_v2`, `/envios/{pedido_id}`) | `api/main.py` |
| Cadena RAG simulada: recuperar, armar prompt, modelo, parsear | `api/cadena.py` |
| Contratos entre componentes (`Document`, `AIMessage`, `exigir`) | `api/contratos.py` |
| Validación de entrada y errores `{codigo, mensaje, campos}` (un contrato roto da 500 genérico) | `api/esquemas.py`, `api/errores.py` |
| Composición: `api` (8000) e `interfaz` (8080) | `api/compose.yml`, `api/Dockerfile`, `api/interfaz/` |
| Escenarios y su ejecutor; bitácora de ajustes | `api/escenarios.py`, `api/ejecutar_escenarios.py`, `api/docs/bitacora_ajustes.md` |
| Diagnóstico paso a paso de la cadena | `api/diagnostico.py` |

Sin Docker:

```bash
cd api
uvicorn main:app --reload                       # http://127.0.0.1:8000/docs
python ejecutar_escenarios.py --destino memoria # 14 de 14, sin servidor
python diagnostico.py "¿Cuánto tarda el envío?"
```

Con Docker (Docker Desktop abierto, puertos 8000 y 8080 libres):

```bash
cd api
docker compose up -d --build --wait
python ejecutar_escenarios.py --dos-veces       # por la interfaz: 14 de 14 y "mismos resultados"
python cliente_externo.py
docker compose down
```

Desde la raíz, `pytest tests/test_api_clase.py -q` prueba los escenarios, los errores y los contratos sin servidor.

## Composición con Docker: asistente de contact center (Bloque 38)

Las secciones que siguen explican cómo levantar **la API del contact center (`servicio/`) junto con su interfaz web**, con un solo comando y sin instalar Python. No hace falta conocer el proyecto: basta con seguir los pasos en orden. Todos los comandos son para **Windows PowerShell** y se ejecutan **desde la carpeta raíz del repositorio** (la que contiene `compose.yaml`).

La composición tiene dos servicios:

| Servicio | Qué hace | Dirección en tu equipo |
|---|---|---|
| `api` | API del asistente (FastAPI). Imagen `asistente-contact-center-api:0.3.0`, construida con `Dockerfile` | http://127.0.0.1:8000 (documentación interactiva en http://127.0.0.1:8000/docs) |
| `interfaz` | Página web que consulta la API. Reenvía todo lo que llega a `/api/...` hacia `http://api:8000`. Imagen `asistente-contact-center-interfaz:0.1.0`, construida con `interfaz/Dockerfile` | http://127.0.0.1:8080 |

La interfaz arranca solo cuando la API está sana (`depends_on` con `condition: service_healthy`). El índice simulado y los logs de la API se guardan en dos volúmenes con nombre, `indice` y `logs`, así que sobreviven a un reinicio.

## Requisitos

- **Docker Desktop** instalado y **abierto**. Comprueba que responde:
  ```powershell
  docker compose version     # debe mostrar "Docker Compose version v2..." o superior
  docker info --format '{{.ServerVersion}}'   # si muestra un error, Docker Desktop no está abierto
  ```
- Los puertos **8000** y **8080** libres en tu equipo.
- Solo para ejecutar los verificadores (`verificar_stack.py`, `verificar_entrega.py`, `buscar_secretos.py`): Python 3.11 o superior con las dependencias instaladas (`pip install -r requirements.txt`; ver "Instalación (de cero)").
- **No necesitas clave de Gemini**: por omisión el servicio corre en modo simulado, sin costo.

## Configuración

La configuración llega a los contenedores **solo por variables de entorno**. Ninguna imagen guarda secretos. `compose.yaml` toma cada variable de la sesión de PowerShell o del archivo `.env` de la raíz, y si no existe usa el valor por omisión. El archivo `.env` es opcional, nunca se sube al repositorio (está en `.gitignore`) y no entra a la imagen (está en `.dockerignore`).

```powershell
Copy-Item .env.example .env    # opcional: solo si quieres cambiar algún valor
```

Variables de `.env.example`:

| Variable | Tipo | Por omisión | Para qué sirve |
|---|---|---|---|
| `GEMINI_API_KEY` | **Secreto** | vacía | Clave de Gemini. Solo se usa con `SERVICIO_MODO=real`. Escríbela únicamente en `.env`, nunca en el código, en `compose.yaml` ni en un mensaje. |
| `SERVICIO_MODO` | Configuración | `simulado` | `simulado`: embeddings y modelo simulados, sin API ni costo. `real`: usa Gemini; si falta la clave, el servicio vuelve al modo simulado. |
| `ENTORNO` | Configuración | `desarrollo` | Nombre del entorno (`desarrollo`, `pruebas`, `produccion`). Lo informa `/salud`. |
| `GEMINI_MODEL` | Configuración | `gemini-3.1-flash-lite` | Modelo de Gemini del modo real (ver `docs/decision-arquitectura.md`). |
| `TARIFA_ENTRADA_X1M` | Configuración | `0.25` | Tarifa en USD por millón de tokens de entrada; con ella se calcula el costo registrado. |
| `TARIFA_SALIDA_X1M` | Configuración | `1.50` | Tarifa en USD por millón de tokens de salida. |
| `RAG_LOGS_DIR` | Configuración | `logs/` | Carpeta de logs del flujo RAG **cuando corres sin Docker**. En compose los logs van al volumen `logs`. Déjala comentada en `.env`: si la defines vacía, los logs se escriben en la carpeta actual. |
| `API_URL` | Configuración | `http://api:8000` | Dirección de la API vista desde la interfaz. Dentro de compose debe ser el nombre del servicio (`api`), **nunca `localhost`**: dentro del contenedor, `localhost` es la propia interfaz. |

Para cambiar un valor solo en esta sesión de PowerShell, sin editar `.env`:

```powershell
$env:ENTORNO = "pruebas"
docker compose up -d --wait        # los contenedores toman el nuevo valor
Remove-Item Env:ENTORNO            # vuelve al valor por omisión
```

## Cómo arrancar

```powershell
docker compose up -d --build --wait
```

- `--build` construye las dos imágenes. La primera vez tarda unos minutos, porque descarga `python:3.11-slim` e instala las dependencias; las siguientes reutilizan la caché.
- `--wait` espera a que los dos servicios estén sanos antes de devolverte el control.

Al terminar deberías ver algo como esto:

```
 ✔ Container asistente-contact-center-api-1       Healthy
 ✔ Container asistente-contact-center-interfaz-1  Healthy
```

Luego abre http://127.0.0.1:8080 en el navegador. Arriba verás "Estado de la API: ok (modo simulado, entorno desarrollo)".

## Cómo comprobar que funciona

1. **Estado de los contenedores.** En la columna `STATUS`, los dos deben decir `(healthy)`:
   ```powershell
   docker compose ps
   ```
2. **Salud de la API.** Debe devolver `estado: ok`, `modo: simulado` y `entorno: desarrollo`:
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8000/salud
   ```
3. **La interfaz llega a la API.** Debe devolver `"estado": "ok", "api": "http://api:8000"` y el caso CAS-1043 con `requiere_escalamiento: True`:
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8080/salud
   Invoke-RestMethod http://127.0.0.1:8080/api/casos/CAS-1043
   ```
4. **Una pregunta de punta a punta.** La respuesta incluye `fuentes` (por ejemplo `POL-12`) y una aprobación pendiente de tipo `escalamiento`:
   ```powershell
   Invoke-RestMethod -Method Post http://127.0.0.1:8080/api/mensajes -ContentType "application/json" `
     -Body '{"pregunta": "¿Qué le respondo al cliente del caso CAS-1043?"}'
   ```
5. **Verificación automática.** Hay tres verificadores, que se ejecutan con el entorno virtual activado. Cada uno imprime `PASA`/`FALLA` por comprobación, cierra con "N de M comprobaciones cumplidas" y termina con código 0 solo si todo pasa.
   ```powershell
   python verificar_stack.py      # levanta, prueba (STK-1 a STK-7) y apaga solo; 7 de 7
   python buscar_secretos.py asistente-contact-center-api:0.3.0   # SEC-1 a SEC-5; 5 de 5
   python verificar_entrega.py    # ENT-1 a ENT-7; ENT-6 se informa N/A (ver docs/verificacion_cruzada.md)
   ```
   - `verificar_stack.py` fuerza `SERVICIO_MODO=simulado`, ejecuta contra la API los 20 casos de `casos.py` y siempre apaga la composición al final.
   - `buscar_secretos.py` no lee `.env`. Revisa los archivos del repositorio, que `.env` esté ignorado y nunca versionado, que `.env.example` no tenga valores secretos, y que la imagen no guarde secretos (`docker inspect` + `docker history`).

## Cómo detener

```powershell
docker compose down          # detiene y borra los contenedores y la red; conserva los volúmenes
docker compose down -v       # además borra los volúmenes indice y logs (el índice se regenera solo)
```

Para comprobar que no quedó nada en marcha, `docker compose ps -a` debe mostrar solo los encabezados, sin filas.

## Problemas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `error during connect` o `failed to connect to the docker API` | Docker Desktop no está abierto | Abre Docker Desktop, espera a que diga "Engine running" y repite. |
| `Bind for 0.0.0.0:8000 failed: port is already allocated` (o `8080`) | Otro programa ocupa el puerto. Lo más común es la API de clase (`api/compose.yml`, proyecto `proyecto-clase`), que usa los mismos puertos, o un `uvicorn` local | Busca quién lo ocupa con `docker ps --format "table {{.Names}}\t{{.Ports}}"` y `Get-NetTCPConnection -LocalPort 8000 \| Select-Object OwningProcess`. Si es la API de clase: `docker compose -f api/compose.yml down`. Si es un proceso local: `Stop-Process -Id <OwningProcess>`. Después repite `docker compose up -d --build --wait`. |
| La interfaz responde **502** con `"codigo": "api_no_disponible"` | La interfaz no alcanza la API: la API se cayó, todavía no está sana, o `API_URL` apunta a `localhost` | 1) `docker compose ps`: `api` debe estar `(healthy)`. 2) Revisa el error con `docker compose logs api --tail 50`. 3) Si definiste `API_URL` en `.env`, debe ser `http://api:8000`. 4) Reinicia con `docker compose up -d --wait`. |
| `up --wait` termina con `dependency failed to start` o `unhealthy` | La API no pasó su HEALTHCHECK sobre `/salud` | `docker compose logs api` muestra la causa, por ejemplo una dependencia que falta o un error de permisos. Corrígela y repite con `--build`. |
| `/salud` dice `modo: simulado` aunque pusiste `SERVICIO_MODO=real` | Falta `GEMINI_API_KEY` o está vacía | Escribe la clave en `.env` (nunca en `compose.yaml`) y ejecuta `docker compose up -d --wait`. |
| Los cambios en el código no se ven | Se reutilizó la imagen anterior | Ejecuta `docker compose up -d --build --wait`. |

## Estructura de carpetas

- `src/` : código fuente. `src/servicio_rag.py` es el punto de entrada del Gate 2; el resto son los ejercicios de cada bloque.
- `src/corpus/` : base de conocimiento y CRM simulado.
- `docs/` : decisiones de arquitectura, matriz de riesgos, evaluación y evidencia de corridas.
- `servicio/` : API propia del contact center (Bloques 35 y 36).
- `api/` : API de ejemplos de clase con Docker y compose (ver la sección anterior).
- `interfaz/` : interfaz web de la composición del Bloque 38. La imagen de `servicio/` está en `Dockerfile` y la composición en `compose.yaml`.
- Verificadores del Bloque 38 en la raíz: `verificar_stack.py`, `verificar_entrega.py`, `buscar_secretos.py`.
- `tests/` : pruebas (`tests/test_gate2.py` cubre los criterios no compensables; `tests/test_api_clase.py`, la API de clase; `tests/test_configuracion.py`, la configuración del Bloque 38).
- `indice_gate2*/` y `logs/` : se generan al correr; están en `.gitignore`.

## Reglas que se mantienen durante todo el programa

- Ningún secreto va en el código ni en el repositorio: solo en `.env` (excluido en `.gitignore`).
- Los logs nunca guardan el texto de preguntas, documentos ni respuestas: solo largos, conteos, ids y huellas SHA-256.
- Cada proyecto tiene su propio entorno virtual.

## Registro del ensayo de instalación limpia

**Gate 1 (23/10/2026).** Encontrado: el README no tenía el link del repositorio. Corregido: se agregó el link. Resultado: el repositorio se clonó de forma satisfactoria.

**Gate 2.** Encontrado: el `requirements.txt` de la raíz estaba vacío (el freeze estaba en `src/`), `.env.example` usaba `API_KEY` en vez de `GEMINI_API_KEY` y el README apuntaba al script del Gate 1. Corregido: dependencias directas fijadas en la raíz, `.env.example` actualizado y README con indexación y consulta de punta a punta. Resultado: completar tras clonar en una carpeta nueva y ejecutar los pasos de arriba.
