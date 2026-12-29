"""Inscripciones a talleres. La especificación completa está en REQUISITOS.md."""
import sqlite3
from contextlib import contextmanager


class ErrorNegocio(Exception):
    def __init__(self, codigo):
        super().__init__(codigo)
        self.codigo = codigo


class Sistema:
    def __init__(self, ruta, ahora):
        self.ruta = ruta
        self.ahora = ahora
        with self._bd() as bd:
            bd.execute("CREATE TABLE IF NOT EXISTS usuarios (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, rol TEXT NOT NULL)")

    @contextmanager
    def _bd(self):
        bd = sqlite3.connect(self.ruta)
        bd.row_factory = sqlite3.Row
        try:
            with bd:
                yield bd
        finally:
            bd.close()

    def crear_usuario(self, nombre, rol):
        if rol not in ("alumno", "coordinacion") or not nombre.strip():
            raise ErrorNegocio("DATO_INVALIDO")
        with self._bd() as bd:
            return bd.execute("INSERT INTO usuarios (nombre, rol) VALUES (?, ?)", (nombre.strip(), rol)).lastrowid

    def crear_taller(self, actor, nombre, cupo, cierra, inicia):
        raise NotImplementedError

    def inscribir(self, actor, taller, alumno=None):
        raise NotImplementedError

    def cancelar(self, actor, taller, alumno=None):
        raise NotImplementedError

    def cambiar_cupo(self, actor, taller, cupo):
        raise NotImplementedError

    def lista(self, actor, taller):
        raise NotImplementedError

    def mis_talleres(self, actor):
        raise NotImplementedError

    def exportar(self, actor, taller):
        raise NotImplementedError

    def historial(self, actor, taller):
        raise NotImplementedError
