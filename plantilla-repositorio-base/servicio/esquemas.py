"""Contrato de la API: qué entra y qué sale de cada endpoint."""
from pydantic import BaseModel, ConfigDict, Field

# Formatos de los identificadores del CRM simulado.
PATRON_RUT = r"^\d{1,2}\.\d{3}\.\d{3}-[\dkK]$"
PATRON_CASO = r"^CAS-\d{4}$"


class Consulta(BaseModel):
    # Recorta espacios y rechaza campos que el contrato no define (422 en vez de ignorarlos).
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")    # 500 caracteres: cada consulta termina en una llamada al modelo y RNF-02 fija un
    # costo menor a USD 0,001 por consulta; una pregunta real del ejecutivo cabe holgada.
    pregunta: str = Field(
        min_length=3,
        max_length=500,
        description="Pregunta del ejecutivo en lenguaje natural, entre 3 y 500 caracteres. "
                    "Si menciona un caso (CAS-0000), se consulta su estado en el CRM.",
        examples=["¿Qué le respondo al cliente del caso CAS-1043?"],
    )


class AprobacionPendiente(BaseModel):
    tipo: str = Field(description="escalamiento o ajuste_economico.")
    politica: str = Field(description="Política que exige la aprobación (POL-12 o POL-20).")
    caso_id: str = Field(description="Caso al que corresponde la aprobación.")


class Respuesta(BaseModel):
    respuesta: str = Field(description="Estado del caso, qué decirle al cliente y acción del ejecutivo.")
    fuentes: list[str] = Field(description="Políticas citadas (POL-xx); vacía si no hay respaldo.")
    aprobaciones_pendientes: list[AprobacionPendiente] = Field(
        description="Acciones que deben pasar por un supervisor antes de comunicarse al cliente."
    )
    trace_id: str = Field(description="Identificador de la consulta en los registros del servicio.")


class ResumenCaso(BaseModel):
    numero: str = Field(description="Número del caso (CAS-0000).")
    tipo: str = Field(description="Tipo de caso: Reembolso, Descuento no aplicado, etc.")
    estado: str = Field(description="Estado del caso en el CRM simulado.")
    monto_reclamado: int | None = Field(description="Monto reclamado en pesos chilenos; null si no aplica.")


class CasosCliente(BaseModel):
    rut: str = Field(description="RUT consultado.")
    casos: list[ResumenCaso] = Field(description="Casos del cliente; vacía si no tiene casos.")


class EstadoCaso(ResumenCaso):
    politica_aplicable: str | None = Field(description="Política que rige el caso, si corresponde.")
    requiere_escalamiento: bool = Field(description="True si el caso superó el plazo comprometido (POL-12).")


class Salud(BaseModel):
    estado: str = Field(description="ok si el servicio responde.")
    modo: str = Field(description="simulado (sin API) o real (Gemini).")
    entorno: str = Field(description="Entorno de ejecución (variable ENTORNO); nunca incluye secretos.")


class CampoInvalido(BaseModel):
    campo: str = Field(description="Campo que no cumple la regla.")
    problema: str = Field(description="Qué regla incumple.")


class ErrorRespuesta(BaseModel):
    codigo: str = Field(description="Código estable del error.")
    mensaje: str = Field(description="Explicación legible del error.")
    campos: list[CampoInvalido] | None = Field(default=None, description="Detalle por campo, si aplica.")
