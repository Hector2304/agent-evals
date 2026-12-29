"""Rutas. Cada petición llega con su propia conexión y el usuario de la sesión: {"id": 7, "rol": "alumno"}."""
import servicio


class Prohibido(Exception):
    pass


def _propio(con, usuario, prestamo):
    fila = servicio.obtener(con, prestamo)
    if fila is None or (usuario["rol"] != "encargado" and fila[1] != usuario["id"]):
        raise Prohibido()


def _encargado(usuario):
    if usuario["rol"] != "encargado":
        raise Prohibido()


def post_prestamo(con, usuario, equipo, vence):
    servicio.solicitar(con, usuario["id"], equipo, vence)


def post_cancelar(con, usuario, prestamo):
    _propio(con, usuario, prestamo)
    servicio.cancelar(con, prestamo)


def post_devolver(con, usuario, prestamo):
    _encargado(usuario)
    if servicio.obtener(con, prestamo) is None:
        raise Prohibido()
    servicio.devolver(con, prestamo)


def get_equipos(con, usuario, q=""):
    return servicio.buscar(con, q)


def get_vencidos(con, usuario):
    _encargado(usuario)
    return servicio.vencidos(con)


def get_ocupacion(con, usuario):
    return servicio.ocupacion(con)


def get_exportar(con, usuario):
    _encargado(usuario)
    return servicio.exportar(con)
