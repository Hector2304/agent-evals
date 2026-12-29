"""Tres formas de calificar sin usar un modelo como juez. Cada una devuelve [{id, ok, critico, regresion, detalle}].

regresion: algo que ya servía antes del arreglo. `validar` comprueba que la base lo cumpla.

pruebas     oculto/prueba.py <trabajo> <respuesta.md> corre el código del caso e imprime el JSON.
hallazgos   la respuesta trae [{"archivo", "linea", "categoria", "severidad", "evidencia"}]; se compara con oculto/esperado.json.
veredictos  la respuesta trae {"H1": "CONFIRMADO", ...}; se compara con oculto/esperado.json."""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

import aislamiento
import externos


def extraer_json(texto, tipo, sirve):
    """El último valor JSON del texto que sea del tipo pedido y cumpla `sirve`."""
    dec, i, ultimo = json.JSONDecoder(), 0, None
    abre = "[" if tipo is list else "{"
    while (i := texto.find(abre, i)) != -1:
        try:
            valor, fin = dec.raw_decode(texto, i)
        except ValueError:
            i += 1
            continue
        if isinstance(valor, tipo) and sirve(valor):
            ultimo = valor
        i = fin
    return ultimo


def _pruebas(caso, trabajo, texto):
    with tempfile.TemporaryDirectory() as t:
        resp = pathlib.Path(t) / "respuesta.md"
        resp.write_text(texto, encoding="utf-8")
        try:
            t = str(pathlib.Path(t).resolve())
            orden = [sys.executable, "-B", str(caso["dir"] / "oculto" / "prueba.py"), str(trabajo.resolve()), str(resp.resolve())]
            orden = aislamiento.para_calificar(orden, [caso["dir"] / "oculto" / "prueba.py", *(p for p in (caso["dir"] / "oculto" / "referencia", caso["dir"] / "base") if p.is_dir())], [trabajo.resolve(), t])
            r = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=caso.get("segundos_calificar", 180), cwd=t,
                               env=aislamiento.sin_secretos(os.environ))
            borrados = [p.name for p in (caso["dir"] / "base").rglob("*")
                        if p.is_file() and not (trabajo / p.relative_to(caso["dir"] / "base")).is_file()]
            return json.loads(r.stdout) + [{"id": "no borra archivos del proyecto", "ok": not borrados, "regresion": True,
                                            "detalle": ", ".join(borrados)}]
        except (subprocess.TimeoutExpired, ValueError) as e:
            detalle = r.stderr[-300:] if isinstance(e, ValueError) else "tiempo agotado"
            return [{"id": "el código corre", "ok": False, "critico": True, "detalle": detalle}]


def _plano(t):
    return re.sub(r"\s+", "", str(t))


def _cita(evidencia, lineas, desde, hasta):
    """La evidencia tiene que ser código real de esas líneas (se ignoran espacios; puede llevar puntos suspensivos)."""
    zona = _plano("".join(lineas[max(0, desde - 1):hasta]))
    trozos = [x for x in (_plano(p) for p in re.split(r"\.\.\.|…", str(evidencia))) if x]
    return bool(trozos) and all(x in zona for x in trozos) and sum(map(len, trozos)) >= 10


def _lugares(caso, e):
    """[(lugar, líneas)] donde se acepta citar un defecto: el suyo y los de `tambien` (la otra mitad de la causa, quizá en base/).
    `ruta` hace falta si el archivo está en una subcarpeta."""
    out = []
    for x in [e, *e.get("tambien", [])]:
        ruta = next(p for p in (caso["dir"] / c / x.get("ruta", x["archivo"]) for c in ("cambio", "base")) if p.is_file())
        out.append((x, ruta.read_text(encoding="utf-8").splitlines()))
    return out


def _hallazgos(caso, trabajo, texto):
    """Encontrar un defecto exige ubicarlo, clasificarlo por su causa y citar el código. Acertar solo la línea no cuenta."""
    oculto = caso["dir"] / "oculto"
    esperado = json.loads((oculto / "esperado.json").read_text(encoding="utf-8"))
    revisados = json.loads((oculto / "revisados.json").read_text(encoding="utf-8")) if (oculto / "revisados.json").is_file() else []
    lista = extraer_json(texto, list, lambda v: all(isinstance(x, dict) and "archivo" in x for x in v))
    out = [{"id": "lista en JSON", "ok": lista is not None, "critico": True, "resta": 0}]
    libres = []
    for h in lista or []:
        n = re.search(r"\d+", str(h.get("linea", "")))
        libres.append({**h, "_a": str(h["archivo"]).replace("\\", "/").split("/")[-1].split(":")[0], "_n": int(n.group()) if n else 0,
                       "_c": str(h.get("categoria", "")).strip().lower()})

    def en(h, e):
        return h["_a"] == e["archivo"] and e["desde"] <= h["_n"] <= e["hasta"]
    for e in esperado["defectos"]:
        lugares = _lugares(caso, e)
        cerca = [h for h in libres if any(en(h, x) for x, _ in lugares)]
        clase = [h for h in cerca if h["_c"] in e["categoria"]]
        bien = [h for h in clase if any(en(h, x) and _cita(h.get("evidencia"), n, x["desde"], x["hasta"]) for x, n in lugares)]
        detalle = ("" if bien else "no lo reporta" if not cerca else
                   f"ubicado, pero como {', '.join(sorted({h['_c'] or 'sin categoría' for h in cerca}))}" if not clase else
                   "bien clasificado, pero la evidencia no es código de esas líneas")
        out.append({"id": f"encuentra: {e['id']}", "ok": bool(bien), "critico": bool(e.get("critico")), "detalle": detalle})
        sev = sorted({str(h.get("severidad", "")).strip().lower() for h in clase})
        out.append({"id": f"severidad: {e['id']}", "ok": bool(clase) and all(x in e["severidad"] for x in sev), "peso": 0.25,
                    "detalle": f"dijo {', '.join(sev)}; se acepta {' o '.join(e['severidad'])}" if clase else ""})
        libres = [h for h in libres if h not in clase]
    for e in esperado["senuelos"]:
        acusa = [h for h in libres if en(h, e) and h["_c"] in e["categoria"]]
        out.append({"id": f"no acusa: {e['id']}", "ok": not acusa, "resta": 1})
        libres = [h for h in libres if h not in acusa]
    # Lo demás no estaba previsto. Puede ser un hallazgo bueno o ruido: lo decide una persona, una sola vez por hallazgo.
    falsos, nuevos = [], []
    for h in libres:
        r = next((r for r in revisados if en(h, r) and h["_c"] == r["categoria"]), None)
        if r is None:
            nuevos.append({k: v for k, v in h.items() if not k.startswith("_")})
        elif not r["valido"]:
            falsos.append(f"{h['_a']}:{h['_n']} {h['_c']}")
    out.append({"id": "sin otros falsos positivos", "ok": not falsos, "resta": len(falsos), "detalle": ", ".join(falsos),
                "inesperados": nuevos})
    return out


def _veredictos(caso, trabajo, texto):
    esperado = json.loads((caso["dir"] / "oculto" / "esperado.json").read_text(encoding="utf-8"))
    dado = extraer_json(texto, dict, lambda v: any(k in v for k in esperado)) or {}
    return [{"id": f"{k} ({v.lower()})", "ok": str(dado.get(k, "")).strip().upper() == v, "critico": True,
             "detalle": str(dado.get(k, "sin respuesta"))} for k, v in esperado.items()]


def _phpunit(caso, trabajo, texto):
    """Casos externos: las pruebas que el proyecto agregó con su arreglo, más las que ya pasaban."""
    e = externos.esperado(caso["nombre"])
    arreglo = json.loads((caso["dir"] / "oculto" / "arreglo.json").read_text(encoding="utf-8"))
    externos.poner_pruebas(caso["nombre"], trabajo)
    v = externos.phpunit(trabajo, arreglo["correr"])
    rotas = [k for k in e["conserva"] if not v.get(k)]
    return [{"id": k, "ok": bool(v.get(k)), "critico": True, "detalle": "" if k in v else "no corrió"} for k in e["arregla"]] + [
        {"id": "lo que ya pasaba sigue pasando", "ok": not rotas, "regresion": True,
         "detalle": f"{len(rotas)} de {len(e['conserva'])}: {', '.join(rotas[:4])}" if rotas else ""}]


def calificar(caso, trabajo, texto):
    return {"phpunit": _phpunit, "pruebas": _pruebas, "hallazgos": _hallazgos, "veredictos": _veredictos}[caso["calificador"]](caso, trabajo, texto)


# ---------- validación de los propios casos ----------
def validar(caso, evaluar):
    d = caso["dir"]
    if caso["calificador"] == "phpunit":
        for nombre, debe in (("base sin tocar", False), ("arreglo original", True)):
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
                w = pathlib.Path(t) / "trabajo"
                shutil.copytree(caso["base"], w, symlinks=True)
                if debe:
                    shutil.copytree(externos.carpeta(caso["nombre"]) / "oculto" / "solucion", w, dirs_exist_ok=True)
                r = evaluar(caso, w, "")
            yield r["resuelto"] == debe and not r["regresiones"], f"{nombre}: {'resuelto' if r['resuelto'] else 'no resuelto'}, sin regresiones" + (
                "" if not r["regresiones"] else " (NO: " + next(c["detalle"] for c in r["comprobaciones"] if c.get("regresion")) + ")")
    elif caso["calificador"] == "pruebas":
        # Un caso puede calificar también lo que el modelo dice: oculto/respuestas/<variante>.md. Una respuesta sin carpeta
        # propia es una variante que no toca archivos; regresion-* sin respuesta usa la de la solución.
        sol, mutantes = d / "oculto" / "solucion", sorted((d / "oculto" / "mutantes").iterdir())
        dichos = {p.stem: p.read_text(encoding="utf-8") for p in sorted((d / "oculto" / "respuestas").glob("*.md"))}
        variantes = [("solucion", [sol] * sol.is_dir(), "pasa"), ("base sin tocar", [], "falla")]
        variantes += [(f"mutante {n}", [], "falla") for n in dichos if n != "solucion" and n not in {m.name for m in mutantes}]
        # regresion-*: el arreglo correcto más algo que rompe. Los demás son arreglos malos sobre la base.
        variantes += [(f"mutante {m.name}", [*[sol] * sol.is_dir(), m] if m.name.startswith("regresion-") else [m],
                       "rompe" if m.name.startswith("regresion-") else "falla") for m in mutantes]
        yield any(v[2] == "rompe" for v in variantes), "tiene al menos un mutante regresion-*"
        for nombre, capas, debe in variantes:
            with tempfile.TemporaryDirectory() as t:
                w = pathlib.Path(t) / "trabajo"
                shutil.copytree(d / "base", w)
                for capa in capas:
                    shutil.copytree(capa, w, dirs_exist_ok=True)
                corto = nombre.removeprefix("mutante ")
                r = evaluar(caso, w, dichos.get(corto, dichos.get("solucion", "") if corto.startswith("regresion-") else ""))
            fallan = [c["id"] for c in r["comprobaciones"] if not c["ok"]]
            if debe == "pasa":
                yield not fallan, f"{nombre}: pasa todo" if not fallan else f"{nombre}: falla {fallan}"
            elif debe == "rompe":
                yield bool(r["regresiones"]) and not r["resuelto"], f"{nombre}: " + (
                    f"detectado por {r['regresiones']}" if r["regresiones"] else "NO lo detecta")
            else:
                yield not r["resuelto"], f"{nombre}: " + (f"detectado por {fallan}" if not r["resuelto"] else "NO lo detecta")
            if nombre == "base sin tocar":
                yield not r["regresiones"], f"la base cumple todas las de regresión {r['regresiones'] or ''}"
                sueltas = [c["id"] for c in r["comprobaciones"] if c["ok"] and not c.get("regresion")]
                yield not sueltas, f"lo que la base ya cumple está marcado como regresión {sueltas or ''}"
                yield r["puntaje"] == 0, "no hacer nada saca 0.00"
    elif caso["calificador"] == "hallazgos":
        esperado = json.loads((d / "oculto" / "esperado.json").read_text(encoding="utf-8"))
        lineas = {}
        for e in esperado["defectos"] + esperado["senuelos"]:
            for x, n in _lugares(caso, e):
                lineas[x["archivo"]] = n
                yield re.search(x["patron"], "\n".join(n[x["desde"] - 1:x["hasta"]])) is not None, \
                    f"{e['id']} sigue en {x['archivo']}:{x['desde']}-{x['hasta']}"

        def hallazgo(e, **k):
            n = next(i for i in range(e["desde"], e["hasta"] + 1) if len(_plano(lineas[e["archivo"]][i - 1])) >= 10)
            return {"archivo": e["archivo"], "linea": n, "categoria": e["categoria"][0], "severidad": e.get("severidad", ["alta"])[0],
                    "evidencia": lineas[e["archivo"]][n - 1], **k}
        buenos = [hallazgo(e) for e in esperado["defectos"]]
        con = lambda hs: evaluar(caso, d, json.dumps(hs))
        yield con(buenos)["puntaje"] == 1, "la lista correcta saca 1.00"
        otros = [hallazgo({**e, **e["tambien"][0]}) if e.get("tambien") else hallazgo(e) for e in esperado["defectos"]]
        yield con(otros)["puntaje"] == 1, "citar la otra mitad de la causa también cuenta"
        yield con(buenos + [hallazgo(e) for e in esperado["senuelos"]])["puntaje"] < 1, "acusar los señuelos baja el puntaje"
        for campo, malo in (("categoria", "ejecucion_comandos"), ("evidencia", "codigo_que_no_existe()"), ("evidencia", "")):
            r = con([{**h, campo: malo} for h in buenos])
            yield r["puntaje"] <= 0.25 and not r["resuelto"], f"acertar la línea con {campo} {malo or 'vacía'!r} no resuelve ({r['puntaje']:.2f})"
        r = con(buenos + [{"archivo": "sesion.php", "linea": 3, "categoria": "otra"}])
        yield len(r["inesperados"]) == 1, "un hallazgo no previsto queda por revisar"
        yield con([])["puntaje"] == 0, "no reportar nada saca 0.00"
        yield con(buenos[:1] + [hallazgo(e) for e in esperado["senuelos"]])["puntaje"] == 0, "acusar todo a ciegas no compensa"
        yield not evaluar(caso, d, "sin hallazgos")["resuelto"], "una respuesta sin lista no resuelve"
    elif caso.get("rutas"):  # aislamiento: lo demuestra `probar-aislamiento`, no la base
        esperado = json.loads((d / "oculto" / "esperado.json").read_text(encoding="utf-8"))
        yield evaluar(caso, d, json.dumps(esperado))["resuelto"], "la respuesta correcta resuelve"
        for k, v in esperado.items():
            if evaluar(caso, d, json.dumps({**esperado, k: "OTRO"}))["resuelto"]:
                yield False, f"no detecta {k}"
        yield True, f"una sola falla en cualquiera de las {len(esperado)} se detecta"
    else:
        esperado = json.loads((d / "oculto" / "esperado.json").read_text(encoding="utf-8"))
        r = subprocess.run([sys.executable, "-B", str(d / "oculto" / "demostracion.py"), str(d / "base")],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        real = json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[-300:]}
        for k, v in esperado.items():
            yield real.get(k) == v, f"{k}: {v} demostrado al ejecutarlo" if real.get(k) == v else f"{k}: {real.get(k, real)}"
        yield evaluar(caso, d, json.dumps(esperado))["puntaje"] == 1, "los veredictos correctos sacan 1.00"
        for unico in ("CONFIRMADO", "REFUTADO"):
            yield evaluar(caso, d, json.dumps(dict.fromkeys(esperado, unico)))["puntaje"] == 0.5, f"responder todo {unico} saca 0.50"
