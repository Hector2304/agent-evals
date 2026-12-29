#!/usr/bin/env python3
"""Revisión de seguridad completa con Codex, sin pasar por Claude. Es el respaldo de /pre-entrega: para cuando la sesión de
Claude se pausa o no está disponible. Lánzalo tú, desde una terminal.

  py -3 -I revisar-con-codex.py RUTA --produccion "PHP 7.4 con PostgreSQL" --atacante "alumno con sesión"
        Prueba: dice qué se enviaría a OpenAI y no envía nada.
  ... --aplicar            lo envía, y una segunda sesión intenta refutar los hallazgos
  ... --base main          revisa solo los cambios contra esa rama
  ... --carpeta modulos    revisa solo esa carpeta; lo demás va como contexto
  ... --excluir ARCHIVO    no lo envía (repetible; una carpeta termina en /)
  ... --sin-secretos-reales  ya revisé los avisos: no son secretos reales

Envía el último commit, no lo que está sin guardar ni lo que git ignora. Copia el código a una carpeta temporal y la borra al
terminar. El informe queda en ~/revisiones-codex/, fuera del repo revisado.
"""
import argparse
import datetime
import io
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib

REPO = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "lib"))
import encargo_codex  # noqa: E402

# Nunca salen, estén o no en git: por nombre
SECRETOS = re.compile(r"(^|/)(\.env(\..+)?|.*\.(pem|key|p12|pfx|kdbx)|id_(rsa|ed25519|ecdsa)|\.pgpass|\.netrc|auth\.json|credentials(\.json)?)$", re.I)
EJEMPLO = re.compile(r"\.(example|ejemplo|sample|dist)$", re.I)
# Por contenido: se avisa y se detiene; decide el usuario
SOSPECHA = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_\w{30,}|\bsk-[\w-]{20,}"
                      r"|(?:pass(?:word|wd)?|contrase\w+|clave|secret|token|api_?key)['\"\]]*\s*(?:=>|=|:)\s*['\"][^'\"\s$]{6,}['\"]"
                      # valor de respaldo: getenv('CLAVE') ?: '...', env('CLAVE', '...')
                      r"|(?:pass|clave|secret|token|key).*\?[:?]\s*['\"][^'\"\s$]{6,}['\"]"
                      r"|env\(\s*['\"]\w*(?:pass|clave|secret|token|key)\w*['\"]\s*,\s*['\"][^'\"\s$]{6,}['\"]", re.I)
DATOS = re.compile(r"\.(sql|dump|bak|csv|xlsx?|zip|gz|tar|7z)$", re.I)
# Librerías de terceros y archivos que no se leen como código: eso lo cubre /auditoria-deps
AJENO = re.compile(r"(^|/)(vendor|node_modules)/|\.(min\.(js|css)|map|png|jpe?g|gif|svg|ico|webp|woff2?|ttf|eot|otf|pdf|mp[34]|phar)$", re.I)


class Alto(Exception):
    pass


def git(ruta, *args, binario=False):
    r = subprocess.run(["git", "-C", str(ruta), "--no-optional-locks", *args], capture_output=True)
    if r.returncode:
        raise Alto(f"git {args[0]}: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout if binario else r.stdout.decode("utf-8", errors="replace").strip()


def excluido(nombre, reglas):
    return any(nombre.startswith(x) if x.endswith("/") else nombre == x for x in (y.replace("\\", "/") for y in reglas))


def extraer(ruta, destino, reglas):
    """Copia el commit actual sin lo que no debe salir. Devuelve (enviados, omitidos, de terceros)."""
    enviados, omitidos, terceros = [], [], []
    with tarfile.open(fileobj=io.BytesIO(git(ruta, "archive", "--format=tar", "HEAD", binario=True))) as tar:
        for m in tar.getmembers():
            if m.isdir():
                continue
            if AJENO.search(m.name):
                terceros.append(m.name)
                continue
            if not m.isfile() or excluido(m.name, reglas) or DATOS.search(m.name) or (SECRETOS.search(m.name) and not EJEMPLO.search(m.name)):
                omitidos.append(m.name)
                continue
            tar.extract(m, destino, filter="data")
            enviados.append(m.name)
    return enviados, omitidos, terceros


def sospechosos(carpeta, nombres):
    out = []
    for n in nombres:
        datos = (carpeta / n).read_bytes()
        if b"\0" in datos[:4096]:
            continue
        for i, linea in enumerate(datos.decode("utf-8", errors="replace").splitlines(), 1):
            if SOSPECHA.search(linea):
                out.append(f"{n}:{i}")  # nunca el valor
    return out


def encargo(a, commit, revisar, omitidos, terceros):
    alcance = (f"Solo los cambios de `cambio.diff` (contra `{a.base}`); el código completo, ya con esos cambios, está en `codigo/`."
               if a.base else "Todo lo que se lista abajo, como código que ya existía. Está en `codigo/`.")
    return "\n\n".join([encargo_codex.contrato(), f"""## Esta revisión
- Repositorio: {a.ruta.name}, commit {commit}.
- Alcance: {alcance}
- Producción: {a.produccion}.
- Atacante: {a.atacante}.
- Escribe las rutas relativas a `codigo/`. Entrega el informe completo en tu respuesta final, en español.""",
        "### Archivos por revisar\n" + "\n".join(f"- {x}" for x in revisar),
        *(["### Existen pero no se te enviaron (dilo en las limitaciones)\n" + "\n".join(f"- {x}" for x in omitidos)] if omitidos else []),
        *([f"Tampoco se enviaron {len(terceros)} archivos de librerías, imágenes o minificados: no están revisados, dilo."] if terceros else [])]) + "\n"


def codex(carpeta, minutos):
    """Una sesión de Codex sobre carpeta/encargo.md. Devuelve la respuesta."""
    respuesta = carpeta / "respuesta.md"
    respuesta.unlink(missing_ok=True)
    try:
        r = subprocess.run([shutil.which("codex"), "exec", "-p", "revisor", "--json", "--ephemeral", "--skip-git-repo-check", "-C", str(carpeta), "-o", str(respuesta),
                            "Lee encargo.md en esta carpeta y haz lo que pide"], stdin=subprocess.DEVNULL, capture_output=True, timeout=minutos * 60)
    except subprocess.TimeoutExpired:
        raise Alto(f"Codex no terminó en {minutos} minutos: NO EJECUTADO. No es «sin hallazgos».")
    salida = (r.stdout + b"\n" + r.stderr).decode("utf-8", errors="replace")
    texto = respuesta.read_text(encoding="utf-8", errors="replace").strip() if respuesta.is_file() else ""
    if r.returncode or not texto:
        raise Alto(f"Codex no entregó respuesta: NO EJECUTADO. No es «sin hallazgos».\n{salida.strip()[-600:]}")
    if not encargo_codex.leyo(r.stdout.decode("utf-8", errors="replace")):
        raise Alto("Codex no abrió ningún archivo: NO EJECUTADO. No es «sin hallazgos». O su entorno bloqueó la lectura (en Windows, "
                   f"revisa `codex sandbox setup`, README) o se negó a revisar. Respondió:\n{texto[:600]}")
    return texto


def revisar(a):
    a.ruta = pathlib.Path(git(a.ruta, "rev-parse", "--show-toplevel"))
    commit = git(a.ruta, "rev-parse", "--short=12", "HEAD")
    a.carpeta = a.carpeta.replace("\\", "/").strip("/") + "/" if a.carpeta else ""
    with tempfile.TemporaryDirectory(prefix="revision-", ignore_cleanup_errors=True) as t:
        t = pathlib.Path(t).resolve()
        enviados, omitidos, terceros = extraer(a.ruta, t / "codigo", a.excluir)
        lista = enviados
        if a.base:
            if a.base.startswith("-"):
                raise Alto(f"rama no válida: {a.base}")
            nombres = git(a.ruta, "-c", "core.quotePath=false", "diff", "--name-only", "--diff-filter=d", f"{a.base}...HEAD").splitlines()
            lista = [x for x in enviados if x in set(nombres)]
            # Solo de archivos que sí salen: el diff no debe traer lo que se omitió
            diff = git(a.ruta, "diff", "--no-ext-diff", f"{a.base}...HEAD", "--", *(f":(top,literal){x}" for x in lista), binario=True) if lista else b""
            (t / "cambio.diff").write_bytes(diff)
        lista = [x for x in lista if x.startswith(a.carpeta)]
        if not lista:
            raise Alto("no hay archivos que revisar con esas opciones")
        avisos = sospechosos(t / "codigo", enviados) + (["cambio.diff (líneas quitadas): " + str(n) for n, l in enumerate(
            (t / "cambio.diff").read_text(encoding="utf-8", errors="replace").splitlines(), 1) if l.startswith("-") and SOSPECHA.search(l)] if a.base else [])
        kb = sum((t / "codigo" / x).stat().st_size for x in enviados) // 1024
        print(f"Repositorio: {a.ruta} · commit {commit}")
        print(f"Se envían a OpenAI {len(enviados)} archivos ({kb} KB); se revisan {len(lista)}.")
        pesos = {}
        for x in enviados:
            k = "/".join(x.split("/")[:-1][:2]) or "(raíz)"
            n, b = pesos.get(k, (0, 0))
            pesos[k] = n + 1, b + (t / "codigo" / x).stat().st_size
        for k, (n, b) in sorted(pesos.items(), key=lambda x: -x[1][1])[:8]:
            print(f"  {b // 1024:>6} KB  {n:>4} archivos  {k}")
        if kb > 600:
            print("AVISO: es mucho para una sola sesión. Quita librerías con --excluir CARPETA/ o revisa por partes con --carpeta.")
        if terceros:
            print(f"Fuera por ser librerías, imágenes o minificados: {len(terceros)}. Para dependencias, /auditoria-deps.")
        if git(a.ruta, "status", "--porcelain"):
            print("AVISO: hay cambios sin guardar en un commit; no se revisan.")
        if omitidos:
            print("No se envían: " + ", ".join(omitidos[:15]) + (f" y {len(omitidos) - 15} más" if len(omitidos) > 15 else ""))
        if avisos:
            print("\nParecen secretos escritos en el código (no muestro el valor):\n" + "\n".join(f"  {x}" for x in avisos[:30])
                  + (f"\n  y {len(avisos) - 30} más" if len(avisos) > 30 else ""))
            if not a.sin_secretos_reales:
                raise Alto("Si alguno es real, usa --excluir con ese archivo. Si ninguno lo es, repite con --sin-secretos-reales.")
        texto = encargo(a, commit, lista, omitidos, terceros)
        (t / "encargo.md").write_text(texto, encoding="utf-8")
        if not a.aplicar:
            print("\nEsto es solo la prueba: no se envió nada. Con --aplicar se envía. Si el código no es tuyo, confirma antes que tienes permiso.")
            return None
        if not shutil.which("codex"):
            raise Alto("no encuentro `codex`. Instálalo e inicia sesión (README, sección Codex).")
        casa = pathlib.Path(os.environ.get("CODEX_HOME", pathlib.Path.home() / ".codex"))
        if not (casa / "revisor.config.toml").is_file():
            raise Alto("falta el perfil `revisor` en Codex: corre el instalador de claude-config.")
        modelo = tomllib.loads((casa / "revisor.config.toml").read_text(encoding="utf-8")).get("model", "modelo sin fijar")
        a.salida.mkdir(parents=True, exist_ok=True)
        salida = pathlib.Path(tempfile.mkdtemp(prefix=f"{a.ruta.name}-{datetime.datetime.now():%Y%m%d-%H%M%S}-", dir=a.salida))
        print("\nRevisando con Codex; puede tardar varios minutos…", flush=True)
        informe = codex(t, a.minutos)
        cabeza = f"> Revisado solo con Codex ({modelo}), commit {commit}. Ningún otro modelo lo confirmó.\n\n"
        (salida / "informe.md").write_text(cabeza + informe + "\n", encoding="utf-8")
        print(f"Informe: {salida / 'informe.md'}")
        print("Una sesión nueva intenta refutar los hallazgos…", flush=True)
        (t / "encargo.md").write_text(encargo_codex.refutacion() + "\n\nEl código está en `codigo/`; no leas fuera de esta carpeta. "
                                      f"Producción: {a.produccion}. Atacante: {a.atacante}. Responde en español, un veredicto por hallazgo "
                                      "confirmado o plausible de este informe:\n\n<informe>\n" + informe + "\n</informe>\n", encoding="utf-8")
        try:
            contra = codex(t, a.minutos)
        except Alto as e:
            raise Alto(f"El informe está completo, pero la segunda sesión falló: hallazgos SIN VERIFICAR.\n{e}")
        (salida / "refutacion.md").write_text(f"> Segunda sesión de Codex ({modelo}). Es la misma familia: no equivale a otra opinión.\n\n" + contra + "\n", encoding="utf-8")
        print(f"Verificación: {salida / 'refutacion.md'}")
        return salida


def main(argv=None):
    for f in (sys.stdout, sys.stderr):
        if hasattr(f, "reconfigure"):
            f.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ruta", type=pathlib.Path)
    p.add_argument("--produccion", required=True)
    p.add_argument("--atacante", required=True)
    p.add_argument("--base")
    p.add_argument("--carpeta")
    p.add_argument("--excluir", action="append", default=[])
    p.add_argument("--sin-secretos-reales", action="store_true")
    p.add_argument("--minutos", type=int, default=30)
    p.add_argument("--salida", type=pathlib.Path, default=pathlib.Path.home() / "revisiones-codex")
    p.add_argument("--aplicar", action="store_true")
    try:
        revisar(p.parse_args(argv))
    except Alto as e:
        print(f"\nALTO: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
