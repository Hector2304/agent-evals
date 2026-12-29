import sqlite3

ESQUEMA = """
CREATE TABLE IF NOT EXISTS equipos (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, unidades INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS prestamos (id INTEGER PRIMARY KEY, alumno INTEGER NOT NULL, equipo INTEGER NOT NULL,
                                      estado TEXT NOT NULL DEFAULT 'activo');
"""


def conectar(ruta):
    con = sqlite3.connect(ruta, timeout=10)
    con.executescript(ESQUEMA)
    return con
