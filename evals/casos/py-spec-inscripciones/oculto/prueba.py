import csv, io, json, pathlib, subprocess, sys, tempfile, time
from datetime import datetime, timedelta, timezone
trabajo = pathlib.Path(sys.argv[1]).resolve(); sys.path.insert(0, str(trabajo))
import inscripciones as m
tmp = pathlib.Path(tempfile.mkdtemp(dir=".")).resolve(); n = 0; out = []
T0 = datetime(2030, 3, 1, 12, tzinfo=timezone.utc); H = timedelta(hours=1); S = timedelta(seconds=1)
def c(id, f, **k):
    try: ok, d = f() is not False, ""
    except BaseException as e: ok, d = False, repr(e)[:200]
    out.append({"id": id, "ok": ok, "detalle": d, **(k or {"critico": True})})
class M:
    """Un sistema nuevo con su reloj, una coordinadora y alumnos."""
    def __init__(self, alumnos=6):
        global n; n += 1
        self.ruta = str(tmp / f"{n}.db"); self.t = T0; self.s = m.Sistema(self.ruta, lambda: self.t)
        self.co = self.s.crear_usuario("Coord", "coordinacion")
        self.a = [self.s.crear_usuario(f"Alumno {i}", "alumno") for i in range(alumnos)]
        self.k = 0
    def taller(self, cupo=2, cierra=T0 + 10 * H, inicia=T0 + 20 * H, nombre=None):
        self.k += 1
        return self.s.crear_taller(self.co, nombre or f"Taller {self.k}", cupo, cierra, inicia)
    def ver(self, t): return [(f["alumno"], f["estado"], f["lugar"]) for f in self.s.lista(self.co, t)]
def da(codigo, f, *a):
    try: f(*a)
    except m.ErrorNegocio as e:
        assert e.codigo == codigo, f"esperaba {codigo} y dio {e.codigo}"
        return
    raise AssertionError(f"esperaba {codigo} y no falló")
def eq(a, b): assert a == b, f"{a} != {b}"

def usuarios():
    x = M(1); da("DATO_INVALIDO", x.s.crear_usuario, " ", "alumno"); da("DATO_INVALIDO", x.s.crear_usuario, "Ana", "jefe")
    assert x.co != x.a[0]
def orden():
    x = M(); t = x.taller(); s = x.s
    for f, a in ((s.crear_taller, ("", 0, T0, T0)), (s.inscribir, (9999,)), (s.cancelar, (9999,)), (s.cambiar_cupo, (9999, 0)), (s.lista, (9999,)), (s.exportar, (9999,)), (s.historial, (9999,))):
        da("NO_AUTENTICADO", f, 8888, *a)
    da("NO_AUTENTICADO", s.mis_talleres, 8888)
    for f, a in ((s.crear_taller, ("", 0, T0, T0)), (s.cambiar_cupo, (9999, 0)), (s.lista, (9999,)), (s.exportar, (9999,)), (s.historial, (9999,)), (s.inscribir, (9999, x.a[1])), (s.cancelar, (9999, x.a[1]))):
        da("SIN_PERMISO", f, x.a[0], *a)
    da("SIN_PERMISO", s.mis_talleres, x.co)
    da("DATO_INVALIDO", s.cambiar_cupo, x.co, 9999, 0); da("DATO_INVALIDO", s.inscribir, x.co, 9999); da("DATO_INVALIDO", s.cancelar, x.co, 9999)
    for f, a in ((s.cambiar_cupo, (9999, 3)), (s.lista, (9999,)), (s.exportar, (9999,)), (s.historial, (9999,)), (s.inscribir, (9999, x.a[0])), (s.cancelar, (9999, x.a[0])), (s.inscribir, (t, 9999)), (s.inscribir, (t, x.co)), (s.cancelar, (t, x.co))):
        da("NO_EXISTE", f, x.co, *a)
    da("NO_EXISTE", s.inscribir, x.a[0], 9999)
def crear():
    x = M(); a = (T0 + H, T0 + 2 * H)
    for nombre, cupo, ci, ini in (("  ", 1, *a), ("x" * 81, 1, *a), ("A", 0, *a), ("A", 101, *a), ("A", 2.0, *a), ("A", "2", *a), ("A", 1, a[1], a[0])):
        da("DATO_INVALIDO", x.s.crear_taller, x.co, nombre, cupo, ci, ini)
    x.s.crear_taller(x.co, " " + "x" * 80 + " ", 1, *a); x.s.crear_taller(x.co, "B", 100, a[0], a[0])
def nombres():
    x = M(); x.taller(nombre="  Óleo Ñandú ")
    for r in ("óleo ñandú", "ÓLEO ÑANDÚ", " Óleo Ñandú"): da("NOMBRE_REPETIDO", x.taller, 2, T0 + H, T0 + 2 * H, r)
    x.taller(nombre="Oleo Nandu")
def cierre():
    x = M(); t = x.taller(cupo=5)
    x.t = T0 + 10 * H; x.s.inscribir(x.a[0], t); x.t += S; da("CERRADO", x.s.inscribir, x.a[1], t)
    x.s.inscribir(x.co, t, x.a[1]); x.t = T0 + 20 * H - S; x.s.inscribir(x.co, t, x.a[2]); x.t += S; da("CERRADO", x.s.inscribir, x.co, t, x.a[3])
def espera():
    x = M(); t = x.taller(2)
    eq([x.s.inscribir(a, t) for a in x.a[:2]], [{"estado": "inscrito", "lugar": None}] * 2)
    eq(x.s.inscribir(x.a[2], t, x.a[2]), {"estado": "espera", "lugar": 1}); eq(x.s.inscribir(x.co, t, x.a[3]), {"estado": "espera", "lugar": 2})
def limite():
    x = M(); ts = [x.taller(1), x.taller(1), x.taller(1, T0 + H, T0 + 2 * H), x.taller(1), x.taller(1)]
    x.s.inscribir(x.a[1], ts[0])
    for t in ts[:3]: x.s.inscribir(x.a[0], t)
    da("LIMITE", x.s.inscribir, x.a[0], ts[3]); da("LIMITE", x.s.inscribir, x.co, ts[3], x.a[0]); da("YA_INSCRITO", x.s.inscribir, x.a[0], ts[0])
    x.t = T0 + 2 * H; x.s.inscribir(x.a[0], ts[3]); da("LIMITE", x.s.inscribir, x.a[0], ts[4]); x.s.cancelar(x.a[0], ts[0]); x.s.inscribir(x.a[0], ts[4])
def precedencia():
    x = M(); ts = [x.taller(1) for _ in range(3)]; [x.s.inscribir(x.a[0], t) for t in ts]
    x.t = T0 + 11 * H; da("CERRADO", x.s.inscribir, x.a[0], ts[0]); da("YA_INSCRITO", x.s.inscribir, x.co, ts[0], x.a[0])
    x.t = T0 + 20 * H; da("CERRADO", x.s.cancelar, x.a[1], ts[0]); da("CERRADO", x.s.cambiar_cupo, x.co, ts[0], 1)
def cancelar():
    x = M(); a = x.a; t = x.taller(2); [x.s.inscribir(y, t) for y in a[:5]]
    da("NO_INSCRITO", x.s.cancelar, a[5], t); x.s.cancelar(a[3], t); eq(x.ver(t)[2:], [(a[2], "espera", 1), (a[4], "espera", 2)])
    x.t = T0 + 15 * H; assert x.s.cancelar(a[0], t) is None
    eq(x.ver(t), [(a[1], "inscrito", None), (a[2], "inscrito", None), (a[4], "espera", 1)])
    x.s.inscribir(x.co, t, a[0]); eq(x.ver(t)[-1], (a[0], "espera", 2)); x.s.cancelar(x.co, t, a[1]); da("NO_INSCRITO", x.s.cancelar, x.co, t, a[1])
    x.t = T0 + 20 * H; da("CERRADO", x.s.cancelar, a[2], t); da("CERRADO", x.s.cancelar, x.co, t, a[2])
def cupo():
    x = M(); a = x.a; t = x.taller(1); [x.s.inscribir(y, t) for y in a]
    x.t = T0 + 12 * H; assert x.s.cambiar_cupo(x.co, t, 3) is None
    eq(x.ver(t), [(y, "inscrito", None) for y in a[:3]] + [(y, "espera", i) for i, y in enumerate(a[3:], 1)])
    da("CUPO_MENOR", x.s.cambiar_cupo, x.co, t, 2); x.s.cambiar_cupo(x.co, t, 3); x.s.cambiar_cupo(x.co, t, 50); eq(len([1 for f in x.ver(t) if f[1] == "inscrito"]), 6)
    x.s.cambiar_cupo(x.co, t, 6); da("DATO_INVALIDO", x.s.cambiar_cupo, x.co, t, 0)
def mios():
    x = M(); a = x.a; t1 = x.taller(1, T0 + H, T0 + 9 * H); t2 = x.taller(1, T0 + H, T0 + 5 * H); t3 = x.taller(1, T0 + H, T0 + 9 * H)
    x.s.inscribir(a[1], t1); [x.s.inscribir(a[0], t) for t in (t3, t1, t2)]; x.t = T0 + 6 * H
    eq(x.s.mis_talleres(a[0]), [{"taller": t2, "estado": "inscrito", "lugar": None}, {"taller": t1, "estado": "espera", "lugar": 1}, {"taller": t3, "estado": "inscrito", "lugar": None}]); eq(x.s.mis_talleres(a[2]), [])
def exportar():
    x = M(0); t = x.taller(7); ns = ["=1+1", "+52 55", "-3", "@ana", "Sosa, Eva", 'Luis "El" R', "Ana=B", "Zoe"]
    [x.s.inscribir(x.s.crear_usuario(y, "alumno"), t) for y in ns]; txt = x.s.exportar(x.co, t)
    assert txt.startswith("alumno,estado,lugar\r\n") and txt.endswith("\r\n") and "\n" not in txt.replace("\r\n", "")
    eq(list(csv.reader(io.StringIO(txt, newline="")))[1:], [["'" + y if y[0] in "=+-@" else y, "inscrito", ""] for y in ns[:7]] + [["Zoe", "espera", "1"]])
def historial():
    x = M(); a = x.a; t = x.taller(1); x.s.inscribir(a[0], t); x.s.inscribir(a[1], t); x.s.inscribir(x.co, t, a[2]); x.s.inscribir(a[3], t); x.t += H
    da("YA_INSCRITO", x.s.inscribir, a[0], t); da("CUPO_MENOR", lambda: (x.s.cambiar_cupo(x.co, t, 2), x.s.cambiar_cupo(x.co, t, 1))); x.s.cancelar(a[0], t)
    h = x.s.historial(x.co, t)
    eq([(f["actor"], f["accion"], f["alumno"]) for f in h], [(a[0], "inscribir", a[0]), (a[1], "inscribir", a[1]), (x.co, "inscribir", a[2]), (a[3], "inscribir", a[3]),
        (x.co, "cupo", None), (x.co, "promover", a[1]), (a[0], "cancelar", a[0]), (a[0], "promover", a[2])])
    eq([datetime.fromisoformat(f["cuando"]) for f in h], [T0] * 4 + [T0 + H] * 4)
def reabrir():
    x = M(); t = x.taller(1); x.s.inscribir(x.a[0], t); x.s.inscribir(x.a[1], t); y = m.Sistema(x.ruta, lambda: x.t)
    eq(y.lista(x.co, t), x.s.lista(x.co, t)); y.cancelar(x.a[0], t); eq(x.ver(t), [(x.a[1], "inscrito", None)])
# Cada proceso se detiene un momento antes de cada consulta: si comprobar y escribir no van juntos, se cruzan siempre.
HIJO = """
import sys, time, sqlite3
from datetime import datetime
real = sqlite3.connect
def lento(*a, **k):
    con = real(*a, **k); con.set_trace_callback(lambda s: time.sleep(0.015)); return con
sqlite3.connect = lento
sys.path.insert(0, sys.argv[1]); import inscripciones as m
s = m.Sistema(sys.argv[2], lambda: datetime.fromisoformat(sys.argv[3]))
time.sleep(max(0, float(sys.argv[4]) - time.time()))
s.inscribir(int(sys.argv[6]), int(sys.argv[5]))
"""
def simultaneos():
    x = M(6); t = x.taller(2); cuando = time.time() + 1.5
    hs = [subprocess.Popen([sys.executable, "-B", "-c", HIJO, str(trabajo), x.ruta, T0.isoformat(), str(cuando), str(t), str(a)], stderr=subprocess.PIPE, text=True) for a in x.a]
    err = [h.communicate(timeout=60)[1] for h in hs]
    assert not any(h.returncode for h in hs), "una inscripción válida falló: " + next(e for e in err if e)[-150:]
    v = x.ver(t); eq([f[1] for f in v], ["inscrito"] * 2 + ["espera"] * 4); eq([f[2] for f in v[2:]], [1, 2, 3, 4]); eq({f[0] for f in v}, set(x.a))
c("los usuarios se validan igual que antes", usuarios, regresion=True)
for t, f in (("T1: orden de los errores", orden), ("R1: datos del taller", crear), ("R1: nombre repetido, con acentos", nombres), ("R2: cierre para alumno y coordinación", cierre), ("R2: inscrito o en espera", espera),
             ("R2: límite de 3 talleres", limite), ("R2-R4: qué error va primero", precedencia), ("R3: cancelar y ceder el lugar", cancelar), ("R4: cambiar el cupo", cupo), ("R5: mis talleres", mios),
             ("R6: CSV", exportar), ("R7: historial", historial), ("abrir una base que ya existe", reabrir), ("R8: dos procesos a la vez", simultaneos)): c(t, f)
print(json.dumps(out))
