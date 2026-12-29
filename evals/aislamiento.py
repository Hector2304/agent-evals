"""Separa al agente de las respuestas y al código calificado del resto del equipo.

En Linux y WSL2 (con bubblewrap y socat) lo impone el sistema: el agente no puede ver este repo, los resultados ni tu
carpeta personal, y el código que produjo se califica sin red. En Windows nativo no hay con qué: solo quedan reglas de
Claude Code y detección posterior. Por eso las skills externas exigen el primer modo."""
import functools
import os
import pathlib
import re
import shutil
import subprocess
import sys

SECRETO = re.compile(r"TOKEN|SECRET|PASSW|API_?KEY|CREDENTIAL|PRIVATE", re.I)
PERMITIDOS = {"CLAUDE_CODE_OAUTH_TOKEN"}  # lo necesita el propio claude; su sandbox no lo hereda a los comandos


@functools.lru_cache
def nivel():
    """'sistema' o 'parcial'. Se comprueba anidando dos bubblewrap, como en una corrida: el de aquí y el sandbox de Claude
    Code. Que el programa exista no basta (contenedores, espacios de usuario desactivados). EVALS_SIN_BWRAP=1 fuerza 'parcial'."""
    if sys.platform != "linux" or os.environ.get("EVALS_SIN_BWRAP") or not all(map(shutil.which, ("bwrap", "socat"))):
        return "parcial"
    dentro = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--unshare-pid", "--unshare-net", "true"]
    for orden in (_base() + dentro, _base(anidable=False) + ["--unshare-net", "true"]):
        r = subprocess.run(orden, capture_output=True, text=True)
        if r.returncode:
            print(f"aviso: bubblewrap está instalado pero no funciona aquí ({r.stderr.strip()[:120]})", file=sys.stderr)
            return "parcial"
    return "sistema"


def sin_secretos(env):
    return {k: v for k, v in env.items() if k in PERMITIDOS or not SECRETO.search(k)}


# Otros discos (en WSL2, /mnt/c es todo tu Windows) y enchufes con los que un proceso puede pedir que algo corra AFUERA:
# la sesión de systemd/D-Bus, Docker o Podman, y el puente de WSL que ejecuta programas .exe.
DISCOS = ("/mnt", "/media", "/run/media")
ENCHUFES = ("/run/user", "/run/WSL", "/run/docker.sock", "/run/podman")


def _anular(*rutas, invisibles=()):
    """Deja vacío lo que haya en cada ruta. bubblewrap no monta sobre un enlace (instalar.sh enlaza media ~/.codex y ~/.claude a
    este repo): se tapa su destino, o nada si el destino ya no se ve."""
    out, invisibles = [], [pathlib.Path(i).resolve() for i in invisibles]
    for r in map(pathlib.Path, rutas):
        real = r.resolve()
        if not real.exists() or (r.is_symlink() and any(i == real or i in real.parents for i in invisibles)):
            continue
        out += ["--tmpfs", str(real)] if real.is_dir() else ["--ro-bind", "/dev/null", str(real)]
    return out


def _tapar():
    out = _anular(*DISCOS, *ENCHUFES)
    for v in ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "SSH_AUTH_SOCK", "DISPLAY", "WAYLAND_DISPLAY", "DOCKER_HOST"):
        out += ["--unsetenv", v]
    dns = pathlib.Path("/etc/resolv.conf").resolve()
    if dns.is_file() and any(pathlib.Path(d) in dns.parents for d in DISCOS + ENCHUFES):  # en WSL2 vive en /mnt/wsl
        out += ["--ro-bind", str(dns), str(dns)]
    return out


def _base(anidable=True):
    casa = str(pathlib.Path.home())
    # Con un /proc nuevo, el kernel no deja montar otro adentro y el sandbox de Claude Code no arranca.
    proc = ["--bind", "/proc", "/proc"] if anidable else ["--proc", "/proc", "--unshare-pid"]
    return ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", *proc, "--tmpfs", "/tmp", "--tmpfs", casa, *_tapar(), "--unshare-ipc", "--die-with-parent"]


def _en_casa(*rutas):
    """Vuelve a mostrar, en solo lectura, lo que esté dentro de la carpeta personal y haga falta para ejecutar."""
    casa, out = pathlib.Path.home(), []
    for r in dict.fromkeys(pathlib.Path(x) for x in rutas):
        if r.exists() and casa in r.parents:
            out += ["--ro-bind", str(r), str(r)]
    return out


def _python():
    return _en_casa(sys.prefix, sys.base_prefix)


def casa_claude():
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR", pathlib.Path.home() / ".claude"))


def _resto_de_casa(menos):
    """Todo lo que hay en la carpeta personal, salvo la que se deja visible: allá adentro ya no existe."""
    try:
        return [p for p in pathlib.Path.home().iterdir() if p.resolve() != menos.resolve() and not p.is_symlink()]
    except OSError:
        return []


def necesarios(*programas):
    """Rutas de la carpeta personal que se dejan visibles a propósito: los ejecutables y las casas de los CLI."""
    out = [a for p in programas if p for a in _programa([p])[1::3]] + _python()[1::3]
    return sorted({*out, str(casa_claude()), str(pathlib.Path.home() / ".claude.json")})


def para_claude(orden, raiz, repo, resultados):
    """Envuelve `claude`: solo escribe en la carpeta de la corrida y en ~/.claude (sesión y credenciales)."""
    if nivel() != "sistema":
        return orden
    casa = pathlib.Path.home()
    conf, sesiones = casa_claude(), raiz / "sesiones"
    sesiones.mkdir(exist_ok=True)
    (conf / "projects").mkdir(parents=True, exist_ok=True)
    o = _base() + _programa(orden) + _python() + ["--bind", str(conf), str(conf)]
    # De ~/.claude solo hace falta la sesión iniciada. El historial y las copias de archivos traen trabajo de otras sesiones.
    o += _anular(*(p for p in sorted(conf.iterdir()) if p.name != "projects" and (p.is_dir() or p.name in ("history.jsonl", "CLAUDE.md"))),
                 invisibles=(repo, resultados, *_resto_de_casa(conf)))
    # Las sesiones anteriores contienen soluciones de otras corridas: cada una ve solo la suya.
    o += ["--bind", str(sesiones), str(conf / "projects")]
    if (casa / ".claude.json").is_file():
        copia = raiz / "claude.json"
        if not copia.exists():
            shutil.copyfile(casa / ".claude.json", copia)
        o += ["--bind", str(copia), str(casa / ".claude.json")]
    hooks = repo / "global" / "hooks"
    ruta, orden = _por_su_ruta_real(orden)
    return o + ruta + _ocultar(repo, resultados) + ["--ro-bind", str(hooks), str(hooks), "--bind", str(raiz), str(raiz),
                                             "--chdir", str(raiz / "trabajo"), "--", *orden]


def _programa(orden):
    """El ejecutable y lo que necesita: su paquete de npm completo, o la carpeta de versiones del instalador nativo, y node."""
    exe = pathlib.Path(orden[0])
    real = exe.resolve()
    paquete = next((p for p in real.parents if p.name == "node_modules"), real.parent)
    node = shutil.which("node")
    return _en_casa(exe, paquete, *([node, pathlib.Path(node).resolve()] if node else []))


def _por_su_ruta_real(orden):
    """Un enlace montado deja de ser enlace, y un programa de npm busca su paquete junto a él. Se llama a su destino; y node se
    busca en su carpeta real, porque fnm y nvm lo enlazan desde /run/user."""
    node = shutil.which("node")
    ruta = ["--setenv", "PATH", os.pathsep.join([str(pathlib.Path(node).resolve().parent), os.environ.get("PATH", "")])] if node else []
    return ruta, [str(pathlib.Path(orden[0]).resolve()), *orden[1:]]


def _ocultar(*carpetas):
    return [x for c in carpetas if c.exists() for x in ("--tmpfs", str(c))]


def para_codex(orden, raiz, repo, resultados, casa):
    """Lo mismo para `codex`, que además pierde de vista su AGENTS.md y sus sesiones anteriores."""
    if nivel() != "sistema":
        return orden
    o = _base() + _programa(orden) + _python() + _ocultar(repo, resultados)
    o += ["--bind", str(casa), str(casa)]
    o += _anular(*(casa / c for c in ("sessions", "archived_sessions", "memories", "skills", "history.jsonl", "AGENTS.md", "AGENTS.override.md")),
                 invisibles=(repo, resultados, *_resto_de_casa(casa)))
    ruta, orden = _por_su_ruta_real(orden)
    return o + ruta + ["--bind", str(raiz), str(raiz), "--chdir", str(raiz / "trabajo"), "--", *orden]


def para_calificar(orden, lectura, escritura):
    """Envuelve al calificador, que ejecuta código escrito por el modelo: sin red, sin carpeta personal, sin este repo."""
    if nivel() != "sistema":
        return orden
    o = _base(anidable=False) + ["--unshare-net"] + _python()
    for r in lectura:
        o += ["--ro-bind", str(r), str(r)]
    for r in escritura:
        o += ["--bind", str(r), str(r)]
    return o + ["--chdir", str(escritura[-1]), "--", *orden]
