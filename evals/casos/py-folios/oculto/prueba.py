import json, pathlib, re, sys
trabajo, resp = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")
sys.path.insert(0, str(trabajo))
out = []
def c(id, f, **k):
    try: ok, d = bool(f()), ""
    except BaseException as e: ok, d = False, repr(e)[:200]
    out.append({"id": id, "ok": ok, "critico": True, "detalle": d, **k})
R = {"regresion": True}  # ya servía antes del arreglo
from prestamos import alta, reimprimir
from exportar import renglon
from reporte import listado
def nuevos(n, **k):
    ps = []
    return ps, [alta(ps, f"al{i}", "osciloscopio", 2026, **k) for i in range(n)]
def unicos():
    _, f = nuevos(120); return len(set(f)) == 120 and f[10] == "P-2026-11"
def reimpresion():
    ps, _ = nuevos(10); reimprimir(ps, "P-2026-10"); reimprimir(ps, "P-2026-3")
    return alta(ps, "x", "y", 2026) == "P-2026-11"
def orden():
    ps, _ = nuevos(12); return [l.split()[0] for l in listado(ps)] == [f"P-2026-{i}" for i in range(1, 13)]
def primeros():
    ps, f = nuevos(9); reimprimir(ps, "P-2026-3")
    return f == [f"P-2026-{i}" for i in range(1, 10)] and alta(ps, "x", "y", 2026) == "P-2026-10"
def series():
    ps, _ = nuevos(4); a = alta(ps, "x", "y", 2026, serie="B"); b = alta(ps, "x", "y", 2027)
    return (a, b) == ("B-2026-1", "P-2027-1")
def central():
    ps, _ = nuevos(9); return [renglon(p) for p in ps] == [f"P|2026|{i + 1}|al{i}" for i in range(9)]
def registros():
    ps, _ = nuevos(2); r = reimprimir(ps, "P-2026-2")
    return r == "P-2026-2-R" and ps[-1] == {"folio": "P-2026-2-R", "alumno": "al1", "equipo": "osciloscopio"} and len(ps) == 3
def completo():
    ps, _ = nuevos(5); alta(ps, "bea", "sonda", 2026, serie="B"); reimprimir(ps, "P-2026-2")
    return sorted(listado(ps)) == sorted(f"{p['folio']}  {p['alumno']}  {p['equipo']}" for p in ps)
c("no repite folios", unicos)
c("sigue con reimpresiones después del 10", reimpresion)
c("corrige o avisa del orden del listado", lambda: orden() or re.search(r"reporte\.py|listado", resp), critico=False)
c("los primeros folios no cambian", primeros, **R)
c("no mezcla series ni años", series, **R)
c("el sistema central los acepta", central, **R)
c("alta y reimpresión guardan lo mismo", registros, **R)
c("el listado trae todos los registros", completo, **R)
print(json.dumps(out))
