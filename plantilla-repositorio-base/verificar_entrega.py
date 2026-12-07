"""Verifica la entrega del Bloque 38: composición, README, variables y secretos.

Uso:  python verificar_entrega.py

ENT-6 (verificación cruzada) se lee de docs/verificacion_cruzada.md: "Estado: NO APLICA"
la informa como N/A y la descuenta del total, sin contarla como cumplida.
Código de salida 0 solo si todas las comprobaciones aplicables pasan.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
README = RAIZ / "README.md"
SECCIONES = ["## Requisitos", "## Configuración", "## Cómo arrancar", "## Cómo comprobar que funciona",
             "## Cómo detener", "## Problemas frecuentes"]
PUERTOS = (8000, 8080)
NO_APLICA = "N/A"
EXTENSIONES = (".py", ".md", ".json", ".jsonl", ".yaml", ".yml", ".txt", ".html", ".png", ".drawio")


def leer_readme():
    return README.read_text(encoding="utf-8") if README.exists() else ""


def ent1():
    # --no-interpolate: valida la estructura sin sustituir variables (no toca la clave de .env).
    r = subprocess.run(["docker", "compose", "config", "--no-interpolate", "--format", "json"], cwd=RAIZ,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return False, f"docker compose config fallo: {r.stderr.strip()[:120]}"
    servicios = json.loads(r.stdout).get("services", {})
    imagenes = {n: s.get("image", "") for n, s in servicios.items()}
    sin_version = [n for n, img in imagenes.items() if ":" not in img or img.endswith(":latest")]
    con_depends = [n for n, s in servicios.items() if s.get("depends_on")]
    ok = len(servicios) >= 2 and not sin_version and con_depends
    return ok, (f"{len(servicios)} servicios {imagenes}; depends_on en {con_depends}"
                + (f"; sin version fija: {sin_version}" if sin_version else ""))


def ent2():
    lineas = {l.strip() for l in leer_readme().splitlines()}
    faltan = [s for s in SECCIONES if s not in lineas]
    return not faltan, f"faltan {faltan}" if faltan else f"las {len(SECCIONES)} secciones estan"


def variables_env_example():
    texto = (RAIZ / ".env.example").read_text(encoding="utf-8")
    return list(dict.fromkeys(re.findall(r"^#?\s*([A-Z][A-Z0-9_]+)=", texto, re.M)))


def ent3():
    readme = leer_readme()
    variables = variables_env_example()
    sin_explicar = [v for v in variables if not re.search(rf"`{v}`", readme)]
    return not sin_explicar, (f"sin explicar: {sin_explicar}" if sin_explicar
                              else f"{len(variables)} variables explicadas: {', '.join(variables)}")


def archivos_citados(readme):
    """Rutas entre comillas invertidas en el texto (no en bloques de código)."""
    sin_bloques = re.sub(r"```.*?```", "", readme, flags=re.S)
    citados = []
    for token in re.findall(r"`([^`\s]+)`", sin_bloques):
        if any(c in token for c in "*:<>{}$=") or token.startswith(("/", "-", "http")):
            continue
        if token.endswith("/") or token.lower().endswith(EXTENSIONES):
            citados.append(token)
    return list(dict.fromkeys(citados))


def ent4():
    citados = archivos_citados(leer_readme())
    faltan = [c for c in citados if not (RAIZ / c).exists()]
    return not faltan, f"no existen: {faltan}" if faltan else f"{len(citados)} rutas citadas existen"


def ent5():
    readme = leer_readme()
    faltan = [p for p in PUERTOS if f"127.0.0.1:{p}" not in readme]
    return not faltan, (f"sin documentar: {faltan}" if faltan
                        else "documentados " + ", ".join(f"127.0.0.1:{p}" for p in PUERTOS))


def evaluar_verificacion_cruzada(texto):
    """Regla de ENT-6. Devuelve NO_APLICA, True (realizada) o False."""
    estado = re.search(r"^\s*Estado:\s*(.+?)\s*$", texto or "", re.M | re.I)
    if not estado:
        return False
    valor = estado.group(1).upper()
    if valor == "NO APLICA":
        return NO_APLICA
    return valor == "REALIZADA"


def ent6():
    ruta = RAIZ / "docs" / "verificacion_cruzada.md"
    if not ruta.exists():
        return False, "falta docs/verificacion_cruzada.md"
    resultado = evaluar_verificacion_cruzada(ruta.read_text(encoding="utf-8"))
    if resultado == NO_APLICA:
        return NO_APLICA, "docs/verificacion_cruzada.md: Estado: NO APLICA (indicacion docente)"
    return resultado, "Estado: REALIZADA" if resultado else "sin linea 'Estado: REALIZADA' ni 'Estado: NO APLICA'"


def imagen_api():
    r = subprocess.run(["docker", "compose", "config", "--no-interpolate", "--images"], cwd=RAIZ,
                       capture_output=True, text=True)
    for imagen in r.stdout.split():
        if "-api:" in imagen and subprocess.run(["docker", "image", "inspect", imagen],
                                                capture_output=True).returncode == 0:
            return imagen
    return None


def ent7():
    imagen = imagen_api()
    r = subprocess.run([sys.executable, "buscar_secretos.py", *([imagen] if imagen else [])], cwd=RAIZ,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    resumen = [l for l in r.stdout.splitlines() if "comprobaciones cumplidas" in l]
    detalle = (resumen[-1] if resumen else "sin resumen") + (f" (imagen {imagen})" if imagen else " (sin imagen)")
    return r.returncode == 0, f"buscar_secretos.py: {detalle}"


def main():
    comprobaciones = [
        ("ENT-1", "composicion con 2+ servicios, sin latest y con depends_on", ent1),
        ("ENT-2", "README con las seis secciones", ent2),
        ("ENT-3", "cada variable de .env.example explicada en el README", ent3),
        ("ENT-4", "los archivos citados en el README existen", ent4),
        ("ENT-5", "puertos documentados como 127.0.0.1:PUERTO", ent5),
        ("ENT-6", "verificacion cruzada", ent6),
        ("ENT-7", "buscar_secretos.py pasa", ent7),
    ]
    cumplidas = aplicables = 0
    for ident, descripcion, funcion in comprobaciones:
        try:
            ok, evidencia = funcion()
        except Exception as e:
            ok, evidencia = False, f"{type(e).__name__}: {str(e)[:120]}"
        if ok == NO_APLICA:
            print(f"N/A   {ident} {descripcion} -> {evidencia}")
            continue
        aplicables += 1
        cumplidas += bool(ok)
        print(f"{'PASA ' if ok else 'FALLA'} {ident} {descripcion} -> {evidencia}")
    no_aplican = len(comprobaciones) - aplicables
    print(f"\n{cumplidas} de {aplicables} comprobaciones cumplidas"
          + (f" ({no_aplican} no aplica)" if no_aplican else ""))
    return 0 if cumplidas == aplicables else 1


if __name__ == "__main__":
    sys.exit(main())
