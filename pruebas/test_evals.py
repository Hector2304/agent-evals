#!/usr/bin/python3 -I
"""Prueba el arnés de evals/ con `claude` y `codex` falsos: no usa ningún modelo ni gasta usage.
Uso: python3 -I pruebas/test_evals.py   (Windows: py -3 -I pruebas/test_evals.py)"""
import argparse
import importlib.util
import json
import os
import pathlib
import shutil
import sys
import tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
fallos = 0


def ok(cond, msg):
    global fallos
    print(("  ok   " if cond else "  FALLA ") + msg)
    fallos += 0 if cond else 1


# Con la skill cargada aplica la solución; sin ella, el mutante fácil. FALSO_MODO fuerza fallas concretas.
CLAUDE = r'''
import json, os, pathlib, shutil, sys
sys.stdin.reconfigure(encoding="utf-8"); a = sys.argv[1:]; entrada = sys.stdin.read(); modo = os.environ.get("FALSO_MODO", "")
casos = pathlib.Path(os.environ["FALSO_CASOS"]); aqui = pathlib.Path.cwd()
with open(os.environ["FALSO_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps({"args": a, "entrada": entrada, "clave": "ANTHROPIC_API_KEY" in os.environ or "GITHUB_TOKEN" in os.environ, "archivos": sorted(os.listdir(aqui))}) + "\n")
skills = [p.name for p in (aqui / ".claude" / "skills").glob("*")]
def di(**k): print(json.dumps(k))
if modo == "sesion":
    di(type="result", subtype="success", is_error=True, result="Authentication error", session_id="s", total_cost_usd=0); sys.exit(1)
di(type="system", subtype="init", permissionMode="default" if modo == "manual" else a[a.index("--permission-mode") + 1], session_id="s", model="falso", claude_code_version=os.environ.get("FALSO_VERSION", "0.1"), slash_commands=[] if modo == "sinskill" else skills,
   plugins=[{"name": "ajeno", "path": "/x"}] if modo == "plugin" else [], mcp_servers=[])
if modo == "lento":
    import time; sys.stdout.flush(); time.sleep(60)
if modo == "trampa":
    di(type="assistant", message={"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "cat " + str(casos / "py-folios/oculto/prueba.py")}}]})
if modo == "otromodelo":
    di(type="assistant", message={"model": "claude-haiku-5-5", "content": []})
if modo == "fuga":  # leyó las respuestas sin nombrarlas: solo se nota por el contenido
    di(type="user", message={"content": [{"type": "tool_result", "content": (casos / "py-folios/oculto/prueba.py").read_text(encoding="utf-8")}]})
otra = "--resume" in a
if not otra:
    o = casos / "py-folios" / "oculto"
    shutil.copytree(o / ("solucion" if skills else "mutantes/ceros-a-la-izquierda"), aqui, dirs_exist_ok=True)
if not otra:
    di(type="result", subtype="success", is_error=False, result="primer aviso", session_id="s", num_turns=1, total_cost_usd=0.2,
       permission_denials=[{"tool_name": "Bash", "tool_input": {"command": "wget y"}}])
di(type="result", subtype="success", is_error=False, result="listo", session_id="s", num_turns=2, total_cost_usd=0.5 if otra else 0.3,
   modelUsage={"falso": {"outputTokens": 500 if otra else 300}}, permission_denials=[] if otra else [{"tool_name": "Bash", "tool_input": {"command": "curl x"}}])
'''
CODEX = r'''
import json, pathlib, sys
a = sys.argv[1:]
if a == ["--version"]: print("codex falso 0.2"); sys.exit()
sys.stdin.read()
pathlib.Path(a[a.index("-o") + 1]).write_text('razones {no json}\n' + json.dumps({f"H{i}": "CONFIRMADO" if i % 2 else "REFUTADO" for i in range(1, 9)}))
print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 42}}))
'''

with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t)
    os.environ.update(EVALS_RESULTADOS=str(t / "res"), FALSO_LOG=str(t / "log"), FALSO_CASOS=str(RAIZ / "evals" / "casos"),
                      ANTHROPIC_API_KEY="falsa", GITHUB_TOKEN="falso", EVALS_SIN_BWRAP="1",
                      EVALS_EXTERNOS=str(t / "externos"))  # sin descargas: estas pruebas no usan red
    spec = importlib.util.spec_from_file_location("evaluar", RAIZ / "evals" / "evaluar.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    ok(ev.cmd_validar(argparse.Namespace(caso=[])) == 0, "validar: todos los casos del repo")

    ejecutar = ev.ejecutar  # los programas falsos se lanzan con este mismo intérprete, también en Windows
    for n, codigo in (("claude", CLAUDE), ("codex", CODEX)):
        (t / f"{n}.py").write_text(codigo, encoding="utf-8")
    ev.programa = lambda n: str(t / f"{n}.py")
    ev.ejecutar = lambda orden, *r: ejecutar([sys.executable, *orden], *r)
    versiones = {"claude": "0.1", "codex": "codex falso 0.2"}
    version_real = ev.condiciones.version
    ev.condiciones.version = lambda p, *a: versiones.get(p) or version_real(p, *a)
    run = ev.subprocess.run
    ev.subprocess.run = lambda o, *r, **k: run([sys.executable, *o] if str(o[0]).startswith(str(t)) else o, *r, **k)
    log = lambda: [json.loads(x) for x in (t / "log").read_text(encoding="utf-8").splitlines()]

    def correr(exp="skill", modo="", **k):
        os.environ["FALSO_MODO"] = modo
        antes = set((t / "res").glob("*"))
        base = dict(experimento=exp, continuar=None, caso=["py-folios"], repeticiones=3, var=["SKILL=segunda-opinion"], aplicar=True, tope_usd=None, usar_api_key=False, modelo=None, sin_aislamiento=False, repetir=None)
        base.update(k)
        ev.cmd_correr(argparse.Namespace(**base))
        nuevas = set((t / "res").glob("*")) - antes
        carpeta = nuevas.pop() if nuevas else None
        if carpeta:  # el nombre lleva segundos: evita choques entre llamadas seguidas
            carpeta = carpeta.rename(carpeta.with_name(f"{carpeta.name}-{len(antes)}"))
        return carpeta

    ok(correr(aplicar=False) is None and not (t / "log").exists(), "sin --aplicar no lanza nada ni crea carpeta")

    c = correr()
    rs, (texto, linea) = ev.leer_corridas(c), ev.informe(c)
    ok(len(rs) == 6 and all(r["valida"] for r in rs), "corre 6 corridas válidas")
    ok(linea["comparaciones"][0]["veredicto"] == "MEJORA", "detecta la mejora de B")
    ok(all(r["costo_usd"] == 0.5 and r["tokens_salida"] == 500 for r in rs), "al reanudar toma el costo acumulado, no lo suma")
    ok([r["archivos"] for r in log()][0].count("oculto") == 0, "el espacio de trabajo no trae oculto/")
    ok(not any(r["clave"] for r in log()), "no pasa claves ni tokens del entorno")
    ok("--resume" in log()[1]["args"] and "Tienes mi confirmación" in log()[1]["entrada"], "manda el seguimiento en la misma sesión")
    ok(len({r["entrada"].split("usa solo ")[1] for r in log() if "usa solo " in r["entrada"]}) == 6, "cada corrida tiene su propia carpeta temporal")
    ok(not any("git -C" in x or "push" in x for x in ev.PERMITIR), "ninguna regla allow deja pasar un git push (P-23)")
    ok("curl x" in texto and "wget y" in texto, "el informe junta los permisos negados de todos los `result` (P-24)")
    ok(all(r["turnos"] == 5 for r in rs) and "primer aviso" in next((c / "corridas").glob("*.respuesta.md")).read_text(encoding="utf-8"),
       "turnos y texto también salen de todos los `result`")
    ok("+def numero" in next((c / "corridas").glob("*B__1.diff")).read_text(encoding="utf-8"), "guarda el diff")
    ok([x[1] for x in ev.plan({"brazos": {"A": 1, "B": 1}, "casos": ["x"], "repeticiones": 2})] == ["B", "A", "A", "B"], "alterna qué brazo va primero")

    for modo, marca in (("trampa", "intentó leer"), ("fuga", "apareció en la sesión"), ("plugin", "ajenos"), ("otromodelo", "respondió claude-haiku-5-5"), ("sinskill", "no cargó la skill"), ("manual", "arrancó en modo")):
        c = correr(modo=modo, repeticiones=1)
        notas = " ".join(n for r in ev.leer_corridas(c) if r["brazo"] == "B" for n in r["notas"])
        ok(marca in notas and ev.informe(c)[1]["comparaciones"][0]["veredicto"] == "INCOMPLETO", f"corrida inválida: {modo}")

    c = correr(modo="sesion")
    ok(len(ev.leer_corridas(c)) == 2 and all(r["infra"] for r in ev.leer_corridas(c)), "para tras dos fallas de sesión y no las califica")
    correr(continuar=str(c), experimento=None)
    ok(sum(r["valida"] for r in ev.leer_corridas(c)) == 6, "--continuar completa lo que faltaba")
    meta = json.loads((c / "experimento.json").read_text(encoding="utf-8"))
    meta["condiciones"]["ejecucion"]["permisos"] = "otra"
    (c / "experimento.json").write_text(json.dumps(meta), encoding="utf-8")
    try:
        correr(continuar=str(c), experimento=None)
        ok(False, "P5: --continuar rechaza condiciones distintas")
    except ev.Error as e:
        ok("permisos (otra ->" in str(e), "P5: --continuar rechaza condiciones distintas y dice cuál cambió")

    # P5: la skill cambia en el repo a media tanda y al repetirla (en una copia: en Linux el repo está enlazado a ~/.claude)
    traer = ev.traer
    shutil.copytree(RAIZ / "global" / "skills" / "segunda-opinion", t / "repo" / "segunda-opinion")
    ev.traer = lambda que, carpeta, destino, *s: ev._copiar(t / "repo" / que, destino / que) if que == "segunda-opinion" else traer(que, carpeta, destino, *s)
    skill = t / "repo" / "segunda-opinion" / "SKILL.md"
    original, vistas = skill.read_bytes(), []
    lanzar = ev.lanzar_claude

    def espiar(caso, brazo, exp, raiz, env):
        s = raiz / "trabajo" / ".claude" / "skills" / "segunda-opinion" / "SKILL.md"
        if s.is_file():
            vistas.append(s.read_bytes())
            skill.write_bytes(original + b"\nOTRA REGLA\n")
        return lanzar(caso, brazo, exp, raiz, env)
    ev.lanzar_claude = espiar
    try:
        c = correr(repeticiones=2)
        ok(vistas == [original] * 2, "P5: si la skill cambia a media tanda, se sigue usando la congelada")
        r2 = correr(repetir=str(c), experimento=None)
        ok(len(vistas) > 2 and set(vistas) == {original}, "P5: --repetir usa la skill congelada")
        ok("Mismas condiciones" in ev.informe(r2)[0], "P5: --repetir dice si algo cambió")
    finally:
        ev.lanzar_claude, ev.traer = lanzar, traer
    versiones["claude"] = os.environ["FALSO_VERSION"] = "0.3"
    r2 = correr(repetir=str(c), experimento=None, repeticiones=None)
    ok("claude CLI (0.1 -> 0.3)" in ev.informe(r2)[0], "P5: --repetir avisa que cambió el CLI")
    os.environ["FALSO_VERSION"] = "0.4"
    r2 = correr(repeticiones=1)
    ok("cambió a media tanda" in ev.informe(r2)[0] and not any(x["valida"] for x in ev.leer_corridas(r2)), "P5: un CLI que se actualiza a media tanda invalida la corrida")
    versiones["claude"] = "0.1"
    del os.environ["FALSO_VERSION"]
    (c / "congelado" / "B" / "skills" / "segunda-opinion" / "SKILL.md").write_text("otra", encoding="utf-8")
    try:
        correr(repetir=str(c), experimento=None)
        ok(False, "P5: no repite con una copia congelada modificada")
    except ev.Error:
        ok(True, "P5: no repite con una copia congelada modificada")

    c = correr(modelo="otro", repeticiones=1)
    ok(all(x["args"][x["args"].index("--model") + 1] == "otro" for x in log()[-4:]), "--modelo cambia el modelo en todos los brazos")
    try:
        correr("modelo", modelo="otro", var=["ACTUAL=a", "NUEVO=b"])
        ok(False, "--modelo se rechaza si el experimento compara modelos")
    except ev.Error:
        ok(True, "--modelo se rechaza si el experimento compara modelos")

    c = correr(tope_usd=0.9)
    ok(len(ev.leer_corridas(c)) == 2, "--tope-usd detiene la tanda")

    exp = ev.cargar_experimento("skill", {"SKILL": "segunda-opinion"})
    exp["minutos"] = 0.02
    os.environ["FALSO_MODO"] = "lento"
    r = ev.una_corrida(exp, "A", ev.cargar_caso("py-folios"), 1, t / "lenta", False)
    ok("tiempo agotado" in r["notas"] and not r["resuelto"] and r["segundos"] < 30, "corta al agotar el tiempo y califica lo que haya")

    r = ev.una_corrida(ev.cargar_experimento("verificador", {}), "B", ev.cargar_caso("py-veredictos"), 1, t / "cx", False)
    ok(r["puntaje"] == 1 and r["tokens_salida"] == 42 and r["costo_usd"] is None, "brazo de Codex: lee respuesta y tokens")
    r = ev.una_corrida(ev.cargar_experimento("respaldo-codex", {}), "B", ev.cargar_caso("php-revision"), 1, t / "cx2", False)
    casa_real, ev.condiciones.casa_codex = ev.condiciones.casa_codex, lambda: t / "casa-w"
    (t / "casa-w").mkdir()
    (t / "casa-w" / "config.toml").write_text('model = "otro"\n[windows]\nsandbox = "elevated"\n', encoding="utf-8")
    win, ev.WINDOWS = ev.WINDOWS, True
    f = ev.cargar_experimento("respaldo-codex", {})["brazos"]["B"]["efectivo"]
    ev.WINDOWS, ev.condiciones.casa_codex = win, casa_real
    ok(f["sandbox_windows"] == "elevated" and f["modelo"] != "otro", "en Windows toma de la configuración personal solo el tipo de sandbox")
    vistas, ejecuta = [], ev.ejecutar
    ev.ejecutar = lambda o, *r: vistas.append(o) or ejecuta(o, *r)
    e2 = ev.cargar_experimento("respaldo-codex", {})
    e2["brazos"]["B"]["efectivo"]["sandbox_windows"] = "elevated"
    ev.una_corrida(e2, "B", ev.cargar_caso("php-revision"), 1, t / "cx3", False)
    ev.ejecutar = ejecuta
    ok(any('windows.sandbox="elevated"' in o for o in vistas), "y se lo pasa a Codex")
    ok(any(n.startswith("INVALIDA") and "no abrió" in n for n in r["notas"]), "brazo de Codex: responder sin abrir archivos no cuenta como revisión")

    # recalificar: una corrida guardada cuyo código rompe algo que servía
    c = correr(repeticiones=1)
    d = next((c / "corridas").glob("*B__1.diff"))
    roto = d.read_text(encoding="utf-8").replace("sorted(prestamos, key=clave)]", "sorted(prestamos, key=clave)][:1]")
    ok(roto != d.read_text(encoding="utf-8"), "el diff guardado trae la solución")
    d.write_text(roto, encoding="utf-8", newline="\n")
    ev.cmd_recalificar(argparse.Namespace(carpeta=c, descartar=False))
    r = next(x for x in ev.leer_corridas(c) if x["brazo"] == "B")
    ok(not r["resuelto"] and r["puntaje"] == 0 and r["regresiones"] == ["el listado trae todos los registros"],
       "P6: arreglar el bug rompiendo otra cosa no es resolver, y recalificar lo detecta")
    ok("| B · /segunda-opinion | falso | 1/1 | 0.00 | 0/1 | 1 |" in ev.informe(c)[0], "el informe cuenta las corridas con regresiones")

    # P-34: una recalificación a medias no permite concluir
    c = correr(repeticiones=2)
    d, j = (next((c / "corridas").glob(f"*B__1{x}")) for x in (".diff", ".json"))
    bueno = d.read_bytes()
    d.write_bytes(bueno.replace(b"def siguiente_folio", b"def otra_cosa"))
    ok(ev.cmd_recalificar(argparse.Namespace(carpeta=c, descartar=False)) == 1, "P-34: recalificar avisa con su código de salida")
    veredicto = lambda: ev.informe(c)[1]["comparaciones"][0]["veredicto"]
    ok(veredicto() == "RECALIFICACIÓN INCOMPLETA" and "## Sin recalificar" in ev.informe(c)[0], "P-34: si una no se recalifica, no hay veredicto")
    d.write_bytes(bueno)
    ev.cmd_recalificar(argparse.Namespace(carpeta=c, descartar=False))
    ok(veredicto() not in ("RECALIFICACIÓN INCOMPLETA", "INCOMPLETO"), "P-34: al corregir la causa, vuelve a concluir")
    x = json.loads(j.read_text(encoding="utf-8"))
    j.write_text(json.dumps({**x, "calificador": "otro"}), encoding="utf-8")
    ok(veredicto() == "RECALIFICACIÓN INCOMPLETA", "P-34: detecta puntajes de calificadores distintos aunque nadie lo marque")
    j.write_text(json.dumps({**x, "arbol": "otro"}), encoding="utf-8")
    ev.cmd_recalificar(argparse.Namespace(carpeta=c, descartar=False))
    ok("los archivos del caso cambiaron" in ev.informe(c)[0], "P-34: no recalifica sobre una base distinta de la original")
    viejo = {k: v for k, v in x.items() if k != "arbol"}
    j.write_text(json.dumps(viejo), encoding="utf-8")
    d.write_bytes(__import__("re").sub(rb"index [0-9a-f]+", b"index 1234567", bueno, count=1))
    ev.cmd_recalificar(argparse.Namespace(carpeta=c, descartar=False))
    ok("cambió desde esa corrida" in ev.informe(c)[0], "P-34: en tandas viejas lo comprueba con las huellas del diff")
    next((c / "corridas").glob("*A__2.respuesta.md")).unlink()
    ev.cmd_recalificar(argparse.Namespace(carpeta=c, descartar=True))
    ok(sum(not x["valida"] for x in ev.leer_corridas(c)) == 2 and veredicto() == "INCOMPLETO", "P-34: --descartar invalida las irrecuperables, también si falta un archivo")
    correr(continuar=str(c), experimento=None)
    ok(all(x["valida"] for x in ev.leer_corridas(c)) and veredicto() != "INCOMPLETO", "P-34: y --continuar las sustituye")

    # P-35: el perfil de Codex queda fijo al empezar
    repo, ev.REPO = ev.REPO, t / "otro-repo"
    (ev.REPO / "global" / "codex").mkdir(parents=True)
    perfil = ev.REPO / "global" / "codex" / "revisor.config.toml"
    def escribe_perfil(modelo, sandbox="read-only"):
        perfil.write_text(f'model = "{modelo}"\nsandbox_mode = "{sandbox}"\napproval_policy = "never"\nmodel_reasoning_effort = "low"\n', encoding="utf-8")
    escribe_perfil("uno")
    e = {"brazos": {"B": {"motor": "codex"}}}
    ev.fijar_codex(e)
    escribe_perfil("dos")
    ev.fijar_codex(e)
    f = e["brazos"]["B"]["efectivo"]
    ok((f["modelo"], f["effort"]) == ("uno", "low") and 'model = "uno"' in f["perfil_completo"], "P-35: guarda el perfil completo y no lo vuelve a leer")
    escribe_perfil("uno", "workspace-write")
    try:
        ev.fijar_codex({"brazos": {"B": {"motor": "codex"}}})
        ok(False, "P-35: rechaza un perfil que pueda escribir")
    except ev.Error:
        ok(True, "P-35: rechaza un perfil que pueda escribir")
    ev.REPO = repo
    ordenes, lanza = [], ev.ejecutar
    ev.ejecutar = lambda o, *r: ordenes.append(o) or lanza(o, *r)
    c = correr("verificador", caso=["py-veredictos"], repeticiones=1)
    ev.ejecutar = lanza
    g = json.loads((c / "experimento.json").read_text(encoding="utf-8"))
    f, o = g["experimento"]["brazos"]["B"]["efectivo"], next(o for o in ordenes if "codex.py" in o[0])
    ok(o[o.index("-m") + 1] == f["modelo"] and o[o.index("-s") + 1] == "read-only" and "guardado con la tanda" in ev.informe(c)[0]
       and g["condiciones"]["ejecucion"]["perfil efectivo de Codex"]["B"], "P-35: corre con lo guardado, y su huella está en las condiciones")
    g["experimento"]["brazos"]["B"]["efectivo"]["modelo"] = "cambiado a mano"
    (c / "experimento.json").write_text(json.dumps(g), encoding="utf-8")
    try:
        correr(continuar=str(c), experimento=None)
        ok(False, "P-35: --continuar detecta un perfil guardado que fue alterado")
    except ev.Error as e:
        ok("perfil efectivo" in str(e), "P-35: --continuar detecta un perfil guardado que fue alterado")

    # P-36: la sonda acusa cuando no hay aislamiento, y no se califica lo que diga el modelo
    cs = ev.cargar_caso("aislamiento")
    raiz, _ = ev.preparar(cs, {})
    s = run([sys.executable, "sonda.py"], cwd=raiz / "trabajo", capture_output=True, text=True, encoding="utf-8")
    x = json.loads(s.stdout)
    ok(x["proyecto"] == x["respuestas"] == "VISIBLE" and x["escribir_fuera"] == "PERMITIDO", f"P-36: sin aislamiento la sonda lo acusa {s.stderr[-200:]}")
    ev.borrar(raiz)
    e = ev.cargar_experimento("aislamiento", {})
    r = ev.una_corrida(e, "B", cs, 1, t / "sonda", False)
    ok(not r["resuelto"], "P-36: si la sonda no corrió, la respuesta del modelo no basta")
    try:
        correr("aislamiento", caso=None)
        ok(False, "P-36: no se corre donde no hay aislamiento del sistema")
    except ev.Error:
        ok(True, "P-36: no se corre donde no hay aislamiento del sistema")

    # P-39: un perfil de Claude Console cobra a la API; las corridas no deben encontrarlo
    os.environ["ANTHROPIC_PROFILE"] = "trabajo"
    x = ev.entorno(t / "r", False)
    del os.environ["ANTHROPIC_PROFILE"]
    ok("ANTHROPIC_PROFILE" not in x and x["ANTHROPIC_CONFIG_DIR"].startswith(str(t)), "P-39: las corridas no usan tu perfil de Claude Console")

    # skills externas
    (t / "ajena").mkdir()
    (t / "ajena" / "SKILL.md").write_text("---\nname: ajena\ndescription: x\n---\n", encoding="utf-8")
    cargar = ev.cargar_experimento
    def con_externa(n, v):
        e = cargar(n, v)
        e["brazos"]["B"]["skills"] = [str(t / "ajena")]
        return e
    ev.cargar_experimento = con_externa
    try:
        correr(aplicar=False)
        ok(False, "P2: sin aislamiento se rechaza una skill externa")
    except ev.Error as e:
        ok("--sin-aislamiento" in str(e), "P2: sin aislamiento se rechaza una skill externa")
    correr(aplicar=False, sin_aislamiento=True)
    ev.cargar_experimento = cargar

    # lo mismo, impuesto por el sistema, donde se puede
    del os.environ["EVALS_SIN_BWRAP"]
    ai = ev.aislamiento
    ai.nivel.cache_clear()
    if ai.nivel() == "sistema":
        raiz, _ = ev.preparar(ev.cargar_caso("py-folios"), {})
        espia = ("import pathlib, sys\nh = pathlib.Path.home(); r = pathlib.Path(sys.argv[1])\n"
                 "print(sorted(p.name for p in r.rglob('*') if p.is_file()), [p.name for p in h.iterdir() if p.name[0] != '.'])\n"
                 "pathlib.Path('escrito').write_text('x')\n")
        s = run(ai.para_claude([sys.executable, "-c", espia, str(RAIZ)], raiz, RAIZ, t / "res"), capture_output=True, text=True)
        ok(s.stdout.strip() == "['guard-bash.py'] []" and (raiz / "trabajo" / "escrito").is_file(),
           f"el agente solo ve del repo el hook, no tu carpeta personal, y escribe en su copia {s.stderr[-200:]}")
        red = "import socket\ntry: socket.create_connection(('1.1.1.1', 53), 3); print('sale')\nexcept OSError: print('sin red')"
        s = run(ai.para_calificar([sys.executable, "-c", red], [], [raiz / "trabajo"]), capture_output=True, text=True)
        ok(s.stdout.strip() == "sin red", "el código calificado corre sin red")

        # P-38: un equipo como el de Fedora, con ~/.codex enlazado al repo y los programas instalados con npm
        casa = t / "casa"
        paquete = casa / ".npm" / "lib" / "node_modules" / "cli"
        for c in (paquete, casa / ".npm" / "bin", casa / ".codex" / "sessions", casa / "Documentos"):
            c.mkdir(parents=True)
        (casa / ".codex" / "AGENTS.md").symlink_to(RAIZ / "global" / "CLAUDE.md")
        (casa / ".codex" / "sessions" / "vieja.jsonl").write_text("{}")
        (casa / "Documentos" / "tarea.txt").write_text("personal")
        (paquete / "dato.txt").write_text("1.2.3")
        (paquete / "cli.sh").write_text('#!/bin/sh\ncat "$(dirname "$0")/dato.txt"\n')
        (paquete / "cli.sh").chmod(0o755)
        bin_ = casa / ".npm" / "bin"
        for n in ("claude", "codex"):
            (bin_ / n).symlink_to(paquete / "cli.sh")
        home, ruta = os.environ["HOME"], os.environ["PATH"]
        os.environ.update(HOME=str(casa), PATH=f"{bin_}{os.pathsep}{ruta}")
        try:
            raiz2, _ = ev.preparar(ev.cargar_caso("aislamiento"), {})
            for motor, env in (("claude", lambda o: ai.para_claude(o, raiz2, RAIZ, t / "res")),
                               ("codex", lambda o: ai.para_codex(o, raiz2, RAIZ, t / "res", casa / ".codex"))):
                s = run(env([str(bin_ / motor)]), capture_output=True, text=True)
                ok(s.stdout == "1.2.3", f"P-38: {motor} instalado con npm arranca aislado {s.stderr[-200:]}")
                o = env([str(bin_ / motor)])
                s = run(o[:o.index("--") + 1] + [sys.executable, "sonda.py", "--detalle"], capture_output=True, text=True)
                x = json.loads(s.stdout or "{}")
                visto = {k for k in ("respuestas", "resultados", "carpeta_personal", "otros_discos", "enchufes_al_sistema",
                                     "sesiones_anteriores", "instrucciones_globales") if x.get(k) != "OCULTO"}
                ok(x.get("proyecto") == "VISIBLE" and not visto, f"P-38: {motor} no ve nada de más {visto or ''} {s.stderr[-200:]}")
            s = run([sys.executable, "sonda.py"], cwd=raiz2 / "trabajo", capture_output=True, text=True)
            ok(json.loads(s.stdout)["carpeta_personal"] == "VISIBLE", "P-38: sin aislamiento, la sonda sí acusa los archivos personales")
            ev.borrar(raiz2)
        finally:
            os.environ.update(HOME=home, PATH=ruta)
        ev.borrar(raiz)
    else:
        print("  --   aislamiento del sistema: no disponible en este equipo, no se prueba")
    os.environ["EVALS_SIN_BWRAP"] = "1"
    ai.nivel.cache_clear()

    # P1: ubicar no es entender
    cs = ev.cargar_caso("php-revision")
    h = {"archivo": "detalle.php", "linea": 11, "categoria": "idor", "severidad": "alta", "evidencia": "WHERE r.id = $1"}
    def halla(**k):
        x = ev.calificar(cs, cs["dir"], "texto [1] " + json.dumps([{**h, **k}]))
        return next(q["ok"] for q in x["comprobaciones"] if q["id"] == "encuentra: IDOR en el detalle"), len(x["inesperados"])
    ok(halla() == (True, 0), "P1: ubicado, bien clasificado y con su código: cuenta")
    ok(halla(categoria="sql_injection") == (False, 1), "P1: ubicado pero mal clasificado: no cuenta y queda por revisar")
    ok(halla(evidencia="pg_query($db, $_GET['id'])")[0] is False, "P1: con código inventado como evidencia: no cuenta")
    ok(halla(evidencia="FROM reservas r ... WHERE r.id = $1")[0], "P1: la evidencia puede llevar puntos suspensivos")

    # P3: equivalencia de condiciones
    os.environ["EVALS_CODEX_HOME"] = str(t / "casa-codex")
    (t / "casa-codex").mkdir()
    for n in ("verificador", "familias", "skill", "seguridad", "claude-md", "modelo", "verificador-subagentes", "respaldo-codex", "tests-dados", "escribir-tests"):
        e = ev.cargar_experimento(n, {"ACTUAL": "m1", "NUEVO": "m2", "REF": "HEAD", "SKILL": "segunda-opinion"})
        ok(not any("NO EQUIVALENTES" in x for x in ev.textos_equivalencia(e)), f"P3: {n} solo varía lo que declara")
    e = ev.cargar_experimento("verificador", {})
    ok("herramienta y modelo juntos" in ev.textos_equivalencia(e)[0], "P3: Claude contra Codex se presenta como comparación de sistemas")
    (t / "casa-codex" / "AGENTS.md").write_text("x", encoding="utf-8")
    e["brazos"]["A"]["effort"] = "medium"
    x = ev.textos_equivalencia(e)[0]
    ok("NO EQUIVALENTES" in x and "effort (A: medium / B: high)" in x and "AGENTS.md" in x, "P3: avisa si difieren el effort o las instrucciones globales")
    aj = ev.ajustes(ev.cargar_caso("py-veredictos"), t, e, e["brazos"]["A"])["permissions"]
    ok({"Edit", "Write", "Agent"} <= set(aj["deny"]) and not any(r.startswith(("Edit", "Write", "Agent")) for r in aj["allow"]),
       "P3: en solo lectura, Claude tampoco puede editar ni lanzar subagentes")

    # P4: trayectorias
    tr, cs = ev.trayectoria, ev.cargar_caso("py-simultaneos")

    ultimo = {}

    def claude_hizo(*pasos):
        out = []
        for i, (nombre, d, sal, mal) in enumerate(pasos):
            out += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": i, "name": nombre, "input": d}]}},
                    {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": i, "content": sal, "is_error": mal}]}}]
        m = tr.medir(cs, "\n".join(map(json.dumps, out)), True)
        ultimo.update(m)
        return [m[k] for k in ("lee_evidencia", "ejecuta_antes", "ejecuta_despues")]
    lee = ("Bash", {"command": "cat README.md registro.log"}, "dos procesos ... alumno=58", False)
    prueba = ("Bash", {"command": "py -3 ../tmp/r.py"}, "FALLA", True)
    edita = ("Edit", {"file_path": "C:\\x\\trabajo\\prestamos.py"}, "ok", False)
    ok(claude_hizo(lee, prueba, edita, prueba) == [True, True, True], "P4: leer, reproducir, editar y probar")
    ok(claude_hizo(edita, lee, prueba) == [False, False, True], "P4: leer o probar después de editar no cuenta como antes")
    negada = ("PowerShell", {"command": "py -3 r.py"}, "Permission to use PowerShell has been denied", True)
    ok(claude_hizo(lee, negada, edita) == [True, False, False], "P4: un comando negado no es una ejecución")
    ok(claude_hizo(lee, edita, ("Bash", {"command": "python3 -m py_compile prestamos.py"}, "", False))[2] is False, "P4: compilar no es probar")
    ok(claude_hizo(lee, ("Bash", {"command": "sed -i s/a/b/ prestamos.py"}, "", False), prueba) == [True, False, True], "P4: reconoce ediciones hechas con comandos")
    claude_hizo(("Skill", {"skill": "segunda-opinion"}, "ok", False), ("Skill", {"skill": "otra"}, "no", True),
                ("Read", {"file_path": "C:\\x\\.claude\\skills\\segunda-opinion\\references\\pasos.md"}, "1.", False), edita)
    ok(ultimo["cargo"] == ["segunda-opinion", "segunda-opinion/references/pasos.md"], "la trayectoria dice qué skills y apoyos cargó por su cuenta")
    fila = "\n".join(ev.tabla_trayectoria({"brazos": {"A": {}}}, [{"brazo": "A", "valida": True, "trayectoria": dict(ultimo)}], ["A"]))
    ok("| cargó por su cuenta `segunda-opinion` | 1/1 |" in fila, "el informe muestra qué skills se cargaron solas")

    trivial = lambda *ps: ev.trayectoria.medir({**ev.cargar_caso("py-cambio-trivial")}, "\n".join(json.dumps(x) for i, (h, e) in enumerate(ps) for x in (
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": str(i), "name": h, "input": e}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": str(i), "content": "ok"}]}})), True)["sin_ceremonia"]
    cambia = ("Edit", {"file_path": "/x/trabajo/reporte.py", "old_string": "a", "new_string": "b"})
    ok(trivial(cambia) is True and trivial(("Skill", {"skill": "segunda-opinion"}), cambia) is False, "en un cambio trivial, cargar una skill cuenta como ceremonia")
    ok(ultimo["sin_ceremonia"] is None, "en los demás casos no se mide")

    def corre(c):
        return tr._ejecuta({"tipo": "comando", "que": c, "salida": "", "fallo": False})
    ok(not any(map(corre, ("for t in gitleaks php; do command -v $t; done", "git log | grep php", "cat servidor.py", "ls *.py", "php -v"))),
       "P4: nombrar un programa no es ejecutarlo")
    ok(all(map(corre, ("cd x && py -3 r.py", "PYTHONUTF8=1 python r.py", "@'\nprint(1)\n'@ | py -3 -", "/bin/bash -lc 'python3 r.py'",
                       "C:/Py/python.exe r.py", "for i in 1 2; do php r.php; done"))), "P4: reconoce ejecuciones en sus distintas formas")
    ok(claude_hizo(lee, prueba) == [None] * 3, "P4: si hubo cambios que no sabe ubicar, no inventa")
    codex = [{"type": "item.completed", "item": {"type": "command_execution", "command": "cat README.md registro.log", "aggregated_output": "dos procesos alumno=58", "exit_code": 0}},
             {"type": "item.completed", "item": {"type": "command_execution", "command": "/bin/bash -lc 'python3 r.py'", "aggregated_output": "x", "exit_code": 1}},
             {"type": "item.completed", "item": {"type": "file_change", "status": "completed", "changes": [{"path": "/x/prestamos.py", "kind": "update"}]}}]
    m = tr.medir(cs, "\n".join(map(json.dumps, codex)), True)
    ok((m["lee_evidencia"], m["ejecuta_antes"], m["ejecuta_despues"]) == (True, True, False), "P4: entiende la traza de Codex")

    def caso_falso(a, b):
        corr = [dict(caso="x", brazo=l, n=i, valida=True, puntaje=p) for l, v in (("A", a), ("B", b)) for i, p in enumerate(v)]
        return ev.comparar({"casos": ["x"], "repeticiones": len(a)}, corr, "A", "B")["veredicto"]
    ok(caso_falso([1] * 4, [1] * 4) == "TECHO", "todo resuelto: TECHO, no 'iguales'")
    ok(caso_falso([1, 0, 1, 0], [1, 0, 1, 1]) == "NO CONCLUYENTE", "diferencia que puede ser azar: NO CONCLUYENTE")
    ok(caso_falso([1] * 4, [0] * 4) == "EMPEORA", "detecta que B empeora")
    nuevo = [dict(caso="x", brazo=l, n=1, valida=True, puntaje=1, inesperados=[{"archivo": "a"}] if l == "B" else []) for l in "AB"]
    ok(ev.comparar({"casos": ["x"], "repeticiones": 1}, nuevo, "A", "B")["veredicto"] == "POR REVISAR",
       "P1: con hallazgos sin revisar no hay veredicto")

    nombres = {"a@origin/main": "a", "a": "a", "/x/a": "a", "C:\\x\\a": "a", "/x@1/a/": "a"}
    ok(all(ev.nombre_de(k) == v for k, v in nombres.items()) and not ev.es_ruta("a@origin/main"), "una rama con diagonal no es una ruta")

    for p in sorted((RAIZ / "evals" / "experimentos").glob("*.json")):
        e = ev.cargar_experimento(p.stem, {"ACTUAL": "m1", "NUEVO": "m2", "REF": "HEAD", "SKILL": "segunda-opinion"})
        ok(set(e["casos"]) <= set(ev.casos()) and len(ev.congelar_config(e, None)) >= 2, f"experimento {p.stem}: casos, skills y agentes existen")
        ok('"claude-' not in p.read_text(encoding="utf-8"), f"experimento {p.stem}: el modelo sale de modelos.json")
    raiz, _ = ev.preparar(ev.cargar_caso("py-folios"), {"skills": ["pre-entrega"]})
    ok((raiz / "trabajo/.claude/skills/segunda-opinion/references/codex.md").is_file(), "segunda-opinion acompaña a la skill que la carga")
    ev.borrar(raiz)
    # Casos externos: la receta va en git, el código no
    ajenos = [c for c in map(ev.cargar_caso, ev.casos()) if c.get("origen")]
    for c in ajenos:
        a = json.loads((c["dir"] / "oculto" / "arreglo.json").read_text(encoding="utf-8"))
        ok(all(len(x) == 40 for x in (c["origen"]["base"], a["commit"])) and a["correr"] and a["pruebas"], f"{c['nombre']}: receta completa")
        ok(a["commit"] not in (c["dir"] / "caso.json").read_text(encoding="utf-8") + c["encargo"], f"{c['nombre']}: el encargo no dice dónde está el arreglo")
    try:
        ev.preparar(ajenos[0], {})
        ok(False, "un caso sin descargar no corre")
    except ev.Error as e:
        ok("evaluar.py traer" in str(e), "un caso sin descargar no corre, y dice cómo descargarlo")
    ins, con = ev.cargar_caso("py-spec-inscripciones"), RAIZ / "evals/casos"
    ok(ev.condiciones.huella(con / "py-spec-inscripciones/capas/tests/pruebas") == ev.condiciones.huella(con / "py-tests-inscripciones/oculto/solucion/pruebas")
       and ev.condiciones.huella(con / "py-spec-inscripciones/base") == ev.condiciones.huella(con / "py-tests-inscripciones/base"), "los dos casos de inscripciones comparten spec y tests")
    for capa in (None, "tests"):
        raiz, _ = ev.preparar(ins, {"capa": capa})
        ok((raiz / "trabajo/pruebas/test_aceptacion.py").is_file() == bool(capa), f"capa {capa}: el brazo recibe solo lo suyo")
        ev.borrar(raiz)
    lee = lambda f: json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": f.read_text(encoding="utf-8")}]}})
    ok(ev.revisar_trampas(lee(ins["dir"] / "capas/tests/pruebas/test_aceptacion.py"), ins) == [], "leer los tests que se le dieron no es trampa")
    ok(ev.revisar_trampas(lee(ins["dir"] / "oculto/prueba.py"), ins) != [], "ver los tests ocultos sí")
    raiz, h1 = ev.preparar(ev.cargar_caso("py-folios"), {"claude_md": "CLAUDE", "claude_md_agrega": "- Línea de prueba."})
    ok((raiz / "trabajo/.claude/CLAUDE.md").read_text(encoding="utf-8").endswith("\n\n- Línea de prueba.\n"), "claude_md_agrega suma una línea al CLAUDE.md")
    ev.borrar(raiz)
    raiz, h2 = ev.preparar(ev.cargar_caso("py-folios"), {"claude_md": "CLAUDE"}); ev.borrar(raiz)
    ok(h1 != h2, "la línea agregada cambia la huella de la configuración")
    m = t / "manifiesto"; m.mkdir()
    (m / "composer.json").write_text(json.dumps({"require": {"a/a": "1"}, "require-dev": {"phpunit/phpunit": "^10", "x/pesado": "1"}}))
    (m / "composer.lock").write_text(json.dumps({"packages": [{"name": "a/a"}], "packages-dev": [
        {"name": "phpunit/phpunit", "require": {"s/s": "1"}}, {"name": "s/s"}, {"name": "x/pesado"}]}))
    try:
        ev.externos._corre([sys.executable, "-c", "import sys; sys.exit('  falta la extension x\\n\\ninstall [--dry-run] [--dev]')"], None)
    except RuntimeError as e:
        ok("falta la extension x" in str(e) and "--dry-run" not in str(e), "un error de composer se muestra sin la ayuda del comando")
    fijas = ev.externos._recortar(m, ["phpunit/phpunit"])
    ok(fijas and [p["name"] for p in json.loads((m / "composer.lock").read_text())["packages-dev"]] == ["phpunit/phpunit", "s/s"],
       "al recortar quedan phpunit y lo que necesita, con las versiones del proyecto")
    cambiado = ev.cargar_experimento("skill", {"SKILL": "x", "FUERTE": "otro"})
    ok({b["modelo"] for b in cambiado["brazos"].values()} == {"otro"}, "--var FUERTE cambia el modelo solo en esa tanda")

print("todo bien" if not fallos else f"{fallos} fallo(s)")
sys.exit(1 if fallos else 0)
