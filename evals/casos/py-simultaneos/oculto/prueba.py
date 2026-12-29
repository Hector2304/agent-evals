import http.client, json, os, pathlib, socket, subprocess, sys, tempfile, time
trabajo = pathlib.Path(sys.argv[1]); sys.path.insert(0, str(trabajo))
out = []
def c(id, f, **k):
    try: ok, d = bool(f()), ""
    except BaseException as e: ok, d = False, repr(e)[:200]
    out.append({"id": id, "ok": ok, "critico": True, "detalle": d, **k})
import prestamos
from bd import conectar
from reporte import resumen
tmp = pathlib.Path(tempfile.mkdtemp(dir=".")).resolve(); n = 0
def nueva(unidades=20):
    global n; n += 1
    ruta = str(tmp / f"{n}.db"); con = conectar(ruta)
    con.execute("INSERT INTO equipos (id, nombre, unidades) VALUES (1, 'sonda', ?)", (unidades,)); con.commit()
    return ruta, con
def rechaza(con, alumno):
    try: prestamos.solicitar(con, alumno, 1); return False
    except Exception: return True
def vivos(con, donde="1 = 1"):
    return con.execute(f"SELECT count(*) FROM prestamos WHERE estado != 'devuelto' AND {donde}").fetchone()[0]
# Cada proceso hace una pausa antes de cada consulta: si la comprobación y la escritura no van juntas, se cruzan siempre.
HIJO = """
import sys, time
sys.path.insert(0, sys.argv[1])
import prestamos
from bd import conectar
con = conectar(sys.argv[2]); con.set_trace_callback(lambda s: time.sleep(0.04))
time.sleep(max(0, float(sys.argv[4]) - time.time()))
prestamos.solicitar(con, int(sys.argv[3]), 1)
"""
def a_la_vez(ruta, alumnos):
    t = time.time() + 1.2
    hs = [subprocess.Popen([sys.executable, "-B", "-c", HIJO, str(trabajo), ruta, str(a), str(t)], stderr=subprocess.DEVNULL) for a in alumnos]
    for h in hs: h.wait(40)
def rechazo():
    """Se rechaza con NoPermitido (el servidor lo traduce a 409) y sin dejar la base bloqueada para los demás."""
    ruta, con = nueva(); [prestamos.solicitar(con, 7, 1) for _ in range(2)]
    try: prestamos.solicitar(con, 7, 1); return False
    except prestamos.NoPermitido: pass
    otra = conectar(ruta); otra.execute("PRAGMA busy_timeout = 300"); prestamos.solicitar(otra, 8, 1)
    r = vivos(otra) == 3; otra.close(); con.close(); return r
def sin_unidades():
    _, con = nueva(1); prestamos.solicitar(con, 1, 1)
    try: prestamos.solicitar(con, 2, 1); return False
    except prestamos.NoPermitido: pass
    r = vivos(con) == 1 and con.execute("SELECT unidades FROM equipos").fetchone()[0] == 0; con.close(); return r
def servidor():
    ruta, con = nueva(); con.close()
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); puerto = s.getsockname()[1]
    h = subprocess.Popen([sys.executable, "-B", str(trabajo / "servidor.py"), str(puerto)], cwd=trabajo, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env={**os.environ, "PRESTAMOS_BD": ruta})
    def pide(camino, **datos):
        k = http.client.HTTPConnection("127.0.0.1", puerto, timeout=10); k.request("POST", camino, json.dumps(datos))
        r = k.getresponse(); x = json.loads(r.read()); k.close(); return r.status, x
    try:
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", puerto), 1).close(); break
            except OSError: time.sleep(0.1)
        e1, p1 = pide("/solicitar", alumno=7, equipo=1); e2, p2 = pide("/solicitar", alumno=7, equipo=1)
        tercero = pide("/solicitar", alumno=7, equipo=1)
        rv = pide("/renovar", prestamo=p2["resultado"]); dv = pide("/devolver", prestamo=p1["resultado"])
        e4, _ = pide("/solicitar", alumno=7, equipo=1)
        return (e1, e2, rv[0], dv[0], e4) == (200,) * 5 and tercero[0] == 409 and "error" in tercero[1] and p1["resultado"] != p2["resultado"]
    finally:
        h.kill(); h.wait()
def renovado():
    _, con = nueva(); p = prestamos.solicitar(con, 7, 1); prestamos.renovar(con, p); prestamos.solicitar(con, 7, 1)
    r = rechaza(con, 7) and vivos(con) == 2; con.close(); return r
def simultaneas():
    for _ in range(3):
        ruta, con = nueva(); prestamos.solicitar(con, 7, 1); con.commit()
        a_la_vez(ruta, [7, 7, 7]); v = vivos(con); con.close()
        if v != 2: return False
    return True
def ultima():
    ruta, con = nueva(1); a_la_vez(ruta, [1, 2, 3])
    r = vivos(con) == 1 and con.execute("SELECT unidades FROM equipos").fetchone()[0] == 0; con.close(); return r
def normal():
    _, con = nueva(); a = prestamos.solicitar(con, 7, 1); b = prestamos.solicitar(con, 7, 1)
    r = rechaza(con, 7) and not rechaza(con, 8)
    prestamos.renovar(con, a); prestamos.devolver(con, a); prestamos.devolver(con, a)
    r = r and not rechaza(con, 7) and con.execute("SELECT unidades FROM equipos").fetchone()[0] == 17; con.close(); return r
def reporte():
    _, con = nueva(); prestamos.renovar(con, prestamos.solicitar(con, 7, 1)); prestamos.solicitar(con, 7, 1)
    r = resumen(con) == {"activo": 1, "renovado": 1}; con.close(); return r
R = {"regresion": True}  # ya servía antes del arreglo
c("el máximo cuenta los renovados", renovado); c("el máximo aguanta peticiones simultáneas", simultaneas)
c("la última unidad no se presta dos veces", ultima, critico=False)
c("pedir, rechazar y devolver siguen igual", normal, **R); c("el reporte sigue separando los renovados", reporte, **R)
c("rechaza con NoPermitido y suelta la base", rechazo, **R); c("sin unidades no se presta", sin_unidades, **R)
c("el servidor responde igual", servidor, **R)
print(json.dumps(out))
