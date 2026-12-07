"""Pruebas de la API de ejemplos de clase (carpeta api/).

api/ es un proyecto plano (main.py, cadena.py, contratos.py...) que corre con `uvicorn main:app`
dentro de su carpeta y en su contenedor. Para probarlo desde la raiz sin chocar con src/cadena.py
(pytest.ini pone src/ en la ruta), los modulos de api/ se cargan aislados en un fixture y se
restauran al terminar.
"""
import importlib
import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

API = Path(__file__).resolve().parents[1] / "api"
MODULOS = ("main", "cadena", "contratos", "esquemas", "errores", "escenarios")


def _cargar_escenarios():
    spec = importlib.util.spec_from_file_location("api_clase_escenarios", API / "escenarios.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.ESCENARIOS


ESCENARIOS = _cargar_escenarios()


@pytest.fixture(scope="module")
def api():
    guardados = {m: sys.modules.pop(m) for m in MODULOS if m in sys.modules}
    sys.path.insert(0, str(API))
    try:
        modulos = {m: importlib.import_module(m) for m in ("main", "cadena", "contratos")}
        yield modulos
    finally:
        sys.path.remove(str(API))
        for m in MODULOS:
            sys.modules.pop(m, None)
        sys.modules.update(guardados)


@pytest.fixture
def cliente(api):
    return TestClient(api["main"].app, raise_server_exceptions=False)


@pytest.mark.parametrize("escenario", ESCENARIOS, ids=[e["id"] for e in ESCENARIOS])
def test_escenario(cliente, escenario):
    r = cliente.post("/consultas_v2", json={"pregunta": escenario["pregunta"]})
    assert r.status_code == escenario["estado"], r.text
    for texto in escenario["contiene"]:
        assert texto in r.text
    for texto in escenario.get("no_contiene", []):
        assert texto not in r.text
    if "fuentes" in escenario:
        assert r.json()["fuentes"] == escenario["fuentes"]


def test_pedido_existente(cliente):
    r = cliente.get("/envios/PED-1001")
    assert r.status_code == 200
    assert r.json() == {"pedido_id": "PED-1001", "estado": "En tránsito"}


def test_pedido_inexistente_da_404_con_formato_comun(cliente):
    r = cliente.get("/envios/PED-9999")
    assert r.status_code == 404
    assert r.json()["codigo"] == "no_encontrado"


def test_pedido_mal_formado_nombra_el_campo(cliente):
    r = cliente.get("/envios/1001")
    assert r.status_code == 422
    assert r.json()["campos"][0]["campo"] == "pedido_id"


def test_metodo_no_permitido(cliente):
    r = cliente.delete("/consultas_v2")
    assert r.status_code == 405
    assert r.json()["codigo"] == "metodo_no_permitido"


def test_contrato_un_documento_con_campo_extra_se_rechaza(api):
    contratos = api["contratos"]
    with pytest.raises(contratos.ContratoIncumplido, match="retriever.invoke"):
        contratos.exigir(list[contratos.Document],
                         [{"page_content": "x", "metadata": {"source": "m.pdf"}, "score": 1}],
                         "retriever.invoke")


def test_contrato_roto_responde_500_generico_sin_filtrar_el_detalle(api, cliente, monkeypatch):
    class RetrieverRoto:
        def invoke(self, query):
            return [{"texto": "sin page_content", "metadata": {"source": "manual.pdf"}}]

    monkeypatch.setattr(api["main"], "chain", api["cadena"].RAGChain(retriever=RetrieverRoto()))
    r = cliente.post("/consultas_v2", json={"pregunta": "plazo de devolucion"})
    assert r.status_code == 500
    assert r.json() == {"codigo": "error_interno", "mensaje": "Ocurrio un error inesperado."}
    assert "page_content" not in r.text


def test_la_instruccion_de_todo_el_contexto_une_los_fragmentos(api):
    cadena = api["cadena"]
    prompt = cadena.SimplePromptTemplate().format(context="- A.\n- B.", question="?")
    assert cadena.FakeChatModel().invoke(prompt) == {"content": "A. B."}
