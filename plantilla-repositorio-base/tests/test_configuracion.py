"""Configuración del servicio (Bloque 38) y regla ENT-6 de verificar_entrega.py.

Usa monkeypatch: nunca lee el .env real ni depende de una clave de Gemini.
"""
import pytest

from buscar_secretos import hallazgos_en_texto
from servicio.configuracion import (ENTORNO_POR_OMISION, MODELO_POR_OMISION, ConfiguracionIncompleta,
                                    clave_modelo, entorno, modelo_configurado)
from verificar_entrega import NO_APLICA, evaluar_verificacion_cruzada


# ---------------------------------------------------------------- entorno()
def test_entorno_por_omision(monkeypatch):
    monkeypatch.delenv("ENTORNO", raising=False)
    assert entorno() == ENTORNO_POR_OMISION == "desarrollo"


def test_entorno_vacio_usa_el_valor_por_omision(monkeypatch):
    monkeypatch.setenv("ENTORNO", "")
    assert entorno() == "desarrollo"


def test_entorno_definido_se_normaliza(monkeypatch):
    monkeypatch.setenv("ENTORNO", "  Pruebas ")
    assert entorno() == "pruebas"


def test_modelo_configurado(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert modelo_configurado() == MODELO_POR_OMISION
    monkeypatch.setenv("GEMINI_MODEL", "modelo-de-prueba")
    assert modelo_configurado() == "modelo-de-prueba"


# ---------------------------------------------------------------- clave_modelo()
@pytest.mark.parametrize("valor", [None, "", "   "])
def test_clave_faltante_lanza_configuracion_incompleta(monkeypatch, valor):
    if valor is None:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GEMINI_API_KEY", valor)
    with pytest.raises(ConfiguracionIncompleta, match="GEMINI_API_KEY"):
        clave_modelo()


def test_clave_presente_se_devuelve(monkeypatch):
    falsa = "clave-falsa-" + "x" * 8  # construida en la prueba: no es una clave real
    monkeypatch.setenv("GEMINI_API_KEY", falsa)
    assert clave_modelo() == falsa


def test_mensaje_de_error_nunca_incluye_un_valor(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "   ")
    with pytest.raises(ConfiguracionIncompleta) as error:
        clave_modelo()
    assert str(error.value).startswith("Falta GEMINI_API_KEY")
    assert capsys.readouterr().out == ""  # clave_modelo() no imprime nada


def test_salud_informa_el_entorno_sin_secretos(monkeypatch):
    from fastapi.testclient import TestClient
    from servicio.main import app

    falsa = "clave-falsa-" + "y" * 8
    monkeypatch.setenv("ENTORNO", "pruebas")
    monkeypatch.setenv("GEMINI_API_KEY", falsa)
    r = TestClient(app).get("/salud")
    assert r.status_code == 200
    assert r.json()["entorno"] == "pruebas"
    assert falsa not in r.text


# ---------------------------------------------------------------- regla ENT-6
def test_ent6_no_aplica_se_informa_como_na():
    assert evaluar_verificacion_cruzada("# Verificacion\n\nEstado: NO APLICA\n") == NO_APLICA


def test_ent6_no_aplica_no_cuenta_como_cumplida():
    assert evaluar_verificacion_cruzada("Estado: NO APLICA") is not True


def test_ent6_realizada_pasa():
    assert evaluar_verificacion_cruzada("Estado: REALIZADA\nRevisor: ...") is True


@pytest.mark.parametrize("texto", ["", None, "Sin estado", "Estado: PENDIENTE", "Estado: NO APLICA todavia"])
def test_ent6_sin_estado_valido_falla(texto):
    assert evaluar_verificacion_cruzada(texto) is False


def test_ent6_archivo_del_repositorio_esta_en_no_aplica():
    from pathlib import Path
    texto = (Path(__file__).resolve().parent.parent / "docs" / "verificacion_cruzada.md").read_text(encoding="utf-8")
    assert evaluar_verificacion_cruzada(texto) == NO_APLICA


# ---------------------------------------------------------------- detector de buscar_secretos.py
def test_detector_encuentra_asignacion_y_firma_sin_devolver_el_valor():
    valor = "abcd" * 4
    texto = f"MI_API_KEY={valor}\nurl?sv=1&sig={valor}%3D\n"
    hallazgos = hallazgos_en_texto(texto)
    assert {tipo for _, tipo in hallazgos} == {"asignacion KEY/SECRET/TOKEN", "firma sig="}
    assert all(valor not in str(h) for h in hallazgos)


def test_detector_exceptua_solo_la_huella_pgp_publica_de_la_imagen_base():
    huella = "0123456789ABCDEF" * 2 + "01234567"  # 40 hex, como la GPG_KEY de python:*-slim
    assert hallazgos_en_texto(f"ENV GPG_KEY={huella}\n") == []
    assert hallazgos_en_texto("GPG_KEY=no-es-una-huella-pgp\n") != []


def test_detector_ignora_lecturas_de_entorno_y_valores_vacios():
    texto = 'API_KEY = os.getenv("GEMINI_API_KEY")\nGEMINI_API_KEY=\nTOKEN: ${TOKEN:-}\n'
    assert hallazgos_en_texto(texto) == []
