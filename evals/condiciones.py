"""Qué tiene que ser igual para que dos corridas, dos brazos o dos tandas se puedan comparar.

P3: lo que difiere entre los brazos de un experimento, además de lo que se quiere comparar.
P5: lo que se congela al empezar una tanda, para detectar si cambió a la mitad o al repetirla."""
import hashlib
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys

import aislamiento
import externos

EVALS = pathlib.Path(__file__).resolve().parent
NOMBRES = {"herramienta": "herramienta", "modelo": "modelo", "effort": "effort", "skills": "skills", "agentes": "agentes",
           "instrucciones": "instrucciones globales", "encargo": "cómo se le pide", "escribe": "puede escribir", "subagentes": "subagentes",
           "permisos": "modo de permisos", "aislamiento": "aislamiento", "tope": "tope de gasto", "capa": "archivos que recibe"}


def huella(*rutas):
    h = hashlib.sha256()
    for ruta in rutas:
        ruta = pathlib.Path(ruta)
        if not ruta.exists():
            continue
        for f in sorted(p for p in ([ruta] if ruta.is_file() else ruta.rglob("*")) if p.is_file()):
            if "__pycache__" not in f.parts:
                h.update(f.relative_to(ruta.parent).as_posix().encode() + b"\0")
                h.update(f.read_bytes().replace(b"\r\n", b"\n") + b"\0")  # igual en Linux y en Windows
    return h.hexdigest()[:12]


def huella_calificador(caso):
    """Lo que decide el puntaje de un caso. Los mutantes y la solución no entran: solo sirven para `validar`."""
    d = EVALS / "casos" / caso
    return huella(EVALS / "calificadores.py", *sorted(p for p in (d / "oculto").glob("*.*") if p.is_file()), externos.carpeta(d.name) / "oculto" / "esperado.json")


def version(programa, *args):
    ruta = shutil.which(programa)
    if not ruta:
        return None
    try:
        r = subprocess.run([ruta, *(args or ["--version"])], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (r.stdout.strip() or r.stderr.strip()).splitlines()[0] if r.returncode == 0 and (r.stdout + r.stderr).strip() else None


def casa_codex():
    """Una casa de Codex solo para evaluar, sin AGENTS.md ni configuración personal, si existe. Se crea una vez:
    CODEX_HOME=~/.codex-evals codex login"""
    propia = pathlib.Path(os.environ.get("EVALS_CODEX_HOME", pathlib.Path.home() / ".codex-evals"))
    return propia if propia.is_dir() else pathlib.Path(os.environ.get("CODEX_HOME", pathlib.Path.home() / ".codex"))


def instrucciones_codex():
    """Codex carga siempre el AGENTS.md de su casa: ni --ignore-user-config lo evita. Con aislamiento se tapa."""
    agentes = casa_codex() / "AGENTS.md"
    return "ninguna" if aislamiento.nivel() == "sistema" or not agentes.is_file() else f"AGENTS.md {huella(agentes)}"


def de_brazo(exp, brazo, modo):
    """Condiciones de un brazo en los mismos términos, sea de Claude o de Codex."""
    codex = brazo.get("motor") == "codex"
    perfil = brazo.get("efectivo") or {}
    sin = lambda x: ", ".join(x) if x else "ninguna"
    return {
        "herramienta": "Codex" if codex else "Claude Code",
        "modelo": perfil.get("modelo") or brazo.get("modelo"),
        "effort": perfil.get("effort") or brazo.get("effort") or "predeterminado",
        "skills": sin(brazo.get("skills")), "agentes": sin(brazo.get("agentes")),
        "instrucciones": instrucciones_codex() if codex else f"CLAUDE.md ({brazo['claude_md']})" + (" + una línea" if brazo.get("claude_md_agrega") else "") if brazo.get("claude_md") else "ninguna",
        "encargo": brazo.get("prompt", "{encargo}"),
        "escribe": "no" if codex or exp.get("solo_lectura") else "sí",
        "subagentes": "no" if codex or brazo.get("sin_subagentes") else "sí",
        "permisos": "sandbox de solo lectura" if codex else brazo.get("modo", modo),
        "aislamiento": aislamiento.nivel(),
        "tope": "solo tiempo" if codex else f"{exp['tope_usd_corrida']} USD y tiempo",
        "capa": f"los del caso y {brazo['capa']}" if brazo.get("capa") else "los del caso",
    }


# Codex no tiene equivalente, o la diferencia viene de la herramienta misma: compararlas es comparar sistemas completos.
PROPIAS_DE_LA_HERRAMIENTA = {"permisos", "tope"}


def diferencias(condiciones, varia):
    """[(dimensión, {brazo: valor}, 'comparada' | 'de la herramienta' | 'ajena')]"""
    out = []
    for d in NOMBRES:
        valores = {l: c[d] for l, c in condiciones.items()}
        if len(set(valores.values())) > 1:
            otras = len({c["herramienta"] for c in condiciones.values()}) > 1
            clase = "comparada" if d in varia else "de la herramienta" if otras and d in PROPIAS_DE_LA_HERRAMIENTA else "ajena"
            out.append((d, valores, clase))
    return out


def congelar(exp, permisos):
    """Lo que no viaja dentro de la carpeta de la tanda, separado entre lo que afecta a la corrida y a la calificación."""
    casos = [EVALS / "casos" / c for c in exp["casos"]]
    motores = {b.get("motor", "claude") for b in exp["brazos"].values()}
    requiere = {p for d in casos for p in json.loads((d / "caso.json").read_text(encoding="utf-8")).get("requiere", [])}
    ejecucion = {
        "lo que ve el modelo": {d.name: huella(d / "base", d / "capas", d / "cambio", d / "encargo.md", d / "caso.json", externos.carpeta(d.name) / "listo.json") for d in casos},
        "arnés": huella(EVALS / "evaluar.py", EVALS / "externos.py", EVALS / "aislamiento.py", EVALS / "condiciones.py"),
        "permisos": hashlib.sha256(json.dumps(permisos, sort_keys=True).encode()).hexdigest()[:12],
        "guard-bash": huella(EVALS.parent / "global" / "hooks" / "guard-bash.py"),
        "aislamiento": aislamiento.nivel(), "sistema": platform.platform(), "python": platform.python_version(),
        "git": version("git"), **{p: version(p) for p in sorted(requiere)},
        **{f"{m} CLI": version(m) for m in sorted(motores)},
    }
    if "codex" in motores:
        ejecucion["instrucciones de Codex"] = instrucciones_codex()
        ejecucion["perfil efectivo de Codex"] = {
            l: hashlib.sha256(json.dumps(b["efectivo"], sort_keys=True).encode()).hexdigest()[:12]
            for l, b in exp["brazos"].items() if b.get("motor") == "codex"}
    return {"ejecucion": ejecucion, "calificacion": calificacion(exp)}


def calificacion(exp):
    return {"calificador": {c: huella_calificador(c) for c in exp["casos"]}, "trayectoria": huella(EVALS / "trayectoria.py")}


def cambios(antes, ahora, prefijo=""):
    out = []
    for k in [*antes, *(k for k in ahora if k not in antes)]:
        a, b = antes.get(k), ahora.get(k)
        if isinstance(a, dict) and isinstance(b, dict):
            out += cambios(a, b, f"{prefijo}{k}: ")
        elif a != b:
            out.append(f"{prefijo}{k} ({a} -> {b})")
    return out
