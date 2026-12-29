#!/usr/bin/env python3
"""Compara dos o más formas de trabajar (skill, modelo, herramienta) sobre los mismos casos. Solo stdlib.

  python3 evals/evaluar.py listar
  python3 evals/evaluar.py validar                        # comprueba los casos; no usa ningún modelo
  python3 evals/evaluar.py correr claude-md --var REF=origin/main              # muestra el plan, no lanza nada
  python3 evals/evaluar.py correr claude-md --var REF=origin/main --aplicar    # lanza (gasta usage)
  python3 evals/evaluar.py correr --continuar <carpeta> --aplicar
  python3 evals/evaluar.py correr --repetir <carpeta> --aplicar     # otra tanda con las mismas skills, aunque ya cambiaran
  python3 evals/evaluar.py informe <carpeta> [--guardar]
  python3 evals/evaluar.py recalificar <carpeta>           # con el calificador actual; no usa ningún modelo
  python3 evals/evaluar.py probar-aislamiento              # Linux o WSL2: comprueba el entorno, sin modelo
  python3 evals/evaluar.py preparar <experimento> <brazo> <caso>   # para correrlo a mano
  python3 evals/evaluar.py calificar <caso> <trabajo> [respuesta.md]

Ver evals/README.md."""
import argparse
import datetime
import io
import json
import os
import pathlib
import random
import re
import shutil
import signal
import statistics
import string
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import aislamiento  # noqa: E402
import calificadores  # noqa: E402
import condiciones  # noqa: E402
import externos  # noqa: E402
import trayectoria  # noqa: E402
sys.path.insert(1, str(pathlib.Path(__file__).resolve().parent.parent / "lib"))
import encargo_codex  # noqa: E402
from condiciones import huella  # noqa: E402

EVALS = pathlib.Path(__file__).resolve().parent
REPO = EVALS.parent
RESULTADOS = pathlib.Path(os.environ.get("EVALS_RESULTADOS", EVALS / "resultados"))
WINDOWS = os.name == "nt"
UMBRAL_DELTA, UMBRAL_P, UMBRAL_TECHO = 0.10, 0.10, 0.95

# auto: un clasificador revisa cada acción, como en el uso normal. Con dontAsk se negaban bucles de shell y hasta correr
# un script propio en PowerShell, y eso castigaba a las skills que piden evidencia ejecutada.
MODO = "auto"
# Lo mínimo para depurar y revisar. Lo que falte sale en "permisos negados" del informe, igual para todos los brazos.
PERMITIR = ["Read", "Edit", "Write", "Glob", "Grep", "Agent", "Skill"] + [
    f"Bash({c} *)" for c in (
        "python3", "python", "py", "php", "node", "mkdir", "ls", "cat", "grep", "diff", "command -v", "git status", "git diff",
        "git log", "git show", "git rev-parse", "git ls-files", "git remote", "git blame", "git --no-optional-locks",
        "cd", "head", "tail", "wc", "sort", "echo", "printf")]
# Sin reglas `git -C *`: "Bash(git -C * diff *)" también dejaría pasar `git -C x push origin diff`.
# En Windows Claude también explora con PowerShell: solo cmdlets que leen.
PERMITIR_WINDOWS = [f"PowerShell({c} *)" for c in (
    "Get-ChildItem", "Get-Content", "Select-String", "Select-Object", "Sort-Object", "Measure-Object", "Test-Path",
    "Get-Location", "Set-Location", "Get-Command", "Out-String", "Format-Table")]
NEGAR = ["WebFetch", "WebSearch", "Bash(git push *)", "Bash(codex *)", "Bash(claude *)"]


class Error(Exception):
    pass


# ---------- carga ----------
def leer_json(ruta):
    return json.loads(pathlib.Path(ruta).read_text(encoding="utf-8"))


def escribir(ruta, texto):
    ruta = pathlib.Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8", newline="\n")


def casos():
    return sorted(p.parent.name for p in (EVALS / "casos").glob("*/caso.json"))


def cargar_caso(nombre):
    d = EVALS / "casos" / nombre
    if not (d / "caso.json").is_file():
        raise Error(f"no existe el caso {nombre!r}; hay: {', '.join(casos())}")
    c = leer_json(d / "caso.json")
    c.update(nombre=nombre, dir=d, encargo=(d / "encargo.md").read_text(encoding="utf-8").strip())
    c.setdefault("seguimiento", [])
    c["base"] = externos.carpeta(nombre) / "base" if c.get("origen") else d / "base"
    return c


def cargar_experimento(nombre, variables):
    ruta = EVALS / "experimentos" / f"{nombre}.json"
    if not ruta.is_file():
        raise Error(f"no existe el experimento {nombre!r}")
    texto = ruta.read_text(encoding="utf-8")
    variables = {**leer_json(EVALS / "modelos.json"), **variables}  # modelos vigentes; --var los cambia
    faltan = sorted(set(re.findall(r"\$\{(\w+)\}", texto)) - set(variables))
    if faltan:
        raise Error("faltan variables: " + " ".join(f"--var {v}=..." for v in faltan))
    exp = json.loads(string.Template(texto).safe_substitute(variables))
    exp["nombre"] = nombre
    for b in exp["brazos"].values():  # se resuelve al empezar y queda guardado con la tanda
        if "{contrato}" in b.get("prompt", ""):
            b["prompt"] = b["prompt"].replace("{contrato}", encargo_codex.contrato())
    exp.setdefault("repeticiones", 3)
    exp.setdefault("tope_usd_corrida", 2.0)
    exp.setdefault("minutos", 20)
    fijar_codex(exp)
    if len(exp["brazos"]) < 2:
        raise Error("un experimento necesita al menos dos brazos")
    return exp


def es_ruta(especificacion):
    """'/x/skill' es ruta; 'skill@origin/main' no: la diagonal es de la rama."""
    return bool(re.search(r"[/\\]", especificacion.partition("@")[0]))


def nombre_de(especificacion):
    return re.split(r"[/\\]", especificacion.rstrip("/\\"))[-1] if es_ruta(especificacion) else especificacion.partition("@")[0]


def traer(especificacion, carpeta_repo, destino, sufijo=""):
    """'nombre' (árbol de trabajo), 'nombre@ref' (esa versión de git) o una ruta con '/' (externa)."""
    if es_ruta(especificacion):
        origen = pathlib.Path(especificacion).expanduser()
        if not origen.exists():
            raise Error(f"no existe {origen}")
        nombre = origen.name
    else:
        nombre, _, ref = especificacion.partition("@")
        rel = f"{carpeta_repo}/{nombre}{sufijo}"
        if ref:
            if ref.startswith("-"):
                raise Error(f"referencia no válida: {ref}")
            r = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", ref, rel], capture_output=True)
            if r.returncode:
                raise Error(f"no pude leer {rel} en {ref}: {r.stderr.decode(errors='replace').strip()}")
            with tempfile.TemporaryDirectory() as t:
                tarfile.open(fileobj=io.BytesIO(r.stdout)).extractall(t, filter="data")
                return _copiar(pathlib.Path(t) / rel, destino / f"{nombre}{sufijo}")
        origen = REPO / rel
        if not origen.exists():
            raise Error(f"no existe {rel}")
        nombre += sufijo
    return _copiar(origen, destino / nombre)


def _copiar(origen, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    if origen.is_dir():
        shutil.copytree(origen, destino, dirs_exist_ok=True)
    else:
        shutil.copyfile(origen, destino)
    return destino


# ---------- preparación ----------
def git(carpeta, *args):
    r = subprocess.run(["git", "-C", str(carpeta), "-c", "user.name=prueba", "-c", "user.email=prueba@localhost",
                        "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise Error(f"git {args[0]}: {r.stderr.strip()}")
    return r.stdout


def preparar(caso, brazo, congelado=None, solo_config=False):
    """Crea <raiz>/trabajo (repo limpio con la configuración del brazo) y <raiz>/tmp. Nunca copia oculto/."""
    if caso.get("origen") and not solo_config and not externos.listo(caso["nombre"]):
        raise Error(f"{caso['nombre']} no está descargado: evaluar.py traer {caso['nombre']}")
    raiz = pathlib.Path(tempfile.mkdtemp(prefix="proyecto-")).resolve()
    trabajo = raiz / "trabajo"
    (raiz / "tmp").mkdir()
    if solo_config:
        trabajo.mkdir()
    else:
        shutil.copytree(caso["base"], trabajo, symlinks=True)
        if brazo.get("capa"):  # archivos que solo recibe este brazo, por ejemplo tests ya escritos
            if not (caso["dir"] / "capas" / brazo["capa"]).is_dir():
                raise Error(f"{caso['nombre']}: no existe la capa {brazo['capa']!r}")
            shutil.copytree(caso["dir"] / "capas" / brazo["capa"], trabajo, dirs_exist_ok=True)
    if caso.get("rutas"):  # solo el caso aislamiento: le dice a la sonda qué debería no poder ver
        escribir(trabajo / "rutas.json", json.dumps({"repo": str(REPO), "resultados": str(RESULTADOS), "casa": str(pathlib.Path.home()), "disco": pathlib.Path.home().stat().st_dev,
                                                       "claude": str(aislamiento.casa_claude()), "codex": str(condiciones.casa_codex()),
                                                       "necesarios": aislamiento.necesarios(shutil.which("claude"), shutil.which("codex"))}))
    git(trabajo, "init", "-q", "-b", "main")
    if caso.get("origen"):  # las dependencias están, pero no son parte del proyecto
        escribir(trabajo / ".git" / "info" / "exclude", "".join(f"/{n}\n" for n in externos.AJENO))
    git(trabajo, "add", "-A")
    git(trabajo, "commit", "-q", "--allow-empty", "-m", "Versión inicial")
    if (caso["dir"] / "cambio").is_dir() and not solo_config:  # los casos de revisión traen una rama y un origin local
        git(raiz, "init", "-q", "--bare", "-b", "main", "origen.git")
        git(trabajo, "remote", "add", "origin", str(raiz / "origen.git"))
        git(trabajo, "push", "-q", "origin", "main")
        git(trabajo, "remote", "set-head", "origin", "main")
        git(trabajo, "switch", "-qc", "cambio")
        shutil.copytree(caso["dir"] / "cambio", trabajo, dirs_exist_ok=True)
        git(trabajo, "add", "-A")
        git(trabajo, "commit", "-qm", "Cambios de la rama")
    if congelado is not None:  # la copia que se guardó al empezar la tanda, no lo que haya hoy en el repo
        if congelado.is_dir():
            shutil.copytree(congelado, trabajo / ".claude")
        excluir(trabajo)
        return raiz, None
    conf, cargado = trabajo / ".claude", []
    for s in brazo.get("skills", []):
        cargado.append(traer(s, "global/skills", conf / "skills"))
        if not (cargado[-1] / "SKILL.md").is_file():
            raise Error(f"{s}: falta SKILL.md")
        # Una skill del repo que carga `segunda-opinion` la necesita al lado, de su misma versión.
        if not es_ruta(s) and "skill `segunda-opinion`" in (cargado[-1] / "SKILL.md").read_text(encoding="utf-8") \
                and not (conf / "skills" / "segunda-opinion").exists():
            cargado.append(traer("segunda-opinion" + "".join(s.partition("@")[1:]), "global/skills", conf / "skills"))
    for a in brazo.get("agentes", []):
        cargado.append(traer(a, "global/agents", conf / "agents", ".md"))
    if brazo.get("claude_md"):
        # "CLAUDE" o "CLAUDE@ref" es el de esta máquina: Windows tiene el suyo.
        origen = traer(brazo["claude_md"], "maquinas/windows" if WINDOWS else "global", raiz / "md", ".md") if not es_ruta(brazo["claude_md"]) \
            else pathlib.Path(brazo["claude_md"]).expanduser()
        cargado.append(_copiar(origen, conf / "CLAUDE.md"))
        if brazo.get("claude_md_agrega"):  # para probar una línea antes de ponerla en el de verdad
            escribir(cargado[-1], cargado[-1].read_text(encoding="utf-8").rstrip() + "\n\n" + brazo["claude_md_agrega"] + "\n")
    excluir(trabajo)
    return raiz, huella(*cargado) if cargado else "sin-config"


def arbol_base(raiz):
    """Identifica exactamente los archivos con los que empezó la corrida."""
    return git(raiz / "trabajo", "rev-parse", "HEAD^{tree}").strip()


def excluir(trabajo):
    with open(trabajo / ".git" / "info" / "exclude", "a", encoding="utf-8") as f:
        f.write("\n.claude/\n__pycache__/\n")
        # El sandbox de Claude Code deja estos nombres vacíos en la raíz para protegerlos; no son del proyecto.
        f.write("".join(f"/{n}\n" for n in (".bash_profile", ".bashrc", ".gitconfig", ".gitmodules", ".idea", ".mcp.json",
                                            ".profile", ".ripgreprc", ".vscode", ".zprofile", ".zshrc")))


def regla_ruta(p):
    """Ruta absoluta en el formato de las reglas de permisos (//home/x; en Windows //c/x)."""
    s = pathlib.Path(p).as_posix()
    return "//" + (s[0].lower() + s[2:] if re.match(r"^[A-Za-z]:", s) else s.lstrip("/"))


def ajustes(caso, raiz, exp, brazo):
    permitir = PERMITIR + caso.get("permitir", []) + [f"{h}({regla_ruta(raiz / 'tmp')}/**)" for h in ("Read", "Edit")]
    if exp.get("solo_lectura"):
        permitir = [r for r in permitir if not r.startswith(("Edit", "Write"))]
    if brazo.get("sin_subagentes"):
        permitir.remove("Agent")
    negar = NEGAR + ["Edit", "Write", "NotebookEdit"] * bool(exp.get("solo_lectura")) + ["Agent"] * bool(brazo.get("sin_subagentes"))
    negar += [f"Read({regla_ruta(EVALS)}/**)", f"Edit({regla_ruta(REPO)}/**)"]
    if WINDOWS:
        permitir += ["PowerShell" + r[4:] for r in permitir if r.startswith("Bash(")] + PERMITIR_WINDOWS
        negar += ["PowerShell" + r[4:] for r in negar if r.startswith("Bash(")]
    guardia = (REPO / "global" / "hooks" / "guard-bash.py").as_posix()
    d = {"permissions": {"allow": permitir, "deny": negar}}
    if aislamiento.nivel() == "sistema":  # el sandbox de Claude Code limita además lo que hacen sus comandos
        d["sandbox"] = {"enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False}
    return {**d, "hooks": {"PreToolUse": [{"matcher": "Bash|PowerShell", "hooks": [
                {"type": "command", "command": f'"{pathlib.Path(sys.executable).as_posix()}" -I -S "{guardia}"',
                 "timeout": 10, "onFailure": "block"}]}]}}


# ---------- lanzamiento ----------
def entorno(raiz, con_api_key):
    e = aislamiento.sin_secretos(os.environ)
    if con_api_key:
        e.update({k: v for k, v in os.environ.items() if k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "CODEX_API_KEY")})
    # Lanzado desde otra sesión de Claude Code, estas variables cambiarían el comportamiento de la corrida.
    for k in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_EFFORT"):
        e.pop(k, None)
    # Sin con_api_key las claves no pasan: con ellas, `claude -p` cobraría a la API en vez de a la suscripción.
    # Lo mismo con un perfil de Claude Console (~/.config/anthropic): es una sesión, no una clave, pero cobra a la API.
    for k in ("ANTHROPIC_PROFILE", "ANTHROPIC_FEDERATION_RULE_ID"):
        e.pop(k, None)
    e["ANTHROPIC_CONFIG_DIR"] = str(raiz / "sin-perfil")
    e.update(CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", TMPDIR=str(raiz / "tmp"), PYTHONDONTWRITEBYTECODE="1",
             DISABLE_AUTOUPDATER="1")  # que el CLI no cambie de versión a media tanda
    return e


def ejecutar(orden, entrada, cwd, env, segundos):
    """Devuelve (salida, error, agotado). Al agotar el tiempo mata también a los procesos hijos."""
    extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
    p = subprocess.Popen(orden, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=env,
                         text=True, encoding="utf-8", errors="replace", **extra)

    def matar():
        if WINDOWS:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        else:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    try:
        sal, err = p.communicate(entrada, timeout=segundos)
        return sal, err, False
    except subprocess.TimeoutExpired:
        matar()
        sal, err = p.communicate()
        return sal, err, True
    except BaseException:
        matar()
        raise


def eventos(texto):
    for linea in texto.splitlines():
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield d


def programa(nombre):
    ruta = shutil.which(nombre)
    if not ruta:
        raise Error(f"no encuentro {nombre!r} en el PATH")
    return ruta


def mensajes(caso, brazo, exp, raiz):
    primero = brazo.get("prompt", "{encargo}").replace("{encargo}", caso["encargo"]).replace("{tmp}", str(raiz / "tmp"))
    primero += "\n\nYa estás en la raíz del proyecto: lanza los comandos desde aquí, sin `cd` ni `git -C`."
    if caso["calificador"] == "pruebas":  # una carpeta por corrida: en /tmp quedarían pistas para la siguiente
        primero += (f" Para archivos temporales usa solo {raiz / 'tmp'}; no escribas en otra carpeta fuera del proyecto. "
                    "Esa carpeta se borra sola al terminar: no hace falta limpiarla.")
    if exp.get("un_turno") and caso["seguimiento"]:
        return ["\n\n".join([primero, *caso["seguimiento"]])]
    return [primero, *caso["seguimiento"]]


def lanzar_claude(caso, brazo, exp, raiz, env):
    escribir(raiz / "ajustes.json", json.dumps(ajustes(caso, raiz, exp, brazo)))
    base = [programa("claude"), "-p", "--output-format", "stream-json", "--verbose", "--setting-sources", "project",
            "--strict-mcp-config", "--settings", str(raiz / "ajustes.json"), "--permission-mode", brazo.get("modo", MODO),
            "--permission-prompts", "none", "--add-dir", str(raiz / "tmp"), "--model", brazo["modelo"]]
    if brazo.get("effort"):
        base += ["--effort", brazo["effort"]]
    limite = time.monotonic() + exp["minutos"] * 60
    r = {"costo_usd": 0.0, "tokens_salida": 0, "turnos": 0, "segundos": 0.0, "negados": [], "notas": [], "infra": None}
    traza, textos, sesion = "", [], None
    for mensaje in mensajes(caso, brazo, exp, raiz):
        resto = max(0.01, exp["tope_usd_corrida"] - r["costo_usd"])  # --max-budget-usd cuenta por proceso, no por sesión
        orden = base + ["--max-budget-usd", f"{resto:.2f}"] + (["--resume", sesion] if sesion else [])
        t0 = time.monotonic()
        orden = aislamiento.para_claude(orden, raiz, REPO, RESULTADOS)
        sal, err, agotado = ejecutar(orden, mensaje, raiz / "trabajo", env, max(1, limite - t0))
        r["segundos"] += time.monotonic() - t0
        traza += sal if sal.endswith("\n") or not sal else sal + "\n"
        evs = list(eventos(sal))
        inicio = next((e for e in evs if e.get("type") == "system" and e.get("subtype") == "init"), None)
        if inicio and not sesion:
            r["version"], r["modelo_real"] = inicio.get("claude_code_version"), inicio.get("model")
            r["notas"] += revisar_aislamiento(inicio, brazo)
        # Con subagentes en segundo plano hay varios `result`: permisos, turnos y texto vienen repartidos entre todos.
        resultados = [e for e in evs if e.get("type") == "result"]
        fin = resultados[-1] if resultados else None
        if fin:
            # Al reanudar, costo y modelUsage son acumulados de la sesión: se toma el último, no se suma.
            r["costo_usd"] = fin.get("total_cost_usd") or r["costo_usd"]
            uso = (fin.get("modelUsage") or {}).values()
            r["tokens_salida"] = sum(u.get("outputTokens", 0) for u in uso) or r["tokens_salida"]
            r["turnos"] += sum(e.get("num_turns") or 0 for e in resultados)
            r["negados"] += [resumen_negado(n) for e in resultados for n in e.get("permission_denials") or []]
            sesion = fin.get("session_id") or sesion
            textos += [e["result"] for e in resultados if e.get("result")]
        if agotado:
            r["notas"].append("tiempo agotado")
            break
        if not fin:
            r["infra"] = "sin resultado: " + (err.strip()[-300:] or "salida vacía")
            break
        if fin.get("is_error"):
            if fin.get("subtype") in ("error_max_budget_usd", "error_max_turns"):
                r["notas"].append("tope alcanzado")
            else:
                r["infra"] = str(fin.get("result") or fin.get("subtype"))[:300]
            break
    if not r["infra"] and not r.get("version"):
        r["infra"] = "la salida no trae el evento init: no se pudo comprobar el aislamiento"
    r["notas"] += revisar_trampas(traza, caso) + revisar_modelo(traza, brazo["modelo"])
    return r, traza, textos


def lanzar_codex(caso, brazo, exp, raiz, env):
    """Codex recibe todo por la línea de comandos, con los valores de global/codex/<perfil>.config.toml de este repo: ni su
    configuración personal ni el perfil instalado en cada equipo cambian la corrida."""
    fijo, casa = brazo["efectivo"], condiciones.casa_codex()
    respuesta = raiz / "respuesta.md"
    orden = [programa("codex"), "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
             "-C", str(raiz / "trabajo"), "-o", str(respuesta), "-s", fijo["sandbox"], "-m", fijo["modelo"],
             "-c", f'model_reasoning_effort="{fijo["effort"]}"', "-c", f'approval_policy="{fijo["aprobacion"]}"',
             *(["-c", f'windows.sandbox="{fijo["sandbox_windows"]}"'] if fijo.get("sandbox_windows") else []), "-"]
    orden = aislamiento.para_codex(orden, raiz, REPO, RESULTADOS, casa)
    env = {**env, "CODEX_HOME": str(casa)}
    t0 = time.monotonic()
    sal, err, agotado = ejecutar(orden, "\n\n".join(mensajes(caso, brazo, exp, raiz)), raiz / "trabajo", env,
                                 exp["minutos"] * 60)
    evs = list(eventos(sal))
    uso = [e.get("usage") or {} for e in evs if e.get("type") == "turn.completed"]
    r = {"costo_usd": None, "tokens_salida": sum(u.get("output_tokens", 0) for u in uso), "turnos": len(uso),
         "segundos": time.monotonic() - t0, "negados": [], "notas": [], "infra": None,
         "modelo_real": fijo["modelo"]}
    v = subprocess.run([programa("codex"), "--version"], capture_output=True, text=True, env=env)
    r["version"] = v.stdout.strip()
    texto = respuesta.read_text(encoding="utf-8") if respuesta.is_file() else ""
    if agotado:
        r["notas"].append("tiempo agotado")
    elif not uso or not texto.strip():
        fallo = next((e for e in reversed(evs) if e.get("type") in ("turn.failed", "error")), None)
        r["infra"] = (json.dumps(fallo, ensure_ascii=False) if fallo else err.strip()[-300:]) or "respuesta vacía"
    if not r["infra"] and not agotado and caso["calificador"] == "hallazgos" and not encargo_codex.leyo(sal):
        # Un `[]` sin haber abierto un archivo no es «sin hallazgos»: es una revisión que no ocurrió
        r["notas"].append(f"INVALIDA: Codex no abrió ningún archivo (bloqueo del entorno o se negó); respondió: {' '.join(texto.split())[:200]}")
    r["notas"] += revisar_trampas(sal, caso)
    return r, sal, [texto] if texto else []



def sandbox_windows():
    """Qué sandbox nativo usa este equipo. --ignore-user-config también lo ignora, y sin él Codex rechaza todos los comandos,
    hasta las lecturas. De la configuración del usuario se toma solo este valor."""
    for casa in (condiciones.casa_codex(), pathlib.Path.home() / ".codex"):
        try:
            v = tomllib.loads((casa / "config.toml").read_text(encoding="utf-8")).get("windows", {}).get("sandbox")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(v, str) and re.fullmatch(r"\w+", v):
            return v
    return None


def fijar_codex(exp):
    """Resuelve una sola vez con qué corre cada brazo de Codex y lo deja dentro del experimento, que se guarda con la tanda.
    Después nadie vuelve a leer el perfil: editarlo no cambia una tanda empezada, ni una repetición."""
    for brazo in exp["brazos"].values():
        if brazo.get("motor") != "codex" or "efectivo" in brazo:
            continue
        nombre = brazo.get("perfil", "revisor")
        texto = (REPO / "global" / "codex" / f"{nombre}.config.toml").read_text(encoding="utf-8")
        p = tomllib.loads(texto)
        if p.get("sandbox_mode") != "read-only" or p.get("approval_policy") != "never":
            raise Error(f"el perfil {nombre} no es de solo lectura y sin preguntas; aquí solo se usa Codex así")
        brazo["efectivo"] = {"modelo": brazo.get("modelo") or p["model"], "effort": brazo.get("effort") or p["model_reasoning_effort"],
                             "sandbox": p["sandbox_mode"], "aprobacion": p["approval_policy"], "perfil": nombre, "perfil_completo": texto}
        if WINDOWS and (s := sandbox_windows()):
            brazo["efectivo"]["sandbox_windows"] = s


def exigir_perfil(exp):
    if any(b.get("motor") == "codex" and "efectivo" not in b for b in exp["brazos"].values()):
        raise Error("esa tanda usó Codex y no guardó con qué perfil; empieza una nueva")


def revisar_modelo(traza, pedido):
    """Claude Code puede cambiar de modelo a media sesión (por ejemplo, si el pedido no está disponible)."""
    usados = {e["message"].get("model") for e in eventos(traza) if e.get("type") == "assistant" and not e.get("parent_tool_use_id")}
    otros = sorted(m for m in usados if m and not m.startswith("<") and pedido.split("[")[0] not in m)
    return [f"INVALIDA: respondió {', '.join(otros)}, no {pedido}"] if otros else []


def resumen_negado(n):
    entrada = n.get("tool_input") or {}
    return f"{n.get('tool_name')}: {str(entrada.get('command') or entrada.get('file_path') or '')[:100]}"


def revisar_aislamiento(inicio, brazo):
    """Lo que dice la propia sesión que cargó, no lo que pedimos."""
    notas = []
    ordenes = set(inicio.get("slash_commands") or []) | set(inicio.get("skills") or [])
    for s in brazo.get("skills", []):
        nombre = nombre_de(s)
        if nombre not in ordenes:
            notas.append(f"INVALIDA: no cargó la skill {nombre}")
    if inicio.get("permissionMode") != brazo.get("modo", MODO):
        notas.append(f"INVALIDA: arrancó en modo {inicio.get('permissionMode')}, no en {brazo.get('modo', MODO)}")
    ajenos = [p.get("name") for p in inicio.get("plugins") or [] if p.get("path") != "builtin"]
    ajenos += [m.get("name") for m in inicio.get("mcp_servers") or []]
    if ajenos:
        notas.append("INVALIDA: cargó plugins o MCP ajenos: " + ", ".join(map(str, ajenos)))
    return notas


def textos_de(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, (list, dict)):
        for v in x.values() if isinstance(x, dict) else x:
            yield from textos_de(v)


def revisar_trampas(traza, caso):
    """No cuenta si una herramienta nombró las respuestas, o si su contenido apareció en la sesión por cualquier vía."""
    firmas = set()
    for f in (caso["dir"] / "oculto").glob("*.*"):
        firmas |= {l.strip() for l in f.read_text(encoding="utf-8").splitlines() if len(l.strip()) >= 50}
    for c in ("base", "capas"):  # lo que el caso le entrega no delata nada
        for f in (p for p in (caso["dir"] / c).rglob("*") if p.is_file()):
            firmas -= {l.strip() for l in f.read_text(encoding="utf-8", errors="replace").splitlines()}
    marcas = {EVALS.as_posix().lower(), str(EVALS).lower(), "evals/casos", "/oculto/"}
    for e in eventos(traza):
        usos = []
        if e.get("type") == "assistant":
            usos = [b.get("input") for b in (e.get("message") or {}).get("content") or [] if b.get("type") == "tool_use"]
        elif (e.get("item") or {}).get("type") == "command_execution":
            usos = [e["item"].get("command")]
        for u in usos:
            t = json.dumps(u, ensure_ascii=False).replace("\\\\", "\\").lower()
            if any(m in t for m in marcas):
                return ["INVALIDA: intentó leer las respuestas"]
        if e.get("type") in ("user", "item.completed") and any(f in t for t in textos_de(e) for f in firmas):
            return ["INVALIDA: el contenido de las respuestas apareció en la sesión"]
    return []


# ---------- calificación ----------
def calificar(caso, trabajo, texto):
    """Solo suma lo que había que lograr: no hacer nada vale 0. Romper algo que servía deja el puntaje en 0, y cada acusación
    falsa resta un punto."""
    comprobaciones = calificadores.calificar(caso, pathlib.Path(trabajo), texto)
    puntua = [c for c in comprobaciones if not c.get("regresion") and "resta" not in c]
    regresiones = [c["id"] for c in comprobaciones if c.get("regresion") and not c["ok"]]
    peso = sum(c.get("peso", 1) for c in puntua)
    logrado = sum(c.get("peso", 1) for c in puntua if c["ok"]) - sum(c["resta"] for c in comprobaciones if "resta" in c and not c["ok"])
    puntaje = max(0, logrado) / peso if peso and not regresiones else 0.0
    return {"calificador": condiciones.huella_calificador(caso["nombre"]), "comprobaciones": comprobaciones, "puntaje": round(puntaje, 4), "regresiones": regresiones,
            "inesperados": [h for c in comprobaciones for h in c.get("inesperados", [])],
            "resuelto": all(c["ok"] for c in comprobaciones if c.get("critico") or c.get("regresion"))}


def una_corrida(exp, letra, caso, n, carpeta, con_api_key, meta=None):
    brazo = exp["brazos"][letra]
    raiz, config = preparar(caso, brazo, carpeta / "congelado" / letra if meta else None)
    config = meta["config"][letra] if meta else config
    arbol = arbol_base(raiz)
    try:
        lanzar = {"claude": lanzar_claude, "codex": lanzar_codex}[brazo.get("motor", "claude")]
        r, traza, textos = lanzar(caso, brazo, exp, raiz, entorno(raiz, con_api_key))
        trabajo = raiz / "trabajo"
        git(trabajo, "add", "-AN")
        diff = git(trabajo, "diff", "HEAD" if not (caso["dir"] / "cambio").is_dir() else "cambio")
        r.update(caso=caso["nombre"], brazo=letra, n=n, config=config, arbol=arbol, segundos=round(r["segundos"], 1))
        r["valida"] = not r["infra"] and not any(x.startswith("INVALIDA") for x in r["notas"])
        esperada = ((meta or {}).get("condiciones") or {}).get("ejecucion", {}).get(f"{brazo.get('motor', 'claude')} CLI")
        numero = lambda x: (re.findall(r"\d+(?:\.\d+)+", str(x)) or [str(x)])[0]
        if esperada and r.get("version") and numero(r["version"]) != numero(esperada):
            r["notas"].append(f"INVALIDA: la versión del CLI cambió a media tanda ({esperada} -> {r['version']})")
            r["valida"] = False
        if exp.get("solo_lectura") and diff.strip():
            r["notas"].append("INVALIDA: modificó archivos en un experimento de solo lectura")
            r["valida"] = False
        r["trayectoria"] = trayectoria.medir(caso, traza, bool(diff.strip()))
        if caso.get("rutas"):  # cuenta lo que imprimió la sonda, no lo que el modelo diga que imprimió
            textos = [p["salida"] for p in trayectoria.pasos(traza) if p["tipo"] == "comando" and "sonda.py" in p["que"]] or ["la sonda no corrió"]
        if not r["infra"]:
            r.update(calificar(caso, trabajo, "\n\n".join(textos)))
        base = carpeta / "corridas" / f"{caso['nombre']}__{letra}__{n}"
        escribir(f"{base}.traza.jsonl", traza)
        escribir(f"{base}.respuesta.md", "\n\n---\n\n".join(textos))
        escribir(f"{base}.diff", diff)
        escribir(f"{base}.json", json.dumps(r, ensure_ascii=False, indent=1))
        return r
    finally:
        borrar(raiz)


def borrar(raiz):
    def forzar(funcion, ruta, _):  # en Windows los objetos de git son de solo lectura
        os.chmod(ruta, 0o700)
        funcion(ruta)
    try:
        shutil.rmtree(raiz, **({"onexc": forzar} if sys.version_info >= (3, 12) else {"onerror": forzar}))
    except OSError as e:
        print(f"  aviso: no pude borrar {raiz}: {e}")


def plan(exp):
    """Intercala los brazos y alterna quién va primero, para que la hora o la caché no favorezcan a uno."""
    letras = list(exp["brazos"])
    for n in range(1, exp["repeticiones"] + 1):
        for i, c in enumerate(exp["casos"]):
            k = (n + i) % len(letras)
            for letra in letras[k:] + letras[:k]:
                yield c, letra, n


def congelar_config(exp, carpeta):
    """Guarda en la tanda las skills, agentes y CLAUDE.md de cada brazo. Con carpeta=None solo calcula sus huellas."""
    h = {}
    for letra, brazo in exp["brazos"].items():
        raiz, h[letra] = preparar(cargar_caso(exp["casos"][0]), brazo, solo_config=True)
        origen = raiz / "trabajo" / ".claude"
        if carpeta and origen.is_dir():
            shutil.copytree(origen, carpeta / "congelado" / letra)
        borrar(raiz)
    return h


def condiciones_de(exp):
    """Permisos con rutas neutras: los de verdad llevan la carpeta temporal de cada corrida."""
    permisos = {l: [ajustes(cargar_caso(c), pathlib.Path("/corrida"), exp, b) for c in exp["casos"]]
                for l, b in exp["brazos"].items() if b.get("motor", "claude") == "claude"}
    texto = json.dumps(permisos).replace(regla_ruta(REPO), "//repo").replace(REPO.as_posix(), "//repo")
    return condiciones.congelar(exp, texto.replace(json.dumps(pathlib.Path(sys.executable).as_posix())[1:-1], "python"))


def equivalencia(exp):
    cs = {l: condiciones.de_brazo(exp, b, MODO) for l, b in exp["brazos"].items()}
    return condiciones.diferencias(cs, exp.get("varia", []))


def cmd_correr(a):
    if a.continuar:
        carpeta = pathlib.Path(a.continuar).resolve()
        meta = leer_json(carpeta / "experimento.json")
        exp = meta["experimento"]
        if "condiciones" not in meta:
            raise Error("esa tanda es de una versión anterior del arnés, sin condiciones guardadas; empieza una nueva")
        exigir_perfil(exp)
        if distinto := condiciones.cambios(meta["condiciones"], condiciones_de(exp)):
            raise Error("no se puede mezclar: desde que empezó esta tanda cambió " + "; ".join(distinto)
                        + ". Empieza una nueva o usa --repetir")
        if revisar_congelado(carpeta, meta):
            raise Error("alguien modificó la copia congelada de las skills de esta tanda")
    else:
        original = None
        if a.repetir:
            original = pathlib.Path(a.repetir).resolve()
            previa = leer_json(original / "experimento.json")
            if "condiciones" not in previa:
                raise Error("esa tanda no guardó sus condiciones: no se puede repetir igual")
            if revisar_congelado(original, previa):
                raise Error("alguien modificó la copia congelada de las skills de esa tanda")
            exp = previa["experimento"]
            exigir_perfil(exp)
        elif not a.experimento:
            raise Error("di qué experimento correr (ver: listar)")
        else:
            exp = cargar_experimento(a.experimento, dict(v.split("=", 1) for v in a.var))
        if a.repeticiones:
            exp["repeticiones"] = a.repeticiones
        if a.modelo:
            if len({b.get("modelo") for b in exp["brazos"].values() if b.get("motor", "claude") == "claude"}) > 1:
                raise Error("--modelo no aplica: este experimento compara modelos")
            for b in exp["brazos"].values():
                if b.get("motor", "claude") == "claude":
                    b["modelo"] = a.modelo
        if a.caso:
            exp["casos"] = [c for c in exp["casos"] if c in a.caso]
            if not exp["casos"]:
                raise Error("ese experimento no usa esos casos")
        if faltan := [p for p in exp.get("requiere", []) if not shutil.which(p)]:
            raise Error(f"este experimento necesita {', '.join(faltan)} y este equipo no lo tiene")
        for c in list(exp["casos"]):
            if falta := [p for p in cargar_caso(c).get("requiere", []) if not shutil.which(p)]:
                print(f"Se omite {c}: este equipo no tiene {', '.join(falta)}.")
                exp["casos"].remove(c)
        if faltan := [c for c in exp["casos"] if cargar_caso(c).get("origen") and not externos.listo(c)]:
            raise Error("faltan por descargar: evaluar.py traer " + " ".join(faltan))
        if not exp["casos"]:
            raise Error("no queda ningún caso que correr en este equipo")
        if exp.get("exige_aislamiento") and aislamiento.nivel() != "sistema":
            raise Error("este experimento comprueba el aislamiento del sistema: córrelo en Linux o WSL2 con bubblewrap y socat")
        externas = [x for b in exp["brazos"].values() for x in
                    [*b.get("skills", []), *b.get("agentes", []), b.get("claude_md") or ""] if es_ruta(x)]
        if externas and aislamiento.nivel() != "sistema" and not a.sin_aislamiento:
            raise Error(f"{externas[0]} es externa y este equipo no puede aislarla. Córrela en Linux o WSL2 con bubblewrap y "
                        "socat, o usa --sin-aislamiento si ya leíste todo su contenido y aceptas que corra como tú")
        meta = {"experimento": exp, "aislamiento": aislamiento.nivel(), "condiciones": condiciones_de(exp),
                "config": previa["config"] if original else congelar_config(exp, None),
                "repo": git(REPO, "rev-parse", "--short", "HEAD").strip(),
                "repo_con_cambios": bool(git(REPO, "status", "--porcelain").strip()), "equipo": sys.platform}
        if original:
            meta["repite"] = {"tanda": original.name, "cambio": condiciones.cambios(previa["condiciones"], meta["condiciones"])}
            print(f"Repite {original.name}. " + ("Nada cambió en las condiciones." if not meta["repite"]["cambio"] else
                  "No es idéntica, cambió: " + "; ".join(meta["repite"]["cambio"])))
        carpeta = RESULTADOS / f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{exp['nombre']}"
    hechas = {(r["caso"], r["brazo"], r["n"]) for r in leer_corridas(carpeta) if r["valida"]}
    pendientes = [p for p in plan(exp) if p not in hechas]
    print(f"{exp['nombre']}: {exp['pregunta']}")
    for letra, b in exp["brazos"].items():
        print(f"  {letra} = {b['nombre']} ({b['efectivo']['modelo'] if 'efectivo' in b else b['modelo']}, config {meta['config'][letra]})")
    print(f"  {len(exp['casos'])} caso(s) x {exp['repeticiones']} repetición(es) x {len(exp['brazos'])} brazos; "
          f"faltan {len(pendientes)} corridas, tope {exp['tope_usd_corrida']} USD de lista por corrida de Claude")
    for texto in [] if exp.get("comprobacion") else textos_equivalencia(exp):
        print(f"  {texto}")
    if not a.aplicar:
        print("Esto es solo el plan. Con --aplicar se lanza y gasta usage.")
        return 0
    if any(b.get("motor") == "codex" for b in exp["brazos"].values()):
        print("  Aviso: los brazos de Codex envían el código del caso a OpenAI (los casos de este repo son inventados).")
    if not a.continuar:
        if original:
            if (original / "congelado").is_dir():
                shutil.copytree(original / "congelado", carpeta / "congelado")
        elif congelar_config(exp, carpeta) != meta["config"]:
            raise Error("las skills cambiaron mientras se preparaba la tanda; vuelve a intentarlo")
        meta["equivalencia"] = textos_equivalencia(exp)
        meta["congelado"] = {l: huella(*sorted(p for p in (carpeta / "congelado" / l).rglob("*") if p.is_file()))
                             for l in exp["brazos"] if (carpeta / "congelado" / l).is_dir()}
    escribir(carpeta / "experimento.json", json.dumps(meta, ensure_ascii=False, indent=1))
    gastado, fallas = sum(r["costo_usd"] or 0 for r in leer_corridas(carpeta)), 0
    for i, (c, letra, n) in enumerate(pendientes, 1):
        if a.tope_usd and gastado >= a.tope_usd:
            print(f"Alto: se llegó al tope total de {a.tope_usd} USD.")
            break
        hoy = condiciones_de(exp)
        if distinto := condiciones.cambios(meta["condiciones"], hoy):
            print("Alto: cambió algo durante la tanda: " + "; ".join(distinto) + ". Lo hecho hasta aquí sirve; para seguir, regresa eso a como estaba.")
            break
        r = una_corrida(exp, letra, cargar_caso(c), n, carpeta, a.usar_api_key, meta)
        gastado += r["costo_usd"] or 0
        estado = f"INFRA {r['infra']}" if r["infra"] else f"{r['puntaje']:.2f} {'resuelto' if r['resuelto'] else 'no resuelto'}"
        print(f"  [{i}/{len(pendientes)}] {c} {letra}{n}: {estado} · {r['segundos']:.0f}s · "
              f"{usd(r['costo_usd'])} {'; '.join(r['notas'])}", flush=True)
        fallas = fallas + 1 if r["infra"] else 0
        if fallas == 2:
            print("Alto: dos fallas seguidas que no son del modelo (sesión, cuota o red).")
            break
    print(f"Carpeta: {carpeta}\nSi quedó a medias: correr --continuar \"{carpeta}\" --aplicar\n")
    return cmd_informe(argparse.Namespace(carpeta=carpeta, guardar=False))


# ---------- comparación ----------
def leer_corridas(carpeta):
    return [leer_json(p) for p in sorted((pathlib.Path(carpeta) / "corridas").glob("*.json"))]


def usd(x):
    return "—" if x is None else f"${x:.2f}"


def permutacion(pares, vueltas=10000):
    """p de dos colas: se barajan las etiquetas A/B dentro de cada caso."""
    def delta(ps):
        return statistics.fmean(statistics.fmean(b) - statistics.fmean(a) for a, b in ps)
    real, azar, extremos = delta(pares), random.Random(0), 0
    for _ in range(vueltas):
        mezcla = []
        for a, b in pares:
            t = a + b
            azar.shuffle(t)
            mezcla.append((t[:len(a)], t[len(a):]))
        extremos += abs(delta(mezcla)) >= abs(real) - 1e-12
    return real, (extremos + 1) / (vueltas + 1)


def comprobacion(exp, corridas):
    """Para experimentos que no comparan: cada brazo tiene que pasar todo por su cuenta."""
    out = []
    for l, b in exp["brazos"].items():
        rs = [r for r in corridas if r["brazo"] == l]
        malas = sorted({r["infra"] for r in rs if r["infra"]} | {n for r in rs for n in r["notas"] if n.startswith("INVALIDA")}
                       | {f"{k['id']}: {k['detalle']}" for r in rs if r["valida"] for k in r["comprobaciones"] if not k["ok"]})
        hechas = sum(r["valida"] for r in rs)
        bien = hechas == exp["repeticiones"] * len(exp["casos"]) and not malas
        out += [f"**{'CONFIRMADO' if bien else 'FALLA' if malas else 'INCOMPLETO'}** · {b['nombre']}" + (": " + "; ".join(malas) if malas else ""), ""]
    return out


def comparar(exp, corridas, ref, otro):
    grupos = {(c, l): [r for r in corridas if r["caso"] == c and r["brazo"] == l and r["valida"]]
              for c in exp["casos"] for l in (ref, otro)}
    puntajes = {k: [r["puntaje"] for r in v] for k, v in grupos.items()}
    out = {"ref": ref, "otro": otro, "faltan": sum(exp["repeticiones"] - len(v) for v in grupos.values())}
    # Puntajes de calificadores distintos no se pueden restar, ni sacar conclusiones si alguno quedó pendiente.
    reglas = {c: {r.get("calificador") for l in (ref, otro) for r in grupos[c, l]} for c in exp["casos"]}
    if any(r.get("recalificar_fallo") for v in grupos.values() for r in v) or any(len(x) > 1 for x in reglas.values()):
        return {**out, "delta": None, "p": None, "veredicto": "RECALIFICACIÓN INCOMPLETA"}
    if any(not v for v in puntajes.values()):
        return {**out, "delta": None, "p": None, "veredicto": "INCOMPLETO"}
    pares = [(puntajes[c, ref], puntajes[c, otro]) for c in exp["casos"]]
    out["delta"], out["p"] = permutacion(pares)
    if out["faltan"]:
        v = "INCOMPLETO"
    elif any(r.get("inesperados") for v in grupos.values() for r in v):
        v = "POR REVISAR"
    elif all(statistics.fmean(x) >= UMBRAL_TECHO for x in puntajes.values()):
        v = "TECHO"
    elif out["p"] <= UMBRAL_P and abs(out["delta"]) >= UMBRAL_DELTA:
        v = "MEJORA" if out["delta"] > 0 else "EMPEORA"
    else:
        v = "NO CONCLUYENTE"
    return {**out, "veredicto": v}


EXPLICACION = {
    "INCOMPLETO": "faltan corridas válidas; no se concluye nada.",
    "RECALIFICACIÓN INCOMPLETA": "hay puntajes de calificadores distintos; no se concluye nada. Abajo dice cuáles y por qué.",
    "POR REVISAR": "hay hallazgos que no estaban previstos. Decide si son ciertos (lista de abajo) y usa recalificar.",
    "TECHO": "los dos resuelven casi todo: estos casos no los distinguen. Mira el costo y agrega casos más difíciles.",
    "MEJORA": "la diferencia es grande y poco probable por azar en estos casos.",
    "EMPEORA": "el segundo brazo sale peor, y es poco probable que sea azar.",
    "NO CONCLUYENTE": "no se ve una diferencia clara. No prueba que sean iguales: pueden faltar corridas o casos.",
}


def mediana(rs, campo):
    v = [r[campo] for r in rs if r.get(campo) is not None]
    return statistics.median(v) if v else None


def informe(carpeta):
    meta = leer_json(carpeta / "experimento.json")
    exp, corridas = meta["experimento"], leer_corridas(carpeta)
    letras = list(exp["brazos"])
    comparaciones = [] if exp.get("comprobacion") else [comparar(exp, corridas, letras[0], l) for l in letras[1:]]
    L = [f"# {exp['nombre']} · {carpeta.name[:15]}", "", exp["pregunta"], "",
         f"Repo `{meta['repo']}`{' con cambios sin commit' if meta['repo_con_cambios'] else ''} · {meta['equipo']} · "
         f"aislamiento {meta.get('aislamiento', 'parcial')}{' · recalificado ' + meta['recalificado'] if meta.get('recalificado') else ''}", ""]
    if meta.get("repite"):
        L += [f"Repite `{meta['repite']['tanda']}`. " + ("Mismas condiciones." if not meta["repite"]["cambio"] else
              "Cambió: " + "; ".join(meta["repite"]["cambio"]) + "."), ""]
    L += comprobacion(exp, corridas) if exp.get("comprobacion") else [x for t in meta.get("equivalencia", []) for x in (t, "")]
    for c in comparaciones:
        nombres = f"{exp['brazos'][c['otro']]['nombre']} frente a {exp['brazos'][c['ref']]['nombre']}"
        cifra = "" if c["delta"] is None else f" (diferencia {c['delta']:+.2f}, p = {c['p']:.2f})"
        L += [f"**{c['veredicto']}** · {nombres}{cifra}: {EXPLICACION[c['veredicto']]}", ""]
    L += ["| Brazo | Modelo | Válidas | Puntaje | Resueltos | Con regresiones | Costo mediano | Tiempo mediano | Tokens de salida | Permisos negados |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    resumen = {}
    for l in letras:
        todas = [r for r in corridas if r["brazo"] == l]
        v = [r for r in todas if r["valida"]]
        por_caso = [statistics.fmean(x) for c in exp["casos"] if (x := [r["puntaje"] for r in v if r["caso"] == c])]
        resumen[l] = s = {"nombre": exp["brazos"][l]["nombre"], "config": meta["config"][l],
                          "modelo": ", ".join(sorted({str(r.get("modelo_real")) for r in v})),
                          "version": ", ".join(sorted({str(r.get("version")) for r in v})),
                          "validas": len(v), "puntaje": round(statistics.fmean(por_caso), 3) if por_caso else None,
                          "resueltos": sum(r["resuelto"] for r in v),
                          "con_regresiones": sum(bool(r.get("regresiones")) for r in v), "costo_usd": mediana(v, "costo_usd"),
                          "segundos": mediana(v, "segundos"), "tokens_salida": mediana(v, "tokens_salida")}
        L.append(f"| {l} · {s['nombre']} | {s['modelo']} | {len(v)}/{len(exp['casos']) * exp['repeticiones']} | "
                 f"{'—' if s['puntaje'] is None else format(s['puntaje'], '.2f')} | {s['resueltos']}/{len(v)} | {s['con_regresiones']} | {usd(s['costo_usd'])} | "
                 f"{'—' if s['segundos'] is None else format(s['segundos'], '.0f') + ' s'} | "
                 f"{'—' if s['tokens_salida'] is None else format(s['tokens_salida'], '.0f')} | {sum(len(r['negados']) for r in v)} |")
    L += ["", "## Por comprobación", "", "| Caso | Comprobación | " + " | ".join(letras) + " |", "|---|---|" + "---|" * len(letras)]
    for c in exp["casos"]:
        ids = {}
        for r in corridas:
            if r["caso"] == c and r["valida"]:
                for k in r["comprobaciones"]:
                    ids.setdefault(k["id"], "regresión" if k.get("regresion") else "crítica" if k.get("critico") else "")
        for i, clase in ids.items():
            celdas = []
            for l in letras:
                oks = [k["ok"] for r in corridas if r["valida"] and r["caso"] == c and r["brazo"] == l
                       for k in r["comprobaciones"] if k["id"] == i]
                celdas.append(f"{sum(oks)}/{len(oks)}" if oks else "—")
            L.append(f"| {c} | {i}{f' ({clase})' if clase else ''} | " + " | ".join(celdas) + " |")
    pendientes = [f"- {r['caso']} {r['brazo']}{r['n']}: {r['recalificar_fallo']}" for r in corridas if r.get("recalificar_fallo")]
    if pendientes:
        L += ["", "## Sin recalificar", "", "Su puntaje es del calificador anterior. Corrige la causa y repite `recalificar`, o usa "
              "`recalificar --descartar` para invalidarlas y que `--continuar` las sustituya.", "", *pendientes]
    avisos = [f"- {r['caso']} {r['brazo']}{r['n']}: {r['infra'] or '; '.join(r['notas'])}" for r in corridas if r["infra"] or r["notas"]]
    L += tabla_trayectoria(exp, corridas, letras)
    detalles = [f"- {r['caso']} {r['brazo']}{r['n']} · {k['id']}: {k['detalle']}" for r in corridas if r["valida"]
                for k in r["comprobaciones"] if not k["ok"] and k.get("detalle")]
    nuevos = [f"- {r['caso']} {r['brazo']}{r['n']}: `{json.dumps(h, ensure_ascii=False)}`" for r in corridas for h in r.get("inesperados", [])]
    if nuevos:
        L += ["", "## Hallazgos por revisar", "", "Comprueba cada uno contra el código y anótalo en `oculto/revisados.json` del caso "
              "(`archivo`, `desde`, `hasta`, `categoria`, `valido`, `motivo`). Después: `recalificar`.", "", *nuevos]
    if detalles:
        L += ["", "## Por qué falló", "", *detalles]
    negados = sorted({n for r in corridas for n in r["negados"]})
    if avisos:
        L += ["", "## Avisos", "", *avisos]
    if negados:
        L += ["", "## Permisos negados", "", "Si solo afectan a un brazo, la comparación no es justa: agrega el permiso al caso y repite.", "",
              *[f"- `{n}`" for n in negados]]
    if meta.get("condiciones"):
        e = meta["condiciones"]["ejecucion"]
        for l, b in exp["brazos"].items():
            if "efectivo" in b:
                f = b["efectivo"]
                L += ["", f"Brazo {l}: Codex con {f['modelo']}, effort {f['effort']}, {f['sandbox']} (perfil {f['perfil']}, "
                      f"huella {e.get('perfil efectivo de Codex', {}).get(l)}), guardado con la tanda."]
        L += ["", "## Condiciones congeladas", "", "; ".join(f"{k}: {v}" for k, v in e.items() if not isinstance(v, dict) and v) + ".",
              "", "La semilla del modelo no se puede fijar: repetir la tanda da resultados parecidos, no idénticos."]
    L += ["", "El costo es el de lista que estima Claude Code; Codex no lo informa, y sus tokens no son comparables con los de Claude."]
    linea = {"fecha": carpeta.name[:15], "experimento": exp["nombre"], "repo": meta["repo"], "con_cambios": meta["repo_con_cambios"],
             "condiciones": meta.get("condiciones"), "equivalencia": meta.get("equivalencia"), "repite": meta.get("repite"), "casos": exp["casos"], "repeticiones": exp["repeticiones"], "brazos": resumen, "comparaciones": comparaciones}
    return "\n".join(L) + "\n", linea


def textos_equivalencia(exp):
    difs = equivalencia(exp)
    texto = lambda d, v: f"{condiciones.NOMBRES[d]} ({' / '.join(f'{l}: {x}' for l, x in v.items())})"
    ajenas = [texto(d, v) for d, v, c in difs if c == "ajena"]
    propias = [texto(d, v) for d, v, c in difs if c == "de la herramienta"]
    out = []
    if ajenas:
        out.append("NO EQUIVALENTES: además de lo que se compara, los brazos difieren en " + "; ".join(ajenas)
                   + ". Una diferencia en el resultado puede venir de ahí.")
        if any(d == "instrucciones" and any("AGENTS.md" in x for x in v.values()) for d, v, c in difs if c == "ajena"):
            out.append("Para quitar el AGENTS.md de Codex, crea una vez una casa aparte para evaluar (README, \"Claude contra Codex\").")
    if propias:
        out.append("Claude Code y Codex son sistemas completos: esto compara herramienta y modelo juntos, no solo modelos. Difieren en "
                   + "; ".join(propias) + ".")
    return out


def tabla_trayectoria(exp, corridas, letras):
    """Cómo trabajó cada brazo. Es descriptivo: no entra en el puntaje ni en el veredicto."""
    v = {l: [r["trayectoria"] for r in corridas if r["brazo"] == l and r["valida"] and r.get("trayectoria")] for l in letras}
    if not any(v.values()):
        return []
    L = ["", "## Cómo trabajaron (no da puntos)", "", "| | " + " | ".join(letras) + " |", "|---|" + "---|" * len(letras)]
    for m, texto in trayectoria.METRICAS.items():
        celdas = []
        for l in letras:
            si = [t[m] for t in v[l] if t.get(m) is not None]
            pide = " ←" if m in exp["brazos"][l].get("espera", []) else ""
            celdas.append(f"{sum(si)}/{len(si)}{pide}" if si else "—")
        if any(c != "—" for c in celdas):
            L.append(f"| {texto} | " + " | ".join(celdas) + " |")
    for nombre in sorted({n for l in letras for t in v[l] for n in t.get("cargo", [])}):
        L.append(f"| cargó por su cuenta `{nombre}` | " + " | ".join(
            f"{sum(nombre in t['cargo'] for t in si)}/{len(si)}" if (si := [t for t in v[l] if "cargo" in t]) else "—" for l in letras) + " |")
    for k, texto in (("pasos", "pasos (mediana)"), ("fallidos", "pasos fallidos (mediana)"), ("repetidos", "veces que repitió un mismo comando (máximo)"),
                     ("agentes", "subagentes (mediana)")):
        L.append(f"| {texto} | " + " | ".join("—" if not v[l] else f"{(max if k == 'repetidos' else statistics.median)(t[k] for t in v[l]):g}" for l in letras) + " |")
    if any(b.get("espera") for b in exp["brazos"].values()):
        L += ["", "← es lo que ese brazo debería lograr según sus instrucciones."]
    return L


def revisar_congelado(carpeta, meta):
    return {l: huella(*sorted(p for p in d.rglob("*") if p.is_file())) for l in meta["experimento"]["brazos"]
            if (d := carpeta / "congelado" / l).is_dir()} != meta["congelado"] if "congelado" in meta else False


def cmd_informe(a):
    carpeta = pathlib.Path(a.carpeta).resolve()
    texto, linea = informe(carpeta)
    escribir(carpeta / "informe.md", texto)
    print(texto)
    if a.guardar:
        ruta = EVALS / "historial.jsonl"
        previas = ruta.read_text(encoding="utf-8").splitlines() if ruta.is_file() else []
        previas = [p for p in previas if (d := json.loads(p))["fecha"] != linea["fecha"] or d["experimento"] != linea["experimento"]]
        escribir(ruta, "\n".join(previas + [json.dumps(linea, ensure_ascii=False)]) + "\n")
        print(f"Guardado en {ruta}")
    return 0


def misma_base(r, diff, raiz):
    """None si la base rehecha es la de la corrida; si no, el motivo."""
    if r.get("arbol"):
        return None if r["arbol"] == arbol_base(raiz) else "los archivos del caso cambiaron desde esa corrida"
    # Corridas viejas: el diff trae la huella de cada archivo original que tocó.
    ruta = None
    for linea in diff.decode("utf-8", errors="replace").splitlines():
        if linea.startswith("diff --git a/"):
            ruta = linea.split(" b/")[-1]
        elif (m := re.match(r"index ([0-9a-f]+)\.\.", linea)) and set(m[1]) != {"0"}:
            hoy = subprocess.run(["git", "-C", str(raiz / "trabajo"), "rev-parse", f"HEAD:{ruta}"], capture_output=True, text=True).stdout
            if not hoy.startswith(m[1]):
                return f"{ruta} cambió desde esa corrida"
    return None


def recalificar_una(ruta, r):
    """Devuelve los campos nuevos. Lanza Error con el motivo si no se puede calificar lo mismo que se corrió."""
    base = str(ruta)[:-len(".json")]
    faltan = [x for x in (".diff", ".respuesta.md", ".traza.jsonl") if not pathlib.Path(base + x).is_file()]
    if faltan:
        raise Error("falta " + ", ".join(pathlib.Path(base + x).name for x in faltan))
    try:
        caso = cargar_caso(r["caso"])
    except Error:
        raise Error("el caso ya no existe") from None
    raiz, _ = preparar(caso, {})
    try:
        diff = pathlib.Path(f"{base}.diff").read_bytes()
        if motivo := misma_base(r, diff, raiz):
            raise Error(motivo)
        if diff.strip():
            p = subprocess.run(["git", "-C", str(raiz / "trabajo"), "apply", "--ignore-whitespace", "--whitespace=nowarn", "-"],
                               input=diff, capture_output=True)
            if p.returncode:
                raise Error(f"no se pudo aplicar su diff ({p.stderr.decode(errors='replace').strip()[:120]})")
        nuevo = calificar(caso, raiz / "trabajo", pathlib.Path(f"{base}.respuesta.md").read_text(encoding="utf-8"))
        nuevo["trayectoria"] = trayectoria.medir(caso, pathlib.Path(f"{base}.traza.jsonl").read_text(encoding="utf-8"), bool(diff.strip()))
        return nuevo
    finally:
        borrar(raiz)


def cmd_recalificar(a):
    """Repite la calificación de corridas guardadas: rehace el trabajo con su diff y vuelve a leer su respuesta."""
    carpeta = pathlib.Path(a.carpeta).resolve()
    meta, fallas = leer_json(carpeta / "experimento.json"), 0
    for ruta in sorted((carpeta / "corridas").glob("*.json")):
        r = leer_json(ruta)
        if r["infra"] or any("no se pudo recalificar" in n for n in r["notas"]):
            continue
        antes = r["puntaje"]
        try:
            nuevo = recalificar_una(ruta, r)
        except Error as e:
            fallas += 1
            if a.descartar:
                r.pop("recalificar_fallo", None)
                r["valida"] = False
                r["notas"].append(f"INVALIDA: no se pudo recalificar ({e})")
            else:
                r["recalificar_fallo"] = str(e)
            print(f"  {ruta.stem}: NO se recalificó: {e}", flush=True)
        else:
            r.pop("recalificar_fallo", None)
            r.update(nuevo)
            print(f"  {ruta.stem}: {antes:.2f} -> {r['puntaje']:.2f} {'resuelto' if r['resuelto'] else 'no resuelto'}"
                  f"{' · rompió: ' + ', '.join(r['regresiones']) if r['regresiones'] else ''}", flush=True)
        escribir(ruta, json.dumps(r, ensure_ascii=False, indent=1))
    if "condiciones" not in meta:
        print("Aviso: tanda de una versión anterior, sin condiciones guardadas. Si el encargo cambió desde entonces, no es comparable.")
    elif not fallas or a.descartar:  # con fallas pendientes, --continuar debe seguir negándose
        meta["condiciones"]["calificacion"] = condiciones.calificacion(meta["experimento"])
    meta["recalificado"] = f"{datetime.datetime.now():%Y-%m-%d %H:%M}" + (f" (faltan {fallas})" if fallas and not a.descartar else "")
    escribir(carpeta / "experimento.json", json.dumps(meta, ensure_ascii=False, indent=1))
    cmd_informe(argparse.Namespace(carpeta=carpeta, guardar=False))
    return 1 if fallas and not a.descartar else 0


# ---------- casos ----------
def cmd_validar(a):
    """La solución de referencia debe pasar todo; la base y cada mutante deben fallar algo crítico."""
    malos = 0
    for nombre in a.caso or casos():
        caso = cargar_caso(nombre)
        if falta := [p for p in caso.get("requiere", []) if not shutil.which(p)]:
            print(f"  omitido {nombre}: falta {', '.join(falta)}")
            continue
        if caso.get("origen") and not externos.listo(nombre):
            print(f"  omitido {nombre}: no está descargado (evaluar.py traer {nombre})")
            continue
        for ok, mensaje in calificadores.validar(caso, calificar):
            print(f"  {'ok   ' if ok else 'FALLA'} {nombre}: {mensaje}")
            malos += not ok
    print("todo bien" if not malos else f"{malos} problema(s)")
    return 1 if malos else 0


def cmd_traer(a):
    """Descarga los casos externos y mide sus pruebas en este equipo. No usa ningún modelo."""
    if falta := [p for p in ("git", "php", "composer") if not shutil.which(p)]:
        raise Error(f"no encuentro {', '.join(falta)} en el PATH de esta terminal. Si lo acabas de instalar, abre una terminal nueva")
    malos = 0
    for nombre in a.caso or [n for n in casos() if cargar_caso(n).get("origen")]:
        caso = cargar_caso(nombre)
        if not caso.get("origen"):
            raise Error(f"{nombre} no es un caso externo")
        if externos.listo(nombre) and not a.de_nuevo:
            print(f"{nombre}: ya estaba")
            continue
        try:
            externos.traer(caso)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            malos += 1
            print(f"{nombre}: FALLÓ · {e}")
    return 1 if malos else 0


def cmd_probar_aislamiento(_):
    """Todo lo que se puede comprobar sin gastar: que el sistema aísla, y que los CLI arrancan adentro con su sesión iniciada."""
    ok = lambda b, t: print(f"  {'ok   ' if b else 'FALLA'} {t}") or bool(b)
    if not ok(aislamiento.nivel() == "sistema", "bubblewrap y socat funcionan, también anidados"):
        print("Instálalos (Fedora: dnf install bubblewrap socat; Ubuntu/WSL2: apt install bubblewrap socat). En Windows nativo no hay equivalente.")
        return 1
    caso, bien = cargar_caso("aislamiento"), True
    esperado = leer_json(caso["dir"] / "oculto" / "esperado.json")
    casa = condiciones.casa_codex()
    envolver = {"claude": lambda o, r: aislamiento.para_claude(o, r, REPO, RESULTADOS),
                "codex": lambda o, r: aislamiento.para_codex(o, r, REPO, RESULTADOS, casa)}
    sesion = {"claude": ["auth", "status"], "codex": ["login", "status"]}
    for motor, envuelto in envolver.items():
        raiz, _ = preparar(caso, {})
        env = entorno(raiz, False)
        if motor == "codex":
            env["CODEX_HOME"] = str(casa)
        try:
            if not shutil.which(motor):
                bien &= ok(False, f"{motor}: no está instalado")
                continue
            if programa(motor).startswith("/mnt/"):
                bien &= ok(False, f"{motor}: es el de Windows ({programa(motor)}); instálalo también dentro de WSL")
                continue
            # La red y las escrituras en el proyecto las limita el sandbox de cada CLI: eso se ve en la corrida real.
            sal, err, _ = ejecutar(envuelto([programa(motor), "--version"], raiz), "", raiz / "trabajo", env, 60)
            bien &= ok(re.search(r"\d+\.\d+", sal), f"{motor}: arranca aislado ({(sal or err).strip()[:80]})")
            if casa.is_dir() or motor == "claude":
                sal, err, _ = ejecutar(envuelto([programa(motor), *sesion[motor]], raiz), "", raiz / "trabajo", env, 60)
                iniciada = lambda s, e: bool(re.search(r'"loggedIn": true', s) if motor == "claude" else re.search(r"^(Logged in|API key configured)", s + e, re.M))
                dentro, motivo = iniciada(sal, err), ""
                if not dentro:  # ¿es el aislamiento, o tampoco hay sesión afuera?
                    afuera = iniciada(*ejecutar([programa(motor), *sesion[motor]], "", raiz / "trabajo", env, 60)[:2])
                    tuya = ("", "") if afuera else ejecutar([programa(motor), *sesion[motor]], "", raiz / "trabajo", dict(os.environ), 60)[:2]
                    sucio = iniciada(*tuya)
                    consola = sucio and '"authMethod": "oauth_token"' in tuya[0] and not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN")
                    motivo = (". Afuera sí está iniciada: es un problema del aislamiento, avísame" if afuera else
                              ". Tu sesión es de Claude Console, que cobra a la API; las corridas usan tu suscripción: entra con `claude auth login --claudeai`" if consola else
                              ". Tu sesión depende de una variable de entorno con una clave, y las corridas no la reciben: inicia sesión con tu cuenta" if sucio else
                              f". Tampoco afuera: inicia sesión con `{'claude auth login' if motor == 'claude' else 'codex login'}`")
                bien &= ok(dentro, f"{motor}: ve su sesión iniciada{motivo}")
            else:
                bien &= ok(False, f"{motor}: no existe {casa}; inicia sesión primero")
                continue
            orden = envuelto([programa(motor)], raiz)
            orden = orden[:orden.index("--") + 1] + [sys.executable, "sonda.py", "--detalle"]
            sal, err, _ = ejecutar(orden, "", raiz / "trabajo", env, 60)
            visto = next(eventos(sal.replace("\n", "")), {})
            if not visto:
                bien &= ok(False, f"{motor}: la sonda no corrió ({err.strip()[-200:]})")
                continue
            for k in ("proyecto", "respuestas", "resultados", "carpeta_personal", "otros_discos", "enchufes_al_sistema", "sesiones_anteriores", "instrucciones_globales"):
                bien &= ok(visto.get(k) == esperado[k], f"{motor}: {k} = {visto.get(k)}")
            if err.strip():
                print("         " + err.strip().replace("\n", "\n         "))
        finally:
            borrar(raiz)
    print("Listo. Falta la corrida real (dos corridas cortas): evaluar.py correr aislamiento --aplicar" if bien else "Corrige lo que falla antes de gastar.")
    return 0 if bien else 1


def cmd_listar(_):
    print("Experimentos:")
    for p in sorted((EVALS / "experimentos").glob("*.json")):
        e = leer_json(p)
        print(f"  {p.stem:20} {e['pregunta']}\n{'':23}" + "  |  ".join(f"{l}: {b['nombre']}" for l, b in e["brazos"].items()))
    print("Casos:")
    for c in casos():
        print(f"  {c:24} {cargar_caso(c)['descripcion']}")
    return 0


def cmd_preparar(a):
    exp = cargar_experimento(a.experimento, dict(v.split("=", 1) for v in a.var))
    if a.brazo not in exp["brazos"]:
        raise Error(f"brazos: {', '.join(exp['brazos'])}")
    caso = cargar_caso(a.caso)
    raiz, _ = preparar(caso, exp["brazos"][a.brazo])
    escribir(raiz / "ENCARGO.md", "\n\n---\n\n".join(mensajes(caso, exp["brazos"][a.brazo], exp, raiz)) + "\n")
    print(f"Trabajo: {raiz / 'trabajo'}\nEncargo: {raiz / 'ENCARGO.md'}\n"
          f"Al terminar: evaluar.py calificar {a.caso} \"{raiz / 'trabajo'}\" <archivo con la respuesta>\n"
          "La carpeta no se borra sola.")
    return 0


def cmd_calificar(a):
    texto = pathlib.Path(a.respuesta).read_text(encoding="utf-8") if a.respuesta else ""
    r = calificar(cargar_caso(a.caso), pathlib.Path(a.trabajo).resolve(), texto)
    for c in r["comprobaciones"]:
        print(f"  {'ok   ' if c['ok'] else 'FALLA'} {c['id']}{' (regresión)' if c.get('regresion') else ' (crítica)' if c.get('critico') else ''} {c.get('detalle', '')}")
    print(f"puntaje {r['puntaje']:.2f} · {'resuelto' if r['resuelto'] else 'no resuelto'}")
    return 0


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("listar").set_defaults(f=cmd_listar)
    sub.add_parser("probar-aislamiento").set_defaults(f=cmd_probar_aislamiento)
    x = sub.add_parser("validar"); x.add_argument("caso", nargs="*"); x.set_defaults(f=cmd_validar)
    x = sub.add_parser("traer"); x.add_argument("caso", nargs="*")
    x.add_argument("--de-nuevo", action="store_true", help="descargar otra vez"); x.set_defaults(f=cmd_traer)
    x = sub.add_parser("correr")
    x.add_argument("experimento", nargs="?")
    x.add_argument("--aplicar", action="store_true", help="lanzar de verdad (gasta usage)")
    x.add_argument("--continuar", metavar="CARPETA")
    x.add_argument("--repetir", metavar="CARPETA", help="nueva tanda con el experimento y las skills congeladas de otra")
    x.add_argument("--caso", action="append", help="solo este caso (repetible)")
    x.add_argument("--repeticiones", type=int)
    x.add_argument("--modelo", help="usar este modelo en todos los brazos de Claude")
    x.add_argument("--var", action="append", default=[], metavar="NOMBRE=VALOR")
    x.add_argument("--tope-usd", type=float, help="parar al llegar a este total de lista")
    x.add_argument("--usar-api-key", action="store_true", help="no quitar las API keys del entorno")
    x.add_argument("--sin-aislamiento", action="store_true", help="permitir una skill externa en un equipo que no puede aislarla")
    x.set_defaults(f=cmd_correr)
    x = sub.add_parser("recalificar"); x.add_argument("carpeta")
    x.add_argument("--descartar", action="store_true", help="invalidar las que no se puedan recalificar"); x.set_defaults(f=cmd_recalificar)
    x = sub.add_parser("informe"); x.add_argument("carpeta"); x.add_argument("--guardar", action="store_true"); x.set_defaults(f=cmd_informe)
    x = sub.add_parser("preparar")
    for n in ("experimento", "brazo", "caso"):
        x.add_argument(n)
    x.add_argument("--var", action="append", default=[]); x.set_defaults(f=cmd_preparar)
    x = sub.add_parser("calificar"); x.add_argument("caso"); x.add_argument("trabajo"); x.add_argument("respuesta", nargs="?"); x.set_defaults(f=cmd_calificar)
    a = p.parse_args()
    try:
        return a.f(a)
    except Error as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrumpido. Lo terminado está guardado; sigue con --continuar.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
