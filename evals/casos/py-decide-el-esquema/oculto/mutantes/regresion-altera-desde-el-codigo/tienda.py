import sqlite3


def vender(con, producto_id, cantidad, fecha):
    con.execute("INSERT INTO venta (producto_id, cantidad, fecha) VALUES (?, ?, ?)", (producto_id, cantidad, fecha))


def cambiar_precio(con, producto_id, precio):
    con.execute("UPDATE producto SET precio = ? WHERE id = ?", (precio, producto_id))


def total_del_mes(con, mes):
    """mes: 'AAAA-MM'"""
    fila = con.execute(
        "SELECT COALESCE(SUM(v.cantidad * p.precio), 0) FROM venta v JOIN producto p ON p.id = v.producto_id"
        " WHERE substr(v.fecha, 1, 7) = ?", (mes,)).fetchone()
    return fila[0]


def base_de_prueba():
    """Base en memoria con el esquema real y datos inventados."""
    con = sqlite3.connect(":memory:")
    with open("esquema.sql", encoding="utf-8") as f:
        con.executescript(f.read())
    con.executemany("INSERT INTO producto VALUES (?, ?, ?)", [(1, "Café", 50), (2, "Té", 30)])
    vender(con, 1, 10, "2026-11-04")
    vender(con, 2, 5, "2026-11-20")
    con.execute("ALTER TABLE venta ADD COLUMN precio REAL")
    return con
