"""Casos sacados de bugs reales de proyectos públicos. El repo guarda la receta; el código se descarga a evals/externos/ (fuera de git).

caso.json          origen: {"repo", "base", "composer": [dependencias de desarrollo, además de phpunit]}
oculto/arreglo.json  {"commit", "pruebas": [archivos de prueba del arreglo], "correr": [rutas de phpunit]}

Qué debe fallar antes del arreglo y pasar después no se supone: se mide al descargar, con el PHP de este equipo. Así una prueba
que no funciona en Windows queda fuera sola."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import aislamiento

EVALS = pathlib.Path(__file__).resolve().parent
DESCARGAS = pathlib.Path(os.environ.get("EVALS_EXTERNOS", EVALS / "externos"))
PREFERIR = os.environ.get("EVALS_COMPOSER", "--prefer-dist").split()
AJENO = ("vendor", "composer.lock", ".phpunit.cache", ".phpunit.result.cache", "node_modules")


def carpeta(nombre):
    return DESCARGAS / nombre


def listo(nombre):
    return (carpeta(nombre) / "listo.json").is_file()


def _corre(orden, cwd, minutos=30, **entorno):
    r = subprocess.run(orden, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=minutos * 60,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **entorno})
    if r.returncode:
        # Composer termina sus errores repitiendo toda la ayuda del comando: se quita, y se junta el mensaje.
        util = [l.strip() for l in (r.stderr + "\n" + r.stdout).splitlines() if l.strip() and not re.match(r"\s*\w+ \[--", l)]
        raise RuntimeError(f"{pathlib.Path(orden[0]).stem} {orden[1]}: {' / '.join(util)[-900:]}")
    return r.stdout


def _composer():
    """En Windows composer es un .bat, que subprocess no encuentra por su nombre corto."""
    return shutil.which("composer") or "composer"


def phpunit(trabajo, rutas, aislar=True):
    """{prueba: pasó} de las rutas pedidas. Una prueba omitida no aparece."""
    out = {}
    trabajo = pathlib.Path(trabajo).resolve()
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t).resolve()
        for n, ruta in enumerate(rutas):
            xml = t / f"{n}.xml"
            orden = ["php", "-d", "memory_limit=1G", "vendor/phpunit/phpunit/phpunit", "--log-junit", str(xml), ruta]
            if aislar:
                orden = aislamiento.para_calificar(orden, [], [t, trabajo])
            try:
                subprocess.run(orden, cwd=trabajo, capture_output=True, timeout=300, env=aislamiento.sin_secretos(os.environ))
                raiz = ET.parse(xml).getroot()
            except (subprocess.TimeoutExpired, OSError, ET.ParseError):
                continue
            for c in raiz.iter("testcase"):
                if c.find("skipped") is None:
                    clase = c.get("class", "").split("\\")[-1]
                    out[f"{clase}::{c.get('name')}"] = c.find("failure") is None and c.find("error") is None
    return out


def poner_pruebas(nombre, trabajo):
    """Encima de lo que haya dejado el modelo: las pruebas del arreglo y la configuración original de phpunit."""
    shutil.copytree(carpeta(nombre) / "oculto" / "pruebas", trabajo, dirs_exist_ok=True)
    for f in ("phpunit.xml", "phpunit.xml.dist"):
        original, suyo = carpeta(nombre) / "base" / f, pathlib.Path(trabajo) / f
        if original.is_file():
            shutil.copyfile(original, suyo)
        elif suyo.is_file():
            suyo.unlink()


def esperado(nombre):
    return json.loads((carpeta(nombre) / "oculto" / "esperado.json").read_text(encoding="utf-8"))


def _recortar(base, pide):
    """Deja solo las dependencias de desarrollo que usan las pruebas: cada corrida copia vendor completo.
    Con composer.lock conserva las versiones del proyecto y devuelve True; sin él se resuelven hoy (quedan en listo.json)."""
    m = json.loads((base / "composer.json").read_text(encoding="utf-8"))
    dev = m.get("require-dev", {})
    m["require-dev"] = {p: dev.get(p, "*") for p in pide if p not in m.get("require", {})}
    (base / "composer.json").write_text(json.dumps(m, indent=4, ensure_ascii=False), encoding="utf-8")
    ruta = base / "composer.lock"
    if not ruta.is_file():
        return False
    lock = json.loads(ruta.read_text(encoding="utf-8"))
    todos, quedan, cola = {p["name"]: p for p in lock["packages-dev"]}, set(), list(m["require-dev"])
    while cola:
        if (n := cola.pop()) in todos and n not in quedan:
            quedan.add(n)
            cola += todos[n].get("require", {})
    if not set(m["require-dev"]) <= quedan | {p["name"] for p in lock["packages"]}:
        ruta.unlink()
        return False
    lock["packages-dev"] = [p for p in lock["packages-dev"] if p["name"] in quedan]
    lock["aliases"], lock["stability-flags"] = [], {}
    ruta.write_text(json.dumps(lock, indent=4, ensure_ascii=False), encoding="utf-8")
    return True


def traer(caso, avisar=print):
    nombre, o = caso["nombre"], caso["origen"]
    arreglo = json.loads((caso["dir"] / "oculto" / "arreglo.json").read_text(encoding="utf-8"))
    destino = carpeta(nombre)
    if destino.exists():
        borrar(destino)
    base, oculto = destino / "base", destino / "oculto"
    base.mkdir(parents=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        g = ["git", "-C", t, "-c", "core.autocrlf=false", "-c", "core.longpaths=true"]
        avisar(f"{nombre}: descargando {o['repo']}")
        _corre([*g, "init", "-q"], None)
        _corre([*g, "fetch", "-q", "--depth", "1", f"https://github.com/{o['repo']}", o["base"], arreglo["commit"]], None)
        _corre([*g, f"--work-tree={base}", "checkout", "-q", o["base"], "--", "."], None)
        cambio = [l.split("\t") for l in _corre([*g, "diff", "--name-status", "--no-renames", o["base"], arreglo["commit"]], None).splitlines()]
        for carpeta_, archivos in (("pruebas", arreglo["pruebas"]),
                                   ("solucion", [r for e, r in cambio if e != "D" and not r.startswith("tests/")])):
            (oculto / carpeta_).mkdir(parents=True)
            _corre([*g, f"--work-tree={oculto / carpeta_}", "checkout", "-q", arreglo["commit"], "--", *archivos], None)
    avisar(f"{nombre}: instalando dependencias")
    manifiesto = (base / "composer.json").read_bytes()
    m = json.loads(manifiesto)
    # Sin historial, Composer no sabe qué versión es y bajaría copias publicadas del propio proyecto, quizá ya corregidas.
    version = next(iter(m.get("extra", {}).get("branch-alias", {}).values()), None)
    fijas = _recortar(base, ["phpunit/phpunit", *o.get("composer", [])])
    # Sin scripts ni plugins: es código ajeno, y para correr phpunit no hacen falta.
    comunes = ["--no-interaction", "--no-scripts", "--no-plugins", "--no-progress", *PREFERIR]
    entorno = {"COMPOSER_ROOT_VERSION": version} if version else {}
    if fijas:
        try:  # las versiones viejas ponen tope a PHP
            _corre([_composer(), "install", "--ignore-platform-req=php", *comunes], base, **entorno)
        except RuntimeError as e:
            avisar(f"{nombre}: no se pudieron instalar las versiones originales; uso actuales. Motivo: {e}")
            (base / "composer.lock").unlink()
            if (base / "vendor").exists():
                borrar(base / "vendor")
            fijas = False
    if not fijas:
        _corre([_composer(), "update", *comunes], base, **entorno)
    (base / "composer.json").write_bytes(manifiesto)

    avisar(f"{nombre}: midiendo qué falla antes del arreglo y pasa después")
    medidas = []
    for con_arreglo in (False, True):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            w = pathlib.Path(t) / "trabajo"
            shutil.copytree(base, w, symlinks=True)
            if con_arreglo:
                shutil.copytree(oculto / "solucion", w, dirs_exist_ok=True)
            poner_pruebas(nombre, w)
            medidas.append(phpunit(w, arreglo["correr"], aislar=False))
    antes, despues = medidas
    r = {"arregla": sorted(k for k, v in despues.items() if v and not antes.get(k)),
         "conserva": sorted(k for k, v in despues.items() if v and antes.get(k))}
    if not r["arregla"] or not r["conserva"]:
        raise RuntimeError(f"{nombre}: no sirve en este equipo (pruebas antes {len(antes)}, después {len(despues)}, "
                           f"las distingue {len(r['arregla'])})")
    (oculto / "esperado.json").write_text(json.dumps(r, ensure_ascii=False, indent=0), encoding="utf-8")
    versiones = json.loads((base / "composer.lock").read_text(encoding="utf-8"))
    paquetes = sorted(f"{p['name']} {p['version']}" for k in ("packages", "packages-dev") for p in versiones[k])
    (destino / "listo.json").write_text(json.dumps({"base": o["base"], "esperado": hashlib.sha256(json.dumps(r).encode()).hexdigest()[:12],
                                                    "paquetes": paquetes}, indent=1), encoding="utf-8")
    avisar(f"{nombre}: listo · {len(r['arregla'])} pruebas del arreglo, {len(r['conserva'])} que deben seguir pasando")


def borrar(ruta):
    """Borra también los archivos de solo lectura, que en Windows detienen a rmtree."""
    def forzar(f, p, _):
        os.chmod(p, 0o700)
        f(p)
    if sys.version_info >= (3, 12):
        shutil.rmtree(ruta, onexc=forzar)
    else:
        shutil.rmtree(ruta, onerror=forzar)
