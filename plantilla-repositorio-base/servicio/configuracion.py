"""Configuración del servicio leída de variables de entorno (nunca del código ni de la imagen).

Configuración (no secreta): ENTORNO, GEMINI_MODEL, SERVICIO_MODO.
Secreto: GEMINI_API_KEY. Solo se entrega a quien la pide con clave_modelo(); ningún mensaje,
log ni respuesta HTTP incluye su valor.
"""
import os

ENTORNO_POR_OMISION = "desarrollo"
MODELO_POR_OMISION = "gemini-3.1-flash-lite"  # docs/decision-arquitectura.md


class ConfiguracionIncompleta(RuntimeError):
    """Falta una variable obligatoria. El mensaje nombra la variable, nunca su valor."""


def entorno():
    """Nombre del entorno (desarrollo, pruebas, produccion); 'desarrollo' si no se define."""
    return (os.getenv("ENTORNO") or ENTORNO_POR_OMISION).strip().lower()


def modelo_configurado():
    """Modelo de Gemini que usará el modo real."""
    return (os.getenv("GEMINI_MODEL") or MODELO_POR_OMISION).strip()


def clave_modelo():
    """Clave de Gemini. Lanza ConfiguracionIncompleta si falta o está vacía."""
    clave = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not clave:
        raise ConfiguracionIncompleta(
            "Falta GEMINI_API_KEY: definela en .env o en el entorno, o usa SERVICIO_MODO=simulado."
        )
    return clave
