"""Funcionalidad del servicio, sin nada de HTTP.

Reutiliza el flujo del Módulo 2 (src/servicio_rag.py): CRM simulado + RAG con citas +
filtro de inyección + reglas de dinero en código. El índice y el modelo se construyen la
primera vez que se necesitan, no al importar: así el servicio arranca y muestra /docs
sin clave de Gemini.

Modo de ejecución (variable SERVICIO_MODO):
  simulado (por omisión)  embeddings y modelo simulados, sin API ni costo
  real                    Gemini; si falta GEMINI_API_KEY se usa el simulado
"""
import json
import os
import sys
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ / "src") not in sys.path:
    sys.path.insert(0, str(RAIZ / "src"))

import servicio_rag  # noqa: E402  (necesita src/ en la ruta)
from gobernanza import RegistroDePrompts  # noqa: E402

_estado = {}
_candado = threading.Lock()


class CasoNoEncontrado(Exception):
    """El caso tiene formato válido pero no existe en el CRM."""


def modo():
    pedido = os.getenv("SERVICIO_MODO", "simulado").lower()
    if pedido == "real" and os.getenv("GEMINI_API_KEY"):
        return "real"
    return "simulado"


def _componentes():
    """Índice, modelo y registro de prompts, construidos una sola vez."""
    with _candado:
        if not _estado:
            m = modo()
            vectorstore, estado_indice, _ = servicio_rag.cargar_indice(m)
            _estado.update(
                modo=m,
                vectorstore=vectorstore,
                estado_indice=estado_indice,
                modelo=servicio_rag.crear_modelo(m),
                registro=RegistroDePrompts(servicio_rag.ARCHIVO_PROMPTS),
            )
        return _estado


def _crm():
    return json.loads(servicio_rag.ARCHIVO_CRM.read_text(encoding="utf-8"))["casos"]


def _resumen(numero, caso):
    return {
        "numero": numero,
        "tipo": caso["tipo"],
        "estado": caso["estado"],
        "monto_reclamado": caso.get("monto_reclamado"),
    }


def casos_cliente(rut):
    """Casos del cliente; lista vacía si el RUT no tiene casos (no es un error)."""
    rut = rut.upper()
    return [_resumen(n, c) for n, c in _crm().items() if c.get("rut", "").upper() == rut]


def estado_caso(caso_id):
    datos = servicio_rag.consultar_crm(caso_id)
    if not datos or not datos.get("encontrado"):
        raise CasoNoEncontrado(caso_id)
    return {
        **_resumen(caso_id, datos),
        "politica_aplicable": datos.get("politica_aplicable"),
        "requiere_escalamiento": bool(datos.get("requiere_escalamiento")),
    }


def responder(pregunta):
    """Respuesta del flujo RAG con las fuentes como códigos de política (POL-xx)."""
    c = _componentes()
    salida = servicio_rag.responder(
        pregunta, c["vectorstore"], c["modelo"], c["registro"], c["estado_indice"], c["modo"]
    )
    fuentes = list(dict.fromkeys(f["politica"] for f in salida["fuentes"]))
    aprobaciones = [
        {"tipo": a["tipo"], "politica": a["politica"], "caso_id": a["caso_id"]}
        for a in salida["aprobaciones_pendientes"]
    ]
    return {
        "respuesta": salida["respuesta"],
        "fuentes": fuentes,
        "aprobaciones_pendientes": aprobaciones,
        "trace_id": salida["trace_id"],
    }
