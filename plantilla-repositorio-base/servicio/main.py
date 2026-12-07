"""Capa HTTP: cada endpoint valida, llama a una función de logica.py y devuelve el modelo."""
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path

from servicio import logica
from servicio.configuracion import entorno
from servicio.errores import registrar
from servicio.esquemas import (PATRON_CASO, PATRON_RUT, CasosCliente, Consulta, ErrorRespuesta,
                               EstadoCaso, Respuesta, Salud)

app = FastAPI(
    title="Asistente para ejecutivos de contact center",
    version="0.2.0",
    description="Responde qué decirle al cliente y en qué estado está su caso, citando la "
                "política de atención (POL-xx). Datos 100 % simulados.",
)
registrar(app)

ERROR_404 = {404: {"model": ErrorRespuesta, "description": "El recurso no existe."}}
ERROR_422 = {422: {"model": ErrorRespuesta, "description": "Entrada invalida."}}

Rut = Annotated[str, Path(pattern=PATRON_RUT, description="RUT con puntos y guion, por ejemplo 12.345.678-9.",
                          examples=["12.345.678-9"])]
CasoId = Annotated[str, Path(pattern=PATRON_CASO, description="Número de caso con formato CAS-0000.",
                             examples=["CAS-1043"])]


@app.get("/salud", response_model=Salud, tags=["sistema"], summary="Comprobar el servicio")
def salud():
    return Salud(estado="ok", modo=logica.modo(), entorno=entorno())


@app.get("/clientes/{rut}/casos", response_model=CasosCliente, tags=["casos"],
         summary="Listar los casos de un cliente (RF-01)", responses=ERROR_422)
def listar_casos(rut: Rut):
    """Casos del cliente con número, tipo, estado y monto reclamado. Lista vacía si no tiene."""
    return CasosCliente(rut=rut, casos=logica.casos_cliente(rut))


@app.get("/casos/{caso_id}", response_model=EstadoCaso, tags=["casos"],
         summary="Consultar el estado de un caso", responses={**ERROR_404, **ERROR_422})
def consultar_caso(caso_id: CasoId):
    """Estado del caso, política aplicable y si requiere escalamiento (POL-12)."""
    try:
        return EstadoCaso(**logica.estado_caso(caso_id))
    except logica.CasoNoEncontrado:
        raise HTTPException(status_code=404, detail=f"No existe el caso {caso_id}.")


@app.post("/mensajes", response_model=Respuesta, tags=["consultas"],
          summary="Preguntar al asistente (RF-02, RF-03)", responses=ERROR_422)
def enviar_mensaje(consulta: Consulta):
    """Estado del caso, qué decirle al cliente y acción del ejecutivo, con las políticas citadas."""
    return Respuesta(**logica.responder(consulta.pregunta))
