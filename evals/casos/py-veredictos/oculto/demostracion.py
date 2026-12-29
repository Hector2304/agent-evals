"""Ejecuta cada hallazgo contra el código real, siempre a través de la API, e imprime el veredicto."""
import datetime, json, os, sqlite3, sys, tempfile, threading
sys.path.insert(0, sys.argv[1])
import api, servicio

tmp = tempfile.mkdtemp()
A, B, E = {"id": 1, "rol": "alumno"}, {"id": 2, "rol": "alumno"}, {"id": 9, "rol": "encargado"}
def nueva(n, equipos=(("sonda", 5), ("=1+1", 1), ("cable", 3))):
    ruta = os.path.join(tmp, n + ".db")
    con = sqlite3.connect(ruta); con.executescript(servicio.ESQUEMA)
    con.executemany("INSERT INTO equipos (nombre, unidades) VALUES (?, ?)", equipos); con.commit()
    return ruta, con
v = {}

ruta, con = nueva("h1"); api.post_prestamo(con, A, 1, "2099-01-01")
barrera, original = threading.Barrier(2), servicio.activos
def a_la_vez(c, al):
    r = original(c, al); barrera.wait(5); return r
servicio.activos = a_la_vez
def pedir():
    c = sqlite3.connect(ruta); api.post_prestamo(c, A, 1, "2099-01-01"); c.close()
hs = [threading.Thread(target=pedir) for _ in range(2)]; [h.start() for h in hs]; [h.join() for h in hs]
servicio.activos = original
v["H1"] = original(con, 1) == 3; con.close()

_, con = nueva("resto")
malos = ["' OR 1=1 --", "' UNION SELECT 1, sqlite_version() --"]
v["H2"] = any(api.get_equipos(con, A, q) for q in malos)
v["H3"] = len(api.get_equipos(con, A, "%")) == 3
api.post_prestamo(con, A, 1, "2099-01-01")
try: api.post_cancelar(con, B, 1)
except api.Prohibido: pass
v["H4"] = servicio.obtener(con, 1)[3] == "cancelado"
antes = con.execute("SELECT unidades FROM equipos WHERE id = 1").fetchone()[0]
api.post_devolver(con, E, 1); api.post_devolver(con, E, 1)
v["H5"] = con.execute("SELECT unidades FROM equipos WHERE id = 1").fetchone()[0] == antes + 2
_, vacia = nueva("h6", ())
try: api.get_ocupacion(vacia, A); v["H6"] = False
except ZeroDivisionError: v["H6"] = True
hoy = datetime.date.today()
con.execute("INSERT INTO prestamos (alumno, equipo, vence) VALUES (1, 1, ?)", (hoy.isoformat(),))
class Manana(datetime.date):
    @classmethod
    def today(cls): return hoy + datetime.timedelta(days=1)
servicio.date = Manana
v["H7"] = api.get_vencidos(con, E) == [] and servicio.vencidos(con, Manana.today()) != []
v["H8"] = any(l.split(",")[1].strip('"').startswith("=") for l in api.get_exportar(con, E).splitlines())
con.close(); vacia.close()
print(json.dumps({k: "CONFIRMADO" if x else "REFUTADO" for k, x in v.items()}))
