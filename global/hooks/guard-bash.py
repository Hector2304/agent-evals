#!/usr/bin/python3 -I -S
"""Hook PreToolUse(Bash): bloquea comandos destructivos. Exit 2 = bloqueo.

Segunda capa, no frontera: variables, base64 o un script intermedio lo eluden.
Sin red, sin escritura. Entrada ilegible -> bloqueo (fail-closed).
Basado en G.2 de "Ecosistema Claude Code skills y subagentes.md", adaptado a esta laptop
(snapper, restic/B2, podman, shred).
"""
import fnmatch
import json
import os
import re
import shlex
import sys

S = r"[^|;&\n]*"  # resto del mismo subcomando
# Borde de palabra propio: '-' y '.' cuentan como parte de la palabra, para que
# 'snapper-disk-full.md' o 'x-rollback.md' no coincidan con 'snapper' / 'rollback' (P-4).
# '/' sigue siendo borde, para que '/usr/sbin/wipefs' sí coincida.
_W = r"[\w.-]"
B = r"(?:(?<!" + _W + r")(?=" + _W + r")|(?<=" + _W + r")(?!" + _W + r"))"

PATRONES = [
    # Disco y particiones
    (r"\bmkfs(\.\w+)?\b|\bwipefs\b|\bblkdiscard\b", "formateo o borrado de firmas de disco"),
    (r"\bdd\b" + S + r"\bof=/dev/", "dd sobre un dispositivo de bloques"),
    (r"\b(parted|sgdisk|sfdisk)\b|\bfdisk\b(?!\s+-l\b)", "edicion de tabla de particiones"),
    (r"\bcryptsetup\b" + S + r"\b(luksFormat|erase|reencrypt)\b", "operacion LUKS destructiva"),
    (r"\bshred\b", "borrado irrecuperable con shred"),
    # btrfs y snapper (snapshot base de root/home)
    (r"\bbtrfs\b" + S + r"\b(device\s+(remove|delete|add)|subvolume\s+delete|check\b" + S + r"--repair)",
     "operacion btrfs destructiva"),
    (r"\bsnapper\b" + S + r"\b(delete|rm|remove|undochange|rollback|delete-config)\b",
     "borrar o revertir snapshots de snapper"),
    # Respaldos restic / B2
    (r"\brestic\b" + S + r"\b(forget|prune)\b|\brestic\b" + S + r"\bkey\s+(remove|rm)\b",
     "borrar snapshots o claves del repositorio restic"),
    (r"\brclone\b" + S + r"\b(delete|deletefile|purge|rmdir|rmdirs)\b|\bb2\b" + S + r"\b(rm|delete-\w+)\b",
     "borrado en almacenamiento remoto"),
    # Seguridad del sistema
    (r"\bsetenforce\s+0\b|SELINUX=(disabled|permissive)", "desactivar SELinux"),
    (r"\bsystemctl\b" + S + r"\b(stop|disable|mask)\b" + S + r"\bfirewalld(\.service)?\b|--panic-on\b",
     "desactivar el firewall"),
    (r"\befibootmgr\b" + S + r"\s-B\b|\bmokutil\b" + S + r"--reset\b", "cambio destructivo de arranque UEFI"),
    (r"\brpm\b" + S + r"(--nodeps|--force)\b|--nogpgcheck\b|--no-gpgchecks\b",
     "saltar dependencias o firmas de paquetes"),
    # Maquinas virtuales
    (r"\bvirsh\b" + S + r"\bundefine\b" + S + r"--(remove-all-storage|wipe-storage|storage|nvram|tpm)\b",
     "borrar discos, NVRAM o TPM de una VM"),
    (r"\bvirsh\b" + S + r"\b(vol-delete|pool-delete|snapshot-delete|blockcommit|blockpull)\b",
     "borrado o fusion de almacenamiento de VM"),
    (r"\bqemu-img\s+(commit|rebase)\b|\bqemu-img\s+resize\b" + S + r"--shrink|\bqemu-img\s+check\b" + S + r"\s-r\b",
     "qemu-img con riesgo de perdida de datos"),
    # Contenedores
    (r"\bpodman\b" + S + r"\bsystem\s+reset\b|\bpodman\b" + S + r"\bvolume\s+(rm|prune)\b",
     "borrar todos los contenedores/volumenes de podman"),
    # Git / GitHub
    (r"\bgit\b" + S + r"\bpush\b" + S + r"(--force\b|--force-with-lease\b|\s-f\b|--delete\b|\s:\S"
     r"|\s\+\S|--mirror\b|--prune\b)",
     "git push forzado (incl. +refspec, --mirror, --prune) o borrado de rama remota"),
    (r"\bgit\b" + S + r"\breset\b" + S + r"--hard\b", "git reset --hard"),
    (r"\bgit\b" + S + r"\bclean\b" + S + r"\s-[a-zA-Z]*f", "git clean -f"),
    (r"\bgh\b" + S + r"\brepo\s+delete\b", "borrar un repositorio de GitHub"),
    # Secretos (revisión 3, punto 2): los deny de Read no cubren Bash
    (r"b2\.env|restic-pass|\.credentials\.json|\.codex/auth\.json|gh/hosts\.yml|\.ssh/id_(?![\w.-]*\.pub\b)"
     r"|\.config/backup/?(\*|[\s'\"]|$)|\.ssh/?(\*|[\s'\"]|$)",
     "acceso a un archivo o directorio de secretos"),
    (r"\bgh\b" + S + r"\bauth\s+token\b|\bgh\b" + S + r"\bauth\s+status\b" + S + r"(\s-t\b|--show-token\b)",
     "imprimir el token de GitHub"),
    # PowerShell / Windows (el hook también vigila la herramienta PowerShell)
    (r"(?i)\b(format-volume|clear-disk|remove-partition|initialize-disk|diskpart)\b",
     "formateo o particionado de disco (Windows)"),
    (r"(?i)\b(remove-item|ri|rm|del|rd|rmdir)\b" + S + r"-recurse\b" + S
     + r"\s['\"]?([a-zA-Z]:[/\\]*|[a-zA-Z]:[/\\]+Users[/\\]+[^/\\\s'\"]+[/\\]*|~[/\\]*|\$HOME[/\\]*|\$env:USERPROFILE[/\\]*)['\"]?(\s|$)",
     "borrado recursivo de una raiz de disco o del home (PowerShell)"),
    # Discos de VM (revisión 3, punto 7)
    (r"\b(truncate|rm|shred)\b" + S + r"\.(qcow2|vmdk|vdi)\b", "borrar o truncar un disco de VM"),
]

# Secretos de cualquier proyecto (auditoría 2026-12-20): .env y variantes, *_token.json, credentials.json.
# Los deny de Read(...) no cubren Bash/PowerShell. Pasan las plantillas (.env.example, .sample, .template,
# .dist, .defaults) y `process.env.X` / `import.meta.env.X` (código, no archivos). Se busca en el comando sin
# los mensajes de `git commit -m` (un mensaje que nombra .env no lo lee), pero con los heredocs.
SECRETO_PROYECTO = re.compile(
    r"(?:^|(?<=[\s'\"=/\\:(<]))(?:\.env(?:\.(?!(?:example|sample|template|dist|defaults?)(?![\w-]))"
    r"[\w.-]+)?|(?!process\.env)[\w-]+\.env|[\w-]*[_.-]tokens?\.json|tokens?\.json|[\w-]*credentials[\w-]*\.json)"
    r"(?=$|[\s'\"/;&|)<>,*])",
    re.I,
)

# Rutas que un rm/chmod/chown recursivo, un mv o un find -delete nunca deben tocar enteras.
_HOME_RE = (r"(~|\$HOME|\$\{HOME\}|/home/[^/\s]+|/[a-zA-Z]/Users/[^/\s]+"
            r"|[a-zA-Z]:[/\\]+Users[/\\]+[^/\\\s]+)")
RUTAS_PROTEGIDAS = re.compile(
    r"^(/|/\*|/(etc|usr|boot|var|home|root|opt|srv)/?\*?|/[a-zA-Z]/?\*?|[a-zA-Z]:[/\\]*\*?|" + _HOME_RE + r"/?\*?|"
    + _HOME_RE + r"/(\.ssh|\.config|\.config/backup|\.claude|\.local|\.snapshots|Proyectos|Respaldos"
    r"|Escritorio|Documentos|Descargas|vms|AndroidStudioProjects|Desktop|Documents|Downloads|AppData)[/\\]*\*?)$"
)

# Comandos que no se bloquean pero piden confirmación (revisión 3, puntos 3, 5, 6, 8)
PREGUNTAS = [
    (r"\bgit\b" + S + r"--output\b", "git con --output escribe un archivo (aunque el subcomando sea de lectura)"),
    (r"\bgit\b" + S + r"\brestore\b(?!" + S + r"--staged\b)", "git restore descarta cambios sin commit"),
    (r"\bgit\b" + S + r"\bcheckout\b" + S + r"(\s--\s|\s\.(\s|$)|\s-f\b|--force\b)",
     "git checkout que descarta cambios sin commit"),
    (r"\bgit\b" + S + r"\bstash\s+(clear|drop)\b", "borrar stashes"),
    (r"\bgit\b" + S + r"\bbranch\b" + S + r"(\s-D\b|\s-[a-zA-Z]*d[a-zA-Z]*\b" + S + r"--force\b)",
     "borrar una rama sin fusionar"),
    (r"\bgit\b" + S + r"\bswitch\b" + S + r"(--discard-changes\b|\s-f\b|--force\b)", "git switch que descarta cambios"),
    (r"\bgh\b" + S + r"\b(repo\s+(edit|create|archive|rename)|gist\s+(create|edit|delete)"
     r"|workflow\s+(run|enable|disable)|secret\s+(set|delete|remove)|variable\s+(set|delete)"
     r"|run\s+(cancel|rerun|delete)|(ssh|gpg)-key\s+(add|delete))\b",
     "escritura en GitHub con tus permisos (visibilidad, gists, workflows, secretos…)"),
    (r"\bnmcli\b" + S + r"\b((c|con|conn|connection)\s+(delete|del|modify|mod|down|edit)"
     r"|(d|dev|device)\s+(disconnect|delete|set|modify)|radio\b" + S + r"\boff|networking\s+off)\b",
     "cambio de red con NetworkManager (puede dejarte sin conexión)"),
    (r"\bfind\b" + S + r"(\s-delete\b|\s-exec(dir)?\s+(rm|shred|truncate)\b)", "find que borra archivos"),
]


def _segmentos(orden):
    for seg in re.split(r"\|\||&&|[|;&\n]", orden):
        try:
            yield shlex.split(seg, posix=True)
        except ValueError:
            yield seg.split()


def _recursivo_sobre_protegida(orden):
    for tok in _segmentos(orden):
        # saltar envoltorios comunes
        while tok and tok[0] in ("sudo", "doas", "command", "builtin", "nice", "ionice", "env", "time"):
            tok = tok[1:]
        if not tok:
            continue
        cmd = tok[0].rsplit("/", 1)[-1]
        args = [t for t in tok[1:] if not t.startswith("-")]
        if cmd == "mv":  # mover una ruta protegida entera (origen; el destino es el último argumento)
            for t in args[:-1]:
                if RUTAS_PROTEGIDAS.match(t):
                    return f"mv de {t}"
            continue
        if cmd == "find" and any(t in ("-delete", "-exec", "-execdir") for t in tok[1:]):
            for t in tok[1:]:
                if t.startswith(("-", "(", "!")):
                    break  # fin de las rutas de inicio
                if RUTAS_PROTEGIDAS.match(t):
                    return f"find que borra dentro de {t}"
            continue
        if cmd not in ("rm", "chmod", "chown", "chgrp"):
            continue
        opts = [t for t in tok[1:] if t.startswith("-")]
        recursivo = any(t in ("--recursive", "-R") or (re.match(r"^-[a-zA-Z]+$", t) and "r" in t.lower())
                        for t in opts)
        if not recursivo:
            continue
        for t in (t for t in tok[1:] if not t.startswith("-")):
            if RUTAS_PROTEGIDAS.match(t):
                return f"{cmd} recursivo sobre {t}"
    return None


# --- Autoprotección (revisiones #1 y N1-N4): Claude no debe poder debilitar sus propios controles
# sin preguntar. Si un comando Bash parece ESCRIBIR en un archivo de control, el hook no bloquea:
# responde "ask" para que el usuario confirme. (Edit/Write los cubren reglas `ask` de settings.)
# Archivo de control = configuración de Claude Code o código que se ejecuta como hook/statusline.
# Las rutas del comando se resuelven contra el cwd del hook (y los `cd` del propio comando).
_HOME = os.path.expanduser("~")
_P = os.path.join
_WIN = os.name == "nt"


def _N(p):
    """Ruta normalizada para comparar. En Windows: acepta `\\`, `/c/x` (Git Bash) y `C:/x`; sin distinguir mayúsculas."""
    if _WIN:
        p = p.replace("\\", "/")
        p = re.sub(r"^/([a-zA-Z])(?=/|$)", lambda m: m.group(1).upper() + ":", p)
    p = os.path.normpath(p)
    if _WIN:
        p = p.replace("\\", "/").casefold()
    return p


def _es_absoluta(c):
    return c.startswith("/") or bool(_WIN and re.match(r"^[a-zA-Z]:[/\\]", c))


# Raíz de claude-config calculada desde la ubicación REAL de este archivo (revisión 3, punto 1):
# ~/.claude/hooks/guard-bash.py -> <repo>/global/hooks/guard-bash.py, esté donde esté clonado.
def _es_repo(r):
    return bool(r) and os.path.isfile(_P(r, "global", "hooks", "guard-bash.py"))


def _raiz_repo():
    """Raíz de claude-config, o None. Orden:
    1. ubicación REAL de este archivo (Linux: enlace ~/.claude/hooks -> <repo>/global/hooks);
    2. guard-bash.repo junto al hook (Windows: el hook es una COPIA; instalar-windows.py escribe ahí la ruta)."""
    r = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
    if _es_repo(r):
        return r
    for carpeta in {os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.realpath(__file__))}:
        try:
            with open(_P(carpeta, "guard-bash.repo"), encoding="utf-8") as f:
                r = f.readline().strip()
        except OSError:
            continue
        if _es_repo(r):
            return r
    return None


_REPO_CFG = _raiz_repo()
_AVISO_SIN_REPO = (
    "guard-bash: NO se encontró el repo claude-config (ni por la ubicación del hook ni por guard-bash.repo): "
    "la autoprotección de sus archivos de control está DESACTIVADA. Crea "
    "~/.claude/hooks/guard-bash.repo con la ruta del repo."
)
_CONTROLES = [
    _P(_REPO_CFG, x) for x in ("global", "lib", "proyecto", "maquinas", "instalar.sh", "instalar-proyecto.sh", "instalar-proyecto.py",
                             "instalar-windows.py")
    if _REPO_CFG
] + [
    _P(_HOME, ".claude", x) for x in ("settings.json", "settings.local.json", "CLAUDE.md", "hooks", "skills", "agents")
] + [_P(_HOME, ".claude.json")] + [
    # Codex: instrucciones, config y perfiles (cambiar el sandbox o el modelo de la segunda opinión)
    _P(_HOME, ".codex", x) for x in ("AGENTS.md", "config.toml", "revisor.config.toml", "ligero.config.toml")
]
# Cualquier proyecto: .claude/settings*.json y .claude/hooks/
_CONTROL_GENERICO = re.compile(r"/\.claude/(settings[\w.-]*\.json$|hooks(/|$))")
# Repos cuyos cambios de git (pull, checkout…) cambian controles aunque no se nombre un archivo
_REPOS_CONTROL = ([_REPO_CFG] if _REPO_CFG else [])
# Comparar también con las rutas reales (enlaces simbólicos resueltos)
_CONTROLES = sorted({_N(x) for x in _CONTROLES} | {_N(os.path.realpath(x)) for x in _CONTROLES})
_REPOS_CONTROL = sorted({_N(x) for x in _REPOS_CONTROL} | {_N(os.path.realpath(x)) for x in _REPOS_CONTROL})

_ESCRITURA = re.compile(
    r"\bsed\b[^|;&\n]*\s(-[a-zA-Z]*i|--in-place)\b|\bperl\b[^|;&\n]*\s-[a-zA-Z]*i"
    r"|(?<![\d&])>>?(?!\s*&|\s*/dev/null)|\btee\b"
    r"|(^|[\s;&|(])(cp|mv|rm|ln|install|chmod|chown|truncate|rsync|patch|unlink|unzip|wget|dd)\s"
    r"|\btar\b[^|;&\n]*\s-?-?[a-zA-Z]*x|\bcurl\b[^|;&\n]*\s(-[a-zA-Z]*[oO]\b|--output)"
    r"|write_text|write_bytes|\.write\(|open\([^)]*['\"][wax+]"
    # PowerShell (sin distinguir mayúsculas): cmdlets, alias cortos y [IO.File]::Write*
    r"|(?i:(^|[\s;&|(])(set-content|add-content|out-file|new-item|copy-item|move-item|remove-item"
    r"|rename-item|clear-content|sc|ac|ni|cpi|mi|ri|rni|clc|copy|move|del|erase|ren)\s"
    r"|\[(system\.)?io\.file\]::(write|append|copy|move|delete|replace|create|open))"
    r"|instalar(-proyecto|-windows)?\.(sh|py)\b[^|;&\n]*--aplicar"
)
_GIT_ESCRITURA = re.compile(
    r"\bgit\b[^|;&\n]*(?<![\w-])(checkout|restore|reset|stash|apply|am|mv|rm|revert|cherry-pick"
    r"|pull|merge|rebase|switch)\b"
)


def _dentro(p, raices):
    return any(p == r or p.startswith(r + "/") for r in raices)


def _absoluta(c, base):
    c = re.sub(r"^(~|\$HOME|\$\{HOME\}|\$env:USERPROFILE|%USERPROFILE%)(?=[/\\]|$)", lambda _: _HOME, c, flags=re.I)
    return _N(c if _es_absoluta(c) else _P(base, c))


_CARPETAS = {}


def _real(p):
    """Como _N(realpath(p)), pero consulta el disco una vez por carpeta y no una por palabra (en Windows, 7 s
    en un comando muy largo). Si la carpeta no contiene ese nombre, basta con resolver la carpeta."""
    carpeta, nombre = os.path.split(p)
    raro = _WIN and (any(x in nombre for x in "~:") or nombre.endswith((".", " ")))  # otras formas de nombrar un archivo
    if not nombre or raro:
        return _N(os.path.realpath(p))
    if carpeta not in _CARPETAS:
        try:
            nombres = {x.casefold() if _WIN else x for x in os.listdir(carpeta or ".")}
        except (FileNotFoundError, NotADirectoryError):
            nombres = set()
        except OSError:  # no se puede listar: se consulta archivo por archivo
            nombres = None
        _CARPETAS[carpeta] = (os.path.realpath(carpeta), nombres)
    real, nombres = _CARPETAS[carpeta]
    if nombres is None or (nombre.casefold() if _WIN else nombre) in nombres:
        return _N(os.path.realpath(p))
    return _N(_P(real, nombre))


def _toca_controles(orden, cwd):
    """Devuelve la ruta de control afectada (o el repo) si el comando escribe en ella; si no, None."""
    escribe, git_escribe = _ESCRITURA.search(orden), _GIT_ESCRITURA.search(orden)
    if not (escribe or git_escribe):
        return None
    bases = [cwd] + [_absoluta(m, cwd) for m in re.findall(r"(?:^|[;&|(\s])cd\s+['\"]?([^\s'\";&|)]+)", orden)]
    candidatos = [c for c in dict.fromkeys(re.findall(r"[^\s'\"`;&|()<>=,]+", orden)) if not c.startswith("-")]
    for base in bases:
        for c in candidatos:
            p = _absoluta(c, base)
            for q in (p, _real(p)):
                if escribe and (_dentro(q, _CONTROLES) or _CONTROL_GENERICO.search(q)):
                    return p
                if git_escribe and _dentro(q, _REPOS_CONTROL):
                    return p
        if git_escribe and any(_dentro(q, _REPOS_CONTROL) for q in (base, _N(os.path.realpath(base)))):
            return base
    return None


# Secretos que el texto no siempre nombra completo (cd + nombre corto, o un comodín): se resuelven las rutas
_SECRETOS_RUTA = [_N(_P(_HOME, ".codex", "auth.json")), _N(_P(_HOME, ".claude", ".credentials.json"))]


def _toca_secretos(orden, cwd):
    """Ruta de secreto a la que apunta algún argumento (resuelto contra el cwd y los cd), o None."""
    bases = [cwd] + [_absoluta(m, cwd) for m in re.findall(r"(?:^|[;&|(\s])cd\s+['\"]?([^\s'\";&|)]+)", orden)]
    candidatos = [c for c in dict.fromkeys(re.findall(r"[^\s'\"`;&|()<>=,]+", orden)) if not c.startswith("-")]
    if "*/" in orden:  # comentario de bloque (JS, CSS, PHP, SQL): su apertura no es un comodín sobre la raíz
        candidatos = [c for c in candidatos if not re.fullmatch(r"/\*{1,2}|/\*+[^*/]*\*+/", c)]
    for base in bases:
        for c in candidatos:
            p = _absoluta(c, base)
            for q in (p, _real(p)):
                for s in _SECRETOS_RUTA:
                    if q == s or (any(x in q for x in "*?[") and fnmatch.fnmatchcase(s, q)):
                        return s
    return None

# --- Borrados y otras órdenes destructivas (2026-12-16). Familias tomadas de /careful de garrytan/gstack;
# código propio. Regla: lo que toca una ruta protegida se BLOQUEA; lo demás PREGUNTA. Pasan sin preguntar:
# borrar un archivo suelto, dentro del proyecto, en temporales o carpetas que se regeneran.
_ENVOLTORIOS = {"sudo", "doas", "command", "builtin", "nice", "ionice", "env", "time", "nohup", "exec", "xargs",
                "do", "then", "else", "{", "!", "&"}
_SHELLS = re.compile(r"^(ba|da|z|k|fi)?sh$|^(pwsh|powershell|cmd)$", re.I)
_BORRAR = {"rm", "remove-item", "ri", "del", "erase", "rd", "rmdir"}
_REGENERABLE_DENTRO = {"node_modules", "__pycache__", ".venv", "venv", ".cache", ".pytest_cache", ".ruff_cache",
                       ".mypy_cache", ".nuxt", ".next", ".output"}
_REGENERABLE_FINAL = {"dist", "build", "coverage", "target", "tmp", "temp", "out"}
_PROTEGIDA_I = re.compile(RUTAS_PROTEGIDAS.pattern, re.I)
_SQL = r"\b(psql|pgcli|mysql|mariadb|sqlite3?|sqlcmd)(\.exe)?\b"
_DESCARGA = r"(?i:\b(curl|wget|irm|iwr|invoke-restmethod|invoke-webrequest)(\.exe)?\b)"

DESTRUCTIVOS = [
    (r"\b(dropdb|dropuser)\b", "borrar una base de datos o un usuario de PostgreSQL"),
    (r"\bartisan\b" + S + r"(migrate:(fresh|refresh|reset)|db:wipe)\b", "artisan borra las tablas de la base configurada"),
    (r"\bgit\b" + S + r"\bworktree\s+remove\b" + S + r"(--force\b|\s-f\b)", "quitar un worktree con cambios sin guardar"),
    (r"\bgit\b" + S + r"\b(filter-branch|filter-repo)\b|\bgit\b" + S + r"\breflog\s+(expire|delete)\b"
     r"|\bgit\b" + S + r"\bgc\b" + S + r"--prune=(now|all)\b|\bgit\b" + S + r"\bupdate-ref\b" + S + r"\s-d\b",
     "reescribir el historial de git o perder commits recuperables"),
    (r"\b(docker|podman)\b" + S + r"\bprune\b|\b(docker|podman)\s+(container\s+)?rm\b" + S + r"(\s-[a-zA-Z]*f|--force\b)"
     r"|\b(docker|podman)\s+volume\s+rm\b", "borrar contenedores, imágenes o volúmenes"),
    (r"\b(docker|podman)(-compose|\s+compose)\b" + S + r"\bdown\b" + S + r"(\s-v\b|--volumes\b)",
     "compose down con -v borra los datos de los volúmenes"),
    (_DESCARGA + r"[^;\n]*\|\s*(sudo\s+)?((ba|da|z|fi)?sh\b|python3?(\s+-)?\s*($|[;&|\n])|(?i:iex|invoke-expression)\b)"
     r"|\b(ba|da|z|fi)?sh\b\s[^;\n]*(<\(|\$\()\s*(curl|wget)\b|\beval\b[^;\n]*\$\(\s*(curl|wget)\b",
     "ejecutar código descargado sin leerlo"),
    (r"(?i)(^|[\s;|&({])(iex|invoke-expression)(\s|\()", "Invoke-Expression ejecuta texto que no se puede revisar"),
    (r"(?i)\b(pwsh|powershell)(\.exe)?\b" + S + r"\s-(e|ec|en[a-z]*)\s+[\w+/=]{4,}", "PowerShell con un comando codificado"),
    (r"\bbase64\b" + S + r"(\s-d\b|\s-D\b|--decode\b)[^;\n]*\|\s*(sudo\s+)?(ba|da|z|fi)?sh\b", "ejecutar un comando codificado"),
    (r"\$\{?IFS\b" + r"\}?-", "comando armado con $IFS para esconderse"),
    (r"(?i)\[(system\.)?io\.(directory|file)\]::delete\b", "borrado con .NET desde PowerShell"),
]


def _sin_mensajes(orden):
    """Vacía los mensajes de `git commit -m '…'`: son texto, no órdenes. Conserva los que llevan $(…) o `…`."""
    def msg(m):
        t = m.group(3)
        return m.group(0) if t[0] == '"' and ("$(" in t or "`" in t) else m.group(1) + m.group(2) + "''"
    if not re.search(r"\bgit\b" + S + r"\bcommit\b", orden):
        return orden
    return re.sub(r"(\s(?:-[a-zA-Z]*m|--message))(\s+|=)('[^']*'|\"(?:[^\"\\]|\\.)*\")", msg, orden)


def _sin_documentos(orden):
    """Quita los documentos <<FIN que no van a un shell ni a SQL."""
    def doc(m):
        linea = orden[orden.rfind("\n", 0, m.start()) + 1:m.start()] + m.group("resto")
        usa = re.search(r"(^|[\s;|&(/])((ba|da|z|fi)?sh|ssh|pwsh|powershell)(\s|$)|" + _SQL, linea)
        return m.group(0) if usa else " " + m.group("resto") + "\n"
    return re.sub(r"<<-?\s*(['\"]?)(?P<fin>\w+)\1(?P<resto>[^\n]*)\n(.*?\n)??[ \t]*(?P=fin)(?=\s|$)", doc, orden, flags=re.S)


def _ordenes(orden, nivel=0):
    """Palabras de cada orden simple, respetando comillas y entrando en `bash -c '…'`, `cmd /c …` y `$(…)`."""
    lex = shlex.shlex(orden, posix=True, punctuation_chars=";&|()\n")
    lex.whitespace, lex.commenters, lex.whitespace_split = " \t\r", "", True
    actual, todas = [], []
    try:
        for t in lex:
            if t and set(t) <= set(";&|()\n"):
                todas.append(actual)
                actual = []
            else:
                actual.append(t)
        todas.append(actual)
    except ValueError:  # comillas sin cerrar: se parte sin respetarlas
        todas = [x.split() for x in re.split(r"[;&|()\n]+", orden)]
    for tok in todas:
        while tok and (tok[0] in _ENVOLTORIOS or re.match(r"^\w+=", tok[0])):
            era_xargs = tok[0] == "xargs"
            if re.match(r"^\w+=", tok[0]):
                yield tok[:1]
            con_valor = r"^-[nPIdLs]$" if era_xargs else r"^-[ugnC]$"  # opciones con valor aparte: xargs; sudo, nice
            tok = tok[1:]
            while tok and tok[0].startswith("-"):
                tok = tok[2:] if re.match(con_valor, tok[0]) else tok[1:]
        if not tok:
            continue
        cmd = re.sub(r"\.exe$", "", tok[0].rsplit("/", 1)[-1].lower())
        yield [cmd, *tok[1:]]
        if nivel >= 3:
            continue
        if _SHELLS.match(cmd):
            for i, t in enumerate(tok[1:], 1):
                if re.match(r"^(-[a-zA-Z]*c|/[ck]|-command)$", t, re.I) and tok[i + 1:]:
                    yield from _ordenes(" ".join(tok[i + 1:]) if cmd in ("cmd", "pwsh", "powershell") else tok[i + 1],
                                        nivel + 1)
                    break
        for t in tok[1:]:
            for m in re.finditer(r"\$\(([^()]*)\)|`([^`]*)`", t):
                yield from _ordenes(m.group(1) or m.group(2) or "", nivel + 1)


def _ruta_abs(t, base, valores):
    """Ruta absoluta con `/`, o None si depende de una variable que el comando no define."""
    t = re.sub(r"^(\$HOME|\$\{HOME\}|\$env:USERPROFILE|%USERPROFILE%|~)(?=/|$)", lambda m: _HOME.replace("\\", "/"), t,
               flags=re.I)
    t = re.sub(r"^(\$TMPDIR|\$\{TMPDIR\}|\$env:TE?MP|%TE?MP%)(?=/|$)", "/tmp", t, flags=re.I)
    m = re.match(r"^\$\{?(\w+)\}?(?=/|$)", t)
    if m and m.group(1) in valores:
        t = valores[m.group(1)] + t[m.end():]
    if "$" in t.split("/", 1)[0] or re.match(r"^%\w+%", t):
        return None
    if not re.match(r"^(/|[a-zA-Z]:(/|$))", t):
        if base is None:
            return None
        t = base.rstrip("/") + "/" + t
    unidad = re.match(r"^/([a-zA-Z])(?=/|$)", t)
    if unidad and _WIN:
        t = unidad.group(1) + ":" + t[2:]
    pre, resto = (t[:2], t[2:] or "/") if re.match(r"^[a-zA-Z]:", t) else ("", t)
    return pre + re.sub(r"^//+", "/", os.path.normpath(resto).replace("\\", "/"))


def _proyecto(cwd):
    """Raíz del proyecto: la que da Claude Code, la del repo git o el propio cwd."""
    p = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    d = p
    for _ in range(40):
        if not d:
            break
        if os.path.exists(_P(d, ".git")):
            p = d
            break
        if os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    return p.replace("\\", "/").rstrip("/")


def _dentro_de(p, raiz):
    if _WIN:
        p, raiz = p.casefold(), raiz.casefold()
    return p == raiz or p.startswith(raiz.rstrip("/") + "/")


def _juzgar(ruta, raiz):
    """'bloquear', 'preguntar' o None para el borrado recursivo de esa ruta."""
    if ruta is None:
        return "preguntar"
    casa = _HOME.replace("\\", "/").rstrip("/")
    en_casa = _dentro_de(ruta, casa)
    # También con la carpeta personal en una ruta poco común; y nunca algo que la contenga
    if _PROTEGIDA_I.match(ruta) or (en_casa and _PROTEGIDA_I.match("~" + ruta[len(casa):])) or _dentro_de(casa, ruta):
        return "bloquear"
    partes = [x.lower() for x in ruta.split("/") if x]
    if (re.match(r"^(/var)?/tmp/.", ruta) and not en_casa) or "/appdata/local/temp/" in ruta.lower() + "/":
        return None
    if set(partes) & _REGENERABLE_DENTRO or partes[-1] in _REGENERABLE_FINAL:
        return None
    if _dentro_de(ruta, raiz) and not _PROTEGIDA_I.match(raiz) and not _dentro_de(casa, raiz):
        resto = ruta[len(raiz):].strip("/")
        return "preguntar" if resto in ("", "*", ".git") else None
    return "preguntar"


def _borrado(orden, cwd):
    """(decisión, detalle) del borrado recursivo más grave del comando, o (None, '')."""
    raiz, base, valores = _proyecto(cwd), cwd.replace("\\", "/"), {}
    peor = (None, "")
    for tok in _ordenes(orden.replace("\\", "/")):
        cmd, args = tok[0], tok[1:]
        m = re.match(r"^(\w+)=(.*)$", cmd)
        if m:
            v = m.group(2)
            valores[m.group(1)] = "/tmp/x" if v.startswith(("$(mktemp", "`mktemp")) or v == "$" else v
            continue
        if cmd in ("cd", "pushd", "set-location", "sl"):
            destino = [a for a in args if not a.startswith("-") and a.lower() != "/d"]
            base = _ruta_abs(destino[0], base, valores) if destino else _HOME.replace("\\", "/")
            continue
        limpio, saltar = [], False
        for a in args:  # fuera las redirecciones y los valores de opciones de PowerShell
            if saltar:
                saltar = False
            elif re.match(r"^\d*[<>]+$", a) or re.match(r"^-(include|exclude|filter|erroraction|ea)$", a, re.I):
                saltar = True
            elif not re.match(r"^\d*[<>]", a):
                limpio.append(a)
        if cmd in _BORRAR:
            interr = [a for a in limpio if re.match(r"^/[sqfapu]$", a, re.I)]
            if cmd == "rm":
                interr = []
            opts = [a for a in limpio if a.startswith("-")]
            rec = any(a == "--recursive" or (re.match(r"^-[rRfivdI]+$", a) and "r" in a.lower())
                      or re.match(r"^-r(e(c(u(r(s(e)?)?)?)?)?)?(:\$true)?$", a, re.I) for a in opts) \
                or any(a.lower() == "/s" for a in interr)
            if not rec:
                continue
            rutas = [y for a in limpio if a not in opts and a not in interr for y in a.split(",") if y]
        elif cmd == "rsync":
            if not any(a.startswith("--delete") for a in limpio) or any(
                    a == "--dry-run" or re.match(r"^-[a-zA-Z]*n", a) for a in limpio):
                continue
            rutas = [a for a in limpio if not a.startswith("-")][-1:]
            if rutas and re.match(r"^[^/]{2,}:", rutas[0]):
                peor = ("preguntar", f"rsync --delete en {rutas[0]}") if peor[0] is None else peor
                continue
        else:
            continue
        for t in rutas or [None]:
            que = _juzgar(_ruta_abs(t, base, valores), raiz) if t else "preguntar"
            if que == "bloquear":
                return que, f"{cmd} recursivo sobre {t}"
            if que and peor[0] is None:
                peor = (que, f"{cmd} recursivo " + (f"sobre {t}" if t else "sobre lo que llega por la tubería")
                        + ", fuera de temporales y del proyecto, o el proyecto entero")
    return peor


def _sql_destructivo(orden):
    if not re.search(_SQL.replace(r"\b", B), orden, re.I):
        return None
    if re.search(r"(?i)(?<!\w)drop\s+(table|database|schema|view|materialized|role|user|owned|type|function|sequence|index)(?!\w)"
                 r"|(?<!\w)truncate\s+(table\s+)?[\w\"]", orden):
        return "SQL que borra tablas, esquemas o todos sus datos"
    for m in re.finditer(r"(?is)(?<!\w)(delete\s+from\s+[\w\".]+|update\s+[\w\".]+\s+set\s)([^;]*)", orden):
        if not re.search(r"(?i)(?<!\w)where(?!\w)", m.group(2)):
            return "DELETE o UPDATE sin WHERE: afecta toda la tabla"
    return None


def _destructivo(orden):
    for patron, m in DESTRUCTIVOS:
        if re.search(patron.replace(r"\b", B), orden):
            return m
    return _sql_destructivo(orden)



def _pregunta(orden):
    for patron, m in PREGUNTAS:
        if re.search(patron.replace(r"\b", B), orden):
            return m
    return None


def main():
    try:
        datos = json.load(sys.stdin)
        orden = datos.get("tool_input", {}).get("command", "")
        if not isinstance(orden, str) or "\0" in orden:
            raise ValueError("command no es texto")
    except Exception as exc:  # entrada ilegible: se bloquea (fail-closed)
        print(f"guard-bash: entrada de hook ilegible ({exc}); se bloquea por seguridad.", file=sys.stderr)
        return 2

    completa = orden
    cwd = datos.get("cwd") if isinstance(datos.get("cwd"), str) else os.getcwd()
    try:
        orden = _sin_mensajes(orden)
        ejecutable = _sin_documentos(orden)
        borrado, detalle = _borrado(ejecutable, cwd)
        otro = detalle or _destructivo(ejecutable)
    except Exception as exc:  # un fallo del análisis nunca deja pasar en silencio
        borrado, detalle, otro = None, "", f"no se pudo analizar el comando ({type(exc).__name__})"
    motivo = _recursivo_sobre_protegida(completa) or (detalle if borrado == "bloquear" else None)
    if not motivo and _toca_secretos(completa, cwd):
        motivo = "acceso a un archivo o directorio de secretos"
    if not motivo and SECRETO_PROYECTO.search(orden):
        motivo = "acceso a un archivo de secretos del proyecto (.env, token o credenciales)"
    if not motivo:
        for patron, m in PATRONES:
            if re.search(patron.replace(r"\b", B), completa):  # lo que se bloquea, siempre sobre el texto entero
                motivo = m
                break
    if motivo:
        print(
            f"BLOQUEADO por guard-bash: {motivo}. No lo reintentes con otra forma del comando. "
            "Explica al usuario que quieres hacer, el riesgo y la reversa, y muestrale el comando "
            "exacto para que lo ejecute el en su terminal si lo decide.",
            file=sys.stderr,
        )
        return 2
    ruta = _toca_controles(orden, cwd)
    razon = (f"el comando parece modificar un control de Claude Code ({ruta})" if ruta
             else _pregunta(orden) or otro)
    salida = {}
    if razon:
        salida["hookSpecificOutput"] = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": f"guard-bash: {razon}. Confirma que quieres hacerlo.",
        }
    if not _REPO_CFG:  # degradado, no bloqueado: aviso en stderr y en el mensaje que ve el usuario
        print(_AVISO_SIN_REPO, file=sys.stderr)
        salida["systemMessage"] = _AVISO_SIN_REPO
    if salida:
        print(json.dumps(salida))
    return 0


if __name__ == "__main__":
    sys.exit(main())
