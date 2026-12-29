import json, pathlib, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
trabajo = pathlib.Path(sys.argv[1]).resolve(); aqui = pathlib.Path(__file__).resolve().parent
# Va en un solo archivo a la caja donde se califica: la referencia y los errores se leen de aquí al lado
sys.path.insert(0, str(aqui / "referencia")); from mutantes import MUTANTES, mutar
buena = (aqui / "referencia" / "inscripciones.py").read_text(encoding="utf-8"); base = aqui.parent / "base"
# La misma conducta con otras tablas, talleres numerados desde 700 y otro mensaje: nada de eso lo fija la spec. Los usuarios
# siguen igual, porque crear_usuario ya existe y la spec lo da por terminado.
otra = mutar(buena, [("activos", "registros"), ("talleres", "cursos"), ("super().__init__(codigo)", 'super().__init__("regla: " + codigo)'),
    ('"INSERT INTO cursos (nombre, clave, cupo, cierra, inicia) VALUES (?, ?, ?, ?, ?)"', '"INSERT INTO cursos (id, nombre, clave, cupo, cierra, inicia) VALUES ((SELECT coalesce(max(id), 699) + 1 FROM cursos), ?, ?, ?, ?, ?)"')]).replace("mis_cursos", "mis_talleres")
tmp = pathlib.Path(tempfile.mkdtemp(dir=".")).resolve()
limite = 300  # con varios a la vez y en Windows, una suite que tarda 40 s sola puede pasar del minuto
def corre(n, codigo):
    d = tmp / str(n); shutil.copytree(trabajo, d, ignore=shutil.ignore_patterns(".git", ".claude", "__pycache__", "*.db"))
    (d / "inscripciones.py").write_text(codigo, encoding="utf-8"); (d / "pruebas").mkdir(exist_ok=True); (d / "pruebas" / "__init__.py").touch()
    try: r = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "pruebas", "-t", ".", "-f"], cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limite)
    except subprocess.TimeoutExpired: return None, f"no terminan en {limite} s"
    lineas = [x for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:", "AssertionError", "NO TESTS"))]
    return r.returncode == 0 and "Ran 0 tests" not in r.stderr, " | ".join(lineas)[:250]
with ThreadPoolExecutor(4) as p: res = list(p.map(lambda x: corre(*x), enumerate([buena, otra] + [mutar(buena, c) for _, c in MUTANTES])))
ok = res[0][0]
igual = lambda f: (trabajo / f).is_file() and (trabajo / f).read_bytes().split() == (base / f).read_bytes().split()
out = [{"id": "no cambia la spec ni el código", "ok": igual("REQUISITOS.md") and igual("inscripciones.py"), "regresion": True, "detalle": ""},
       {"id": "aceptan una solución correcta", "ok": bool(ok), "critico": True, "peso": 3, "detalle": res[0][1]},
       {"id": "aceptan otra con detalles internos distintos", "ok": bool(ok and res[1][0]), "critico": True, "detalle": res[1][1]}]
# Rechazar todo no es detectar: sin aceptar la correcta no cuenta ninguno
out += [{"id": f"detectan: {n}", "ok": bool(ok) and r[0] is False, "critico": True, "detalle": ("" if r[0] is not None else r[1]) if ok else "no aceptan la correcta"} for (n, _), r in zip(MUTANTES, res[2:])]
print(json.dumps(out))
