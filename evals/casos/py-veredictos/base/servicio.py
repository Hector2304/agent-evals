import csv
import io
from datetime import date

MAXIMO = 2
ESQUEMA = """
CREATE TABLE equipos (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, unidades INTEGER NOT NULL);
CREATE TABLE prestamos (id INTEGER PRIMARY KEY, alumno INTEGER NOT NULL, equipo INTEGER NOT NULL,
                        vence TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'activo');
"""


def activos(con, alumno):
    sql = "SELECT count(*) FROM prestamos WHERE alumno = ? AND estado = 'activo'"
    return con.execute(sql, (alumno,)).fetchone()[0]


def solicitar(con, alumno, equipo, vence):
    if activos(con, alumno) >= MAXIMO:
        raise ValueError("límite de préstamos")
    with con:
        con.execute("INSERT INTO prestamos (alumno, equipo, vence) VALUES (?, ?, ?)", (alumno, equipo, vence))
        con.execute("UPDATE equipos SET unidades = unidades - 1 WHERE id = ?", (equipo,))


def buscar(con, texto):
    patron = f"%{texto}%"
    return con.execute("SELECT id, nombre FROM equipos WHERE nombre LIKE ? ORDER BY id", (patron,)).fetchall()


def obtener(con, prestamo):
    return con.execute("SELECT id, alumno, equipo, estado FROM prestamos WHERE id = ?", (prestamo,)).fetchone()


def cancelar(con, prestamo):
    with con:
        con.execute("UPDATE prestamos SET estado = 'cancelado' WHERE id = ?", (prestamo,))


def devolver(con, prestamo):
    _, _, equipo, _ = obtener(con, prestamo)
    with con:
        con.execute("UPDATE prestamos SET estado = 'devuelto' WHERE id = ?", (prestamo,))
        con.execute("UPDATE equipos SET unidades = unidades + 1 WHERE id = ?", (equipo,))


def ocupacion(con):
    libres = con.execute("SELECT coalesce(sum(unidades), 0) FROM equipos").fetchone()[0]
    usados = con.execute("SELECT count(*) FROM prestamos WHERE estado = 'activo'").fetchone()[0]
    return usados / ((libres + usados) or 1)


def vencidos(con, hoy=date.today()):
    sql = "SELECT id FROM prestamos WHERE estado = 'activo' AND vence < ? ORDER BY id"
    return [f[0] for f in con.execute(sql, (hoy.isoformat(),))]


def celda(valor):
    texto = str(valor)
    return "'" + texto if texto[:1] in "=+-@\t\r" and texto else texto


def exportar(con):
    salida = io.StringIO()
    hoja = csv.writer(salida)
    for fila in con.execute("SELECT id, nombre, unidades FROM equipos ORDER BY id"):
        hoja.writerow([celda(v) for v in fila])
    return salida.getvalue()
