"""Ejecuta los escenarios de extremo a extremo de la API de clase (Bloque 40).

Uso (desde la carpeta api/):
    python ejecutar_escenarios.py                     # por la interfaz: http://127.0.0.1:8080
    python ejecutar_escenarios.py --destino api       # directo a la API: http://127.0.0.1:8000
    python ejecutar_escenarios.py --destino memoria   # sin servidor ni Docker (TestClient)
    python ejecutar_escenarios.py --dos-veces         # comprueba que el resultado se repite

Para "interfaz" y "api", la solucion debe estar arriba: docker compose up -d --build --wait
"""
import sys
import time

import httpx2

from escenarios import ESCENARIOS

DESTINOS = {
    "interfaz": "http://127.0.0.1:8080",
    "api": "http://127.0.0.1:8000",
}


def cliente_de(destino):
    if destino == "memoria":
        from fastapi.testclient import TestClient

        from main import app

        return TestClient(app, raise_server_exceptions=False)
    return httpx2.Client(base_url=DESTINOS[destino], timeout=10)


def enviar(cliente, pregunta, destino):
    """Hace la peticion por el camino que corresponde al destino."""
    if destino == "interfaz":
        return cliente.get("/preguntar", params={"texto": pregunta})
    return cliente.post("/consultas_v2", json={"pregunta": pregunta})


def evaluar(escenario, respuesta):
    """Devuelve los motivos por los que no se cumple (vacia: pasa)."""
    motivos = []
    if respuesta.status_code != escenario["estado"]:
        motivos.append(f"estado {respuesta.status_code}, se esperaba {escenario['estado']}")
    texto = respuesta.text
    for esperado in escenario["contiene"]:
        if esperado not in texto:
            motivos.append(f"falta {esperado!r}")
    for prohibido in escenario.get("no_contiene", []):
        if prohibido in texto:
            motivos.append(f"no debia aparecer {prohibido!r}")
    if "fuentes" in escenario:
        try:
            fuentes = respuesta.json().get("fuentes")
        except ValueError:
            fuentes = None
        if fuentes != escenario["fuentes"]:
            motivos.append(f"fuentes {fuentes}, se esperaba {escenario['fuentes']}")
    return motivos


def correr(destino="interfaz"):
    """Ejecuta todos los escenarios; devuelve un resultado por cada uno."""
    cliente = cliente_de(destino)
    resultados = []
    for e in ESCENARIOS:
        inicio = time.perf_counter()
        try:
            respuesta = enviar(cliente, e["pregunta"], destino)
            motivos = evaluar(e, respuesta)
            estado = respuesta.status_code
        except httpx2.HTTPError as error:
            motivos = [f"sin respuesta: {type(error).__name__}"]
            estado = 0
        ms = round((time.perf_counter() - inicio) * 1000)
        resultados.append({"id": e["id"], "categoria": e["categoria"], "estado": estado, "ms": ms,
                           "motivos": motivos, "descripcion": e["descripcion"]})
    return resultados


def imprimir(resultados):
    for r in resultados:
        marca = "PASA " if not r["motivos"] else "FALLA"
        print(f"{marca} {r['id']} {r['categoria']:<16} {r['estado']:>3} {r['ms']:>4} ms  {r['descripcion']}")
        for motivo in r["motivos"]:
            print(f"      -> {motivo}")
    cumplidos = sum(1 for r in resultados if not r["motivos"])
    print(f"\n{cumplidos} de {len(resultados)} escenarios cumplidos")
    return cumplidos == len(resultados)


def firma(resultados):
    """Lo que debe repetirse igual en dos corridas: estado y motivos."""
    return [(r["id"], r["estado"], tuple(r["motivos"])) for r in resultados]


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    destino = sys.argv[sys.argv.index("--destino") + 1] if "--destino" in sys.argv else "interfaz"
    primera = correr(destino)
    todo_bien = imprimir(primera)
    if "--dos-veces" in sys.argv:
        igual = firma(primera) == firma(correr(destino))
        print("Segunda corrida: " + ("mismos resultados" if igual else "RESULTADOS DISTINTOS"))
        todo_bien = todo_bien and igual
    sys.exit(0 if todo_bien else 1)
