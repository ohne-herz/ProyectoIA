# Imagen de servicio/ (API del contact center). Sin secretos: la clave llega solo al
# arrancar, por variable de entorno (compose.yaml). Modo por omisión: simulado.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencias antes del código: si solo cambia el código, esta capa se reutiliza.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Solo lo que el servicio necesita: la API, el flujo RAG de src/ y sus datos.
COPY servicio/ servicio/
COPY src/servicio_rag.py src/gobernanza.py src/prevencion_prompt_injection.py src/
COPY src/corpus/ src/corpus/
COPY src/prompts/registro_prompts.json src/prompts/

# Usuario sin privilegios. Solo puede escribir en logs/ y en el índice simulado, que se
# genera al primer uso (ambas carpetas se montan como volúmenes con nombre).
RUN useradd --create-home --uid 10001 app \
    && mkdir -p logs indice_gate2_simulado \
    && chown app:app logs indice_gate2_simulado
USER 10001

EXPOSE 8000

HEALTHCHECK --interval=5s --timeout=3s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/salud', timeout=2)"

CMD ["uvicorn", "servicio.main:app", "--host", "0.0.0.0", "--port", "8000"]
