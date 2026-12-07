"""Levanta la composición, la comprueba de punta a punta y la apaga (Bloque 38).

Uso:  python verificar_stack.py

Fuerza SERVICIO_MODO=simulado en el entorno del proceso (sin API ni costo) y ejecuta
"docker compose down" al final siempre, aunque falle una comprobación.
Código de salida 0 solo si las 7 comprobaciones pasan.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import httpx2

from casos import CASOS, ejecutar_caso

RAIZ = Path(__file__).resolve().parent
PROYECTO = "asistente-contact-center"
API = "http://127.0.0.1:8000"
INTERFAZ = "http://127.0.0.1:8080"
ENTORNO = {**os.environ, "SERVICIO_MODO": "simulado"}


def compose(*args, timeout=900):
    # La salida se captura y no se imprime completa: "config" sin --quiet mostraría las
    # variables ya interpoladas, incluida la clave si existe en .env.
    return subprocess.run(["docker", "compose", *args], cwd=RAIZ, env=ENTORNO, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)


def ultima_linea(texto):
    lineas = [l for l in texto.strip().splitlines() if l.strip()]
    return lineas[-1][:160] if lineas else "(sin salida)"


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except OSError as e:
        return None, type(e).__name__


def stk1():
    r = compose("config", "--quiet")
    return r.returncode == 0, "docker compose config --quiet sin errores" if r.returncode == 0 else ultima_linea(r.stderr)


def stk2():
    r = compose("up", "-d", "--build", "--wait")
    return r.returncode == 0, "up --build --wait termino" if r.returncode == 0 else ultima_linea(r.stderr)


def stk3():
    r = compose("ps", "--format", "json")
    if r.returncode != 0:
        return False, ultima_linea(r.stderr)
    texto = r.stdout.strip()
    filas = json.loads(texto) if texto.startswith("[") else [json.loads(l) for l in texto.splitlines() if l]
    estados = {f["Service"]: f.get("Health") or f.get("State") for f in filas}
    ok = set(estados) >= {"api", "interfaz"} and all(v == "healthy" for v in estados.values())
    return ok, ", ".join(f"{s}={v}" for s, v in sorted(estados.items())) or "sin contenedores"


def stk4():
    estado, cuerpo = get(f"{API}/salud")
    ok = estado == 200 and '"estado":"ok"' in cuerpo and '"modo":"simulado"' in cuerpo
    return ok, f"{estado} {cuerpo[:120]}"


def stk5():
    estado_i, cuerpo_i = get(f"{INTERFAZ}/salud")
    estado_a, cuerpo_a = get(f"{INTERFAZ}/api/casos/CAS-1043")
    ok = (estado_i == 200 and '"api":"http://api:8000"' in cuerpo_i
          and estado_a == 200 and '"numero":"CAS-1043"' in cuerpo_a)
    return ok, f"/salud {estado_i} {cuerpo_i[:60]} | /api/casos/CAS-1043 {estado_a}"


def stk6():
    fallidos = []
    with httpx2.Client(base_url=API, timeout=60) as cliente:
        for caso in CASOS:
            ok, estado, _ = ejecutar_caso(cliente, caso)
            if not ok:
                fallidos.append(f"{caso['id']}({estado})")
    cumplidos = len(CASOS) - len(fallidos)
    detalle = f"{cumplidos} de {len(CASOS)} casos de casos.py" + (f"; fallan {fallidos}" if fallidos else "")
    return not fallidos, detalle


def stk7():
    r = compose("down", "--remove-orphans")
    contenedores = subprocess.run(
        ["docker", "ps", "-a", "-q", "--filter", f"label=com.docker.compose.project={PROYECTO}"],
        capture_output=True, text=True).stdout.split()
    redes = subprocess.run(
        ["docker", "network", "ls", "-q", "--filter", f"label=com.docker.compose.project={PROYECTO}"],
        capture_output=True, text=True).stdout.split()
    ok = r.returncode == 0 and not contenedores and not redes
    return ok, (f"{len(contenedores)} contenedores y {len(redes)} redes restantes "
                "(los volumenes con nombre se conservan a proposito)")


def main():
    comprobaciones = [
        ("STK-1", "configuracion de compose valida", stk1),
        ("STK-2", "up --build --wait", stk2),
        ("STK-3", "servicios healthy", stk3),
        ("STK-4", "GET /salud de la API en modo simulado", stk4),
        ("STK-5", "la interfaz llega a la API por /api", stk5),
        ("STK-6", "la tabla casos.py pasa contra la API", stk6),
    ]
    cumplidas = 0
    try:
        for ident, descripcion, funcion in comprobaciones:
            try:
                ok, evidencia = funcion()
            except Exception as e:  # una comprobación rota no debe impedir el down final
                ok, evidencia = False, f"{type(e).__name__}: {str(e)[:120]}"
            cumplidas += ok
            print(f"{'PASA ' if ok else 'FALLA'} {ident} {descripcion} -> {evidencia}", flush=True)
            if ident == "STK-2" and not ok:
                print("      (sin stack en marcha: se omiten las comprobaciones siguientes)")
                break
    finally:
        ok, evidencia = stk7()
        cumplidas += ok
        print(f"{'PASA ' if ok else 'FALLA'} STK-7 down sin restos -> {evidencia}")
    total = len(comprobaciones) + 1
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return 0 if cumplidas == total else 1


if __name__ == "__main__":
    sys.exit(main())
