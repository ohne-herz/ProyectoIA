"""Busca secretos en el repositorio y, opcionalmente, en una imagen de Docker (Bloque 38).

Uso:  python buscar_secretos.py [imagen]     por ejemplo: asistente-contact-center-api:0.3.0

Nunca lee .env ni imprime un valor encontrado: solo el archivo, la línea y el tipo de hallazgo.
Código de salida 0 solo si todas las comprobaciones aplicables pasan.
"""
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
NOMBRE_SECRETO = re.compile(r"(KEY|SECRET|TOKEN|PASSWORD)", re.I)
PATRONES = {
    "clave de Google (AIza...)": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    # NOMBRE_KEY=valor / NOMBRE_SECRET: "valor" con un valor literal (no os.getenv(...) ni ${...}).
    "asignacion KEY/SECRET/TOKEN": re.compile(
        r"""\b([A-Z][A-Z0-9_]*(?:KEY|SECRET|TOKEN)[A-Z0-9_]*)\s*[=:]\s*["']?([A-Za-z0-9_\-./+]{8,})["']?\s*(?:$|[#,;])""",
        re.M),
    "firma sig=": re.compile(r"[?&]sig=[A-Za-z0-9%+/=]{10,}"),
}
MAX_BYTES = 2_000_000
# Valores públicos con nombre de secreto. Se exceptúan solo si el valor tiene la forma esperada.
# GPG_KEY: la imagen oficial python:*-slim la define con la huella de la clave PGP pública del
# release manager de Python (verifica el tarball al construir la imagen). No es un secreto.
PUBLICAS = {"GPG_KEY": re.compile(r"[0-9A-F]{40}")}


def ejecutar(*args):
    return subprocess.run(args, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def es_publica(nombre, valor):
    patron = PUBLICAS.get(nombre)
    return bool(patron and patron.fullmatch(valor.strip()))


def hallazgos_en_texto(texto):
    """[(numero_linea, tipo)] de cada posible secreto. No devuelve el valor."""
    encontrados = []
    for tipo, patron in PATRONES.items():
        for m in patron.finditer(texto):
            if patron.groups >= 2 and es_publica(m.group(1), m.group(2)):
                continue
            encontrados.append((texto.count("\n", 0, m.start()) + 1, tipo))
    return encontrados


def archivos_del_repositorio():
    """Archivos versionados o que se versionarían (respeta .gitignore, así nunca abre .env)."""
    r = ejecutar("git", "ls-files", "--cached", "--others", "--exclude-standard")
    return [RAIZ / linea for linea in r.stdout.splitlines() if linea.strip()]


def sec1():
    revisados, hallazgos = 0, []
    for ruta in archivos_del_repositorio():
        if ruta.name == ".env" or not ruta.is_file() or ruta.stat().st_size > MAX_BYTES:
            continue
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binario
        revisados += 1
        hallazgos += [f"{ruta.relative_to(RAIZ).as_posix()}:{n} ({tipo})" for n, tipo in hallazgos_en_texto(texto)]
    if hallazgos:
        return False, "posibles secretos en " + "; ".join(hallazgos[:10])
    return True, f"{revisados} archivos de texto revisados, sin claves AIza, asignaciones ni firmas sig="


def sec2():
    r = ejecutar("git", "check-ignore", "-v", ".env")
    if r.returncode == 0:
        return True, f".env ignorado por {r.stdout.strip().split(chr(9))[0]}"
    return False, ".env no esta en .gitignore"


def sec3():
    seguido = ejecutar("git", "ls-files", "--error-unmatch", ".env").returncode == 0
    historial = ejecutar("git", "log", "--all", "--oneline", "--", ".env").stdout.strip()
    if seguido or historial:
        return False, ".env esta versionado" if seguido else ".env aparece en el historial de git"
    return True, ".env no esta en el indice ni en el historial de git"


def sec4():
    ruta = RAIZ / ".env.example"
    if not ruta.exists():
        return False, "falta .env.example"
    con_valor = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", linea)
        if m and NOMBRE_SECRETO.search(m.group(1)) and m.group(2).strip().strip("\"'"):
            con_valor.append(m.group(1))
    if con_valor:
        return False, f"variables secretas con valor: {con_valor}"
    return True, "las variables secretas de .env.example estan vacias"


def sec5(imagen):
    inspeccion = ejecutar("docker", "image", "inspect", imagen, "--format", "{{range .Config.Env}}{{println .}}{{end}}")
    if inspeccion.returncode != 0:
        return False, f"no se pudo inspeccionar la imagen {imagen}: {inspeccion.stderr.strip()[:120]}"
    problemas = []
    for var in inspeccion.stdout.splitlines():
        nombre, _, valor = var.partition("=")
        if NOMBRE_SECRETO.search(nombre) and valor.strip() and not es_publica(nombre, valor):
            problemas.append(f"ENV {nombre} con valor")
    historia = ejecutar("docker", "history", "--no-trunc", "--format", "{{.CreatedBy}}", imagen)
    if historia.returncode != 0:
        return False, f"docker history fallo: {historia.stderr.strip()[:120]}"
    problemas += [f"history ({tipo})" for _, tipo in hallazgos_en_texto(historia.stdout)]
    if re.search(r"COPY[^\n]*\.env(?![\w.])", historia.stdout):
        problemas.append("una capa copia .env")
    capas = len(historia.stdout.splitlines())
    if problemas:
        return False, "; ".join(problemas)
    return True, f"{imagen}: Config.Env sin secretos y {capas} capas de history sin claves ni .env"


def main(argv):
    imagen = argv[1] if len(argv) > 1 else None
    comprobaciones = [
        ("SEC-1", "archivos del repositorio sin secretos", sec1),
        ("SEC-2", ".env ignorado por git", sec2),
        ("SEC-3", ".env no versionado", sec3),
        ("SEC-4", ".env.example sin valores secretos", sec4),
    ]
    if imagen:
        comprobaciones.append(("SEC-5", f"la imagen {imagen} no guarda secretos", lambda: sec5(imagen)))
    cumplidas = 0
    for ident, descripcion, funcion in comprobaciones:
        ok, evidencia = funcion()
        cumplidas += ok
        print(f"{'PASA ' if ok else 'FALLA'} {ident} {descripcion} -> {evidencia}")
    if not imagen:
        print("N/A   SEC-5 imagen sin secretos -> no se indico imagen (uso: python buscar_secretos.py <imagen>)")
    print(f"\n{cumplidas} de {len(comprobaciones)} comprobaciones cumplidas")
    return 0 if cumplidas == len(comprobaciones) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
