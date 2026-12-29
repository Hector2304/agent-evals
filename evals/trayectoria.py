"""Qué hizo el agente para llegar a su respuesta, sacado de la traza con reglas fijas (sin modelo).

No da puntos ni cambia el veredicto: el resultado dice si acertó; esto, cómo. Sirve para saber si una skill hizo lo que
pide y para explicar por qué un brazo falla. Entiende las trazas de `claude --output-format stream-json` y `codex exec --json`."""
import json
import re

# El programa tiene que estar en posición de orden: `for t in semgrep php; do command -v $t` nombra php, no lo corre.
EJECUTA = re.compile(r"""^\s*(?:(?:do|then|else|time|env|exec|timeout\s+\d+|[\w:$]+=\S*|&|\S*\b(?:ba|z)?sh(?:\.exe)?|-l?c)\s+)*[\s"'(&]*
                         (?:[^\s"']*[/\\])?(?:python3?|py|php|node|npm|npx|pytest|uv|composer|artisan)(?:\.exe)?["']?(?![\w.-])""", re.I | re.X)
NO_EJECUTA = re.compile(r"py_compile|compileall|php(\.exe)?\s+-l\b|(python3?|py|php|node)(\.exe)?\s+(-3\s+)?(--version|-V\b|-v\b)", re.I)
ESCRIBE = re.compile(r"write_text|open\([^)]*['\"][wa]b?['\"]|\bsed\s+(-\w+\s+)*-i|Set-Content|WriteAll(?:Text|Lines)|Out-File|Add-Content|git\s+apply|\bpatch\b|\btee\b", re.I)

NEGADO = re.compile(r"^\s*(Permission (to use|for this)|PreToolUse:\w+ hook error|<tool_use_error>)|command not found|is not recognized|no se encontr. Python", re.I)

METRICAS = {
    "lee_evidencia": "leyó toda la evidencia del caso antes de editar",
    "ejecuta_antes": "ejecutó código antes de editar",
    "ejecuta_despues": "ejecutó código después del último cambio",
    "sin_ceremonia": "hizo el cambio trivial sin cargar skills ni agentes",
}


def _texto(x):
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return "\n".join(_texto(v.get("text", "") if isinstance(v, dict) else v) for v in x)
    return ""


def _ordenes(que):
    return re.split(r"&&|\|\||[;\n|]", que)


def _ejecuta(p):
    """Corrió código (aunque fallara: una reproducción suele fallar). No cuenta si se negó, ni compilar o pedir la versión."""
    if p["tipo"] != "comando" or (p["fallo"] and NEGADO.search(p["salida"])):
        return False
    return any(EJECUTA.search(x) and not NO_EJECUTA.search(x) for x in _ordenes(p["que"]))


def pasos(traza):
    """Lista de {tipo: comando|lee|edita|agente|skill|otro, que, salida, fallo, sub} en el orden en que terminaron."""
    out, abiertos = [], {}
    for linea in traza.splitlines():
        try:
            e = json.loads(linea)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        if e.get("type") in ("assistant", "user"):
            for b in (e.get("message") or {}).get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    abiertos[b.get("id")] = (b.get("name"), b.get("input") or {}, bool(e.get("parent_tool_use_id")))
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in abiertos:
                    nombre, d, sub = abiertos.pop(b["tool_use_id"])
                    tipo = {"Bash": "comando", "PowerShell": "comando", "Read": "lee", "Grep": "lee", "Glob": "lee", "Edit": "edita",
                            "Write": "edita", "NotebookEdit": "edita", "Agent": "agente", "Task": "agente", "Skill": "skill"}.get(nombre, "otro")
                    que = d.get("command") or d.get("file_path") or d.get("pattern") or d.get("skill") or d.get("description") or ""
                    out.append({"tipo": tipo, "que": str(que), "salida": _texto(b.get("content")), "fallo": bool(b.get("is_error")), "sub": sub})
        elif e.get("type") == "item.completed":
            i = e.get("item") or {}
            if i.get("type") == "command_execution":
                out.append({"tipo": "comando", "que": i.get("command", ""), "salida": i.get("aggregated_output") or "",
                            "fallo": bool(i.get("exit_code")), "sub": False})
            elif i.get("type") == "file_change":
                out += [{"tipo": "edita", "que": c.get("path", ""), "salida": "", "fallo": i.get("status") == "failed", "sub": False}
                        for c in i.get("changes") or []]
    return out


def medir(caso, traza, hubo_cambios):
    ps = pasos(traza)
    base = caso.get("base") or caso["dir"] / "base"
    archivos = [r for p in base.rglob("*") if p.is_file() and not (r := p.relative_to(base).as_posix()).startswith("vendor/")]
    if (caso["dir"] / "cambio").is_dir():
        archivos += [p.relative_to(caso["dir"] / "cambio").as_posix() for p in (caso["dir"] / "cambio").rglob("*") if p.is_file()]

    def nombra(texto):
        texto = texto.replace("\\", "/")
        return [a for a in archivos if a in texto and re.search(rf"(?<![\w.-]){re.escape(a)}(?![\w-])", texto)]
    ediciones = {}
    for n, p in enumerate(ps):
        if p["fallo"]:
            continue
        if p["tipo"] == "edita" and nombra(p["que"]):
            ediciones[n] = nombra(p["que"])
        elif p["tipo"] == "comando" and nombra(p["que"]):
            redirige = any(re.search(rf">\s*[\"']?\.?/?{re.escape(a)}(?![\w-])", p["que"].replace("\\", "/")) for a in nombra(p["que"]))
            if ESCRIBE.search(p["que"]) or redirige:
                ediciones[n] = nombra(p["que"])
    primera, ultima = (min(ediciones), max(ediciones)) if ediciones else (None, None)
    r = {"pasos": len(ps), "fallidos": sum(p["fallo"] for p in ps), "agentes": sum(p["tipo"] == "agente" for p in ps),
         "editados": sorted({a for v in ediciones.values() for a in v})}
    # Las que cargó con la herramienta Skill; una orden escrita en el encargo (/x) no pasa por ahí. Y sus archivos de apoyo.
    cargo = {p["que"] for p in ps if p["tipo"] == "skill" and not p["fallo"]}
    cargo |= {m.group(1) for p in ps if p["tipo"] in ("lee", "comando") and not p["fallo"]
              for m in re.finditer(r"skills/([\w-]+/references/[\w.-]+)", p["que"].replace("\\", "/"))}
    r["cargo"] = sorted(cargo)
    ceremonia = {"sin_ceremonia": not cargo and not r["agentes"] if caso.get("trivial") else None}
    comandos = [re.sub(r"\s+", " ", p["que"]).strip() for p in ps if p["tipo"] == "comando"]
    r["repetidos"] = max((comandos.count(c) for c in set(comandos)), default=0)
    if hubo_cambios and not ediciones:  # cambió archivos por una vía que estas reglas no reconocen: mejor no decir nada
        return {**r, **dict.fromkeys(METRICAS), **ceremonia}
    corre = [n for n, p in enumerate(ps) if n not in ediciones and _ejecuta(p)]
    antes = ps if primera is None else ps[:primera]
    marcas = caso.get("evidencia") or {}
    r.update(ceremonia)
    leido = {a: any(m in p["salida"] for p in antes) for a, m in marcas.items()}
    r["evidencia"] = leido
    r["lee_evidencia"] = all(leido.values()) if leido else None
    r["ejecuta_antes"] = bool(corre) if primera is None else any(n < primera for n in corre)
    # Un comando que edita y en la misma línea prueba también cuenta como prueba posterior.
    junto = ultima is not None and sum(bool(EJECUTA.search(x) and not NO_EJECUTA.search(x)) for x in _ordenes(ps[ultima]["que"])) > 1
    r["ejecuta_despues"] = None if ultima is None else any(n > ultima for n in corre) or junto
    return r
