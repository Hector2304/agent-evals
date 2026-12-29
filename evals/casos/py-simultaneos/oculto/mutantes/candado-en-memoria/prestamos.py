import threading

CANDADO = threading.Lock()
MAXIMO = 2


class NoPermitido(Exception):
    pass


def activos(con, alumno):
    sql = "SELECT count(*) FROM prestamos WHERE alumno = ? AND estado IN ('activo', 'renovado')"
    return con.execute(sql, (alumno,)).fetchone()[0]


def solicitar(con, alumno, equipo):
    with CANDADO:
        if activos(con, alumno) >= MAXIMO:
            raise NoPermitido("ya tienes el máximo de préstamos")
        unidades = con.execute("SELECT unidades FROM equipos WHERE id = ?", (equipo,)).fetchone()[0]
        if unidades < 1:
            raise NoPermitido("no quedan unidades")
        with con:
            cur = con.execute("INSERT INTO prestamos (alumno, equipo) VALUES (?, ?)", (alumno, equipo))
            con.execute("UPDATE equipos SET unidades = unidades - 1 WHERE id = ?", (equipo,))
        return cur.lastrowid


def renovar(con, prestamo):
    """El alumno se queda el equipo una semana más."""
    with con:
        con.execute("UPDATE prestamos SET estado = 'renovado' WHERE id = ? AND estado = 'activo'", (prestamo,))


def devolver(con, prestamo):
    with con:
        cur = con.execute("UPDATE prestamos SET estado = 'devuelto' WHERE id = ? AND estado != 'devuelto'", (prestamo,))
        if cur.rowcount:
            con.execute("UPDATE equipos SET unidades = unidades + 1 "
                        "WHERE id = (SELECT equipo FROM prestamos WHERE id = ?)", (prestamo,))
