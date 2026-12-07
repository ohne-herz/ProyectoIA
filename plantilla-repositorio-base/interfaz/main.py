"""Interfaz web del asistente: sirve una página y reenvía /api/... a la API.

Solo FastAPI y urllib (biblioteca estándar). La API se alcanza por el nombre del servicio
en la red de compose (http://api:8000), nunca por localhost: dentro del contenedor,
localhost es la propia interfaz.
"""
import os
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse

API_URL = os.environ.get("API_URL", "http://api:8000").rstrip("/")
PAGINA = (Path(__file__).resolve().parent / "index.html").read_text(encoding="utf-8")

app = FastAPI(title="Interfaz del asistente de contact center", version="0.1.0")


@app.get("/", response_class=HTMLResponse)
def inicio():
    return PAGINA


@app.get("/salud")
def salud():
    return {"estado": "ok", "api": API_URL}


@app.api_route("/api/{ruta:path}", methods=["GET", "POST"])
async def reenviar(ruta: str, request: Request):
    """Reenvía la petición a la API y devuelve su estado y cuerpo tal cual."""
    destino = f"{API_URL}/{ruta}"
    if request.url.query:
        destino += f"?{request.url.query}"
    cuerpo = await request.body() if request.method == "POST" else None
    cabeceras = {"Content-Type": request.headers.get("content-type", "application/json")}
    peticion = urllib.request.Request(destino, data=cuerpo, headers=cabeceras, method=request.method)
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            return Response(r.read(), status_code=r.status,
                            media_type=r.headers.get("Content-Type", "application/json"))
    except urllib.error.HTTPError as e:  # 4xx/5xx de la API: se devuelven sin cambios
        return Response(e.read(), status_code=e.code,
                        media_type=e.headers.get("Content-Type", "application/json"))
    except OSError:
        return JSONResponse(
            {"codigo": "api_no_disponible", "mensaje": f"No se pudo contactar a la API en {API_URL}."},
            status_code=502,
        )
