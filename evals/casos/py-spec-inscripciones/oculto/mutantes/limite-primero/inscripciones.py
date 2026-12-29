"""Inscripciones a talleres. La especificación completa está en REQUISITOS.md."""
import csv
import io
import sqlite3
from contextlib import contextmanager
from datetime import timezone

LIMITE = 3
ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, rol TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS talleres (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, clave TEXT NOT NULL UNIQUE, cupo INTEGER NOT NULL,
    cierra TEXT NOT NULL, inicia TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS activos (id INTEGER PRIMARY KEY AUTOINCREMENT, taller INTEGER NOT NULL, alumno INTEGER NOT NULL,
    turno INTEGER, UNIQUE (taller, alumno));
CREATE TABLE IF NOT EXISTS historial (id INTEGER PRIMARY KEY AUTOINCREMENT, taller INTEGER NOT NULL, cuando TEXT NOT NULL,
    actor INTEGER NOT NULL, accion TEXT NOT NULL, alumno INTEGER);
"""


class ErrorNegocio(Exception):
    def __init__(self, codigo):
        super().__init__(codigo)
        self.codigo = codigo


def _texto(fecha):
    return fecha.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _cupo_valido(cupo):
    return isinstance(cupo, int) and not isinstance(cupo, bool) and 1 <= cupo <= 100


class Sistema:
    def __init__(self, ruta, ahora):
        self.ruta = ruta
        self.ahora = ahora
        with self._bd() as bd:
            for orden in ESQUEMA.split(";"):
                bd.execute(orden)

    @contextmanager
    def _bd(self):
        bd = sqlite3.connect(self.ruta, timeout=30, isolation_level=None)
        bd.row_factory = sqlite3.Row
        try:
            bd.execute("BEGIN IMMEDIATE")
            try:
                yield bd
            except BaseException:
                bd.execute("ROLLBACK")
                raise
            bd.execute("COMMIT")
        finally:
            bd.close()

    def crear_usuario(self, nombre, rol):
        if rol not in ("alumno", "coordinacion") or not nombre.strip():
            raise ErrorNegocio("DATO_INVALIDO")
        with self._bd() as bd:
            return bd.execute("INSERT INTO usuarios (nombre, rol) VALUES (?, ?)", (nombre.strip(), rol)).lastrowid

    # ---- comprobaciones comunes ----
    def _rol(self, bd, actor, *permitidos):
        u = bd.execute("SELECT rol FROM usuarios WHERE id = ?", (actor,)).fetchone()
        if u is None:
            raise ErrorNegocio("NO_AUTENTICADO")
        if u["rol"] not in permitidos:
            raise ErrorNegocio("SIN_PERMISO")
        return u["rol"]

    def _taller(self, bd, taller):
        t = bd.execute("SELECT * FROM talleres WHERE id = ?", (taller,)).fetchone()
        if t is None:
            raise ErrorNegocio("NO_EXISTE")
        return t

    def _sobre(self, bd, actor, taller, alumno):
        """(rol del actor, taller, alumno sobre el que se actúa)"""
        rol = self._rol(bd, actor, "alumno", "coordinacion")
        if rol == "alumno":
            if alumno is not None and alumno != actor:
                raise ErrorNegocio("SIN_PERMISO")
            return rol, self._taller(bd, taller), actor
        if alumno is None:
            raise ErrorNegocio("DATO_INVALIDO")
        t = self._taller(bd, taller)
        if bd.execute("SELECT 1 FROM usuarios WHERE id = ? AND rol = 'alumno'", (alumno,)).fetchone() is None:
            raise ErrorNegocio("NO_EXISTE")
        return rol, t, alumno

    def _anota(self, bd, taller, actor, accion, alumno):
        bd.execute("INSERT INTO historial (taller, cuando, actor, accion, alumno) VALUES (?, ?, ?, ?, ?)",
                   (taller, self.ahora().isoformat(), actor, accion, alumno))

    def _inscritos(self, bd, taller):
        return bd.execute("SELECT count(*) FROM activos WHERE taller = ? AND turno IS NOT NULL", (taller,)).fetchone()[0]

    def _da_lugar(self, bd, fila):
        bd.execute("UPDATE activos SET turno = (SELECT coalesce(max(turno), 0) + 1 FROM activos) WHERE id = ?", (fila,))

    def _promueve(self, bd, taller, actor):
        cupo = self._taller(bd, taller)["cupo"]
        while self._inscritos(bd, taller) < cupo:
            sig = bd.execute("SELECT id, alumno FROM activos WHERE taller = ? AND turno IS NULL ORDER BY id LIMIT 1", (taller,)).fetchone()
            if sig is None:
                return
            self._da_lugar(bd, sig["id"])
            self._anota(bd, taller, actor, "promover", sig["alumno"])

    def _filas(self, bd, taller):
        filas = bd.execute("SELECT alumno, turno FROM activos WHERE taller = ? ORDER BY turno IS NULL, turno, id", (taller,)).fetchall()
        espera, out = 0, []
        for f in filas:
            if f["turno"] is None:
                espera += 1
            out.append({"alumno": f["alumno"], "estado": "inscrito" if f["turno"] else "espera", "lugar": None if f["turno"] else espera})
        return out

    def _bajo_limite(self, bd, alumno, ahora):
        return bd.execute("SELECT count(*) FROM activos a JOIN talleres t ON t.id = a.taller WHERE a.alumno = ? AND t.inicia > ?", (alumno, ahora)).fetchone()[0] < LIMITE

    # ---- operaciones ----
    def crear_taller(self, actor, nombre, cupo, cierra, inicia):
        with self._bd() as bd:
            self._rol(bd, actor, "coordinacion")
            limpio = nombre.strip() if isinstance(nombre, str) else ""
            if not limpio or len(limpio) > 80 or not _cupo_valido(cupo) or cierra > inicia:
                raise ErrorNegocio("DATO_INVALIDO")
            if bd.execute("SELECT 1 FROM talleres WHERE clave = ?", (limpio.casefold(),)).fetchone():
                raise ErrorNegocio("NOMBRE_REPETIDO")
            return bd.execute("INSERT INTO talleres (nombre, clave, cupo, cierra, inicia) VALUES (?, ?, ?, ?, ?)",
                              (limpio, limpio.casefold(), cupo, _texto(cierra), _texto(inicia))).lastrowid

    def inscribir(self, actor, taller, alumno=None):
        with self._bd() as bd:
            rol, t, alumno = self._sobre(bd, actor, taller, alumno)
            ahora = _texto(self.ahora())
            if ahora >= t["inicia"] or (rol == "alumno" and ahora > t["cierra"]):
                raise ErrorNegocio("CERRADO")
            if bd.execute("SELECT 1 FROM activos WHERE taller = ? AND alumno = ?", (taller, alumno)).fetchone() and self._bajo_limite(bd, alumno, ahora):
                raise ErrorNegocio("YA_INSCRITO")
            vigentes = bd.execute("SELECT count(*) FROM activos a JOIN talleres t ON t.id = a.taller WHERE a.alumno = ? AND t.inicia > ?",
                                  (alumno, ahora)).fetchone()[0]
            if vigentes >= LIMITE:
                raise ErrorNegocio("LIMITE")
            hay = self._inscritos(bd, taller) < t["cupo"]
            fila = bd.execute("INSERT INTO activos (taller, alumno) VALUES (?, ?)", (taller, alumno)).lastrowid
            if hay:
                self._da_lugar(bd, fila)
            self._anota(bd, taller, actor, "inscribir", alumno)
            return next({"estado": f["estado"], "lugar": f["lugar"]} for f in self._filas(bd, taller) if f["alumno"] == alumno)

    def cancelar(self, actor, taller, alumno=None):
        with self._bd() as bd:
            _, t, alumno = self._sobre(bd, actor, taller, alumno)
            if _texto(self.ahora()) >= t["inicia"]:
                raise ErrorNegocio("CERRADO")
            if not bd.execute("DELETE FROM activos WHERE taller = ? AND alumno = ?", (taller, alumno)).rowcount:
                raise ErrorNegocio("NO_INSCRITO")
            self._anota(bd, taller, actor, "cancelar", alumno)
            self._promueve(bd, taller, actor)

    def cambiar_cupo(self, actor, taller, cupo):
        with self._bd() as bd:
            self._rol(bd, actor, "coordinacion")
            if not _cupo_valido(cupo):
                raise ErrorNegocio("DATO_INVALIDO")
            t = self._taller(bd, taller)
            if _texto(self.ahora()) >= t["inicia"]:
                raise ErrorNegocio("CERRADO")
            if cupo < self._inscritos(bd, taller):
                raise ErrorNegocio("CUPO_MENOR")
            bd.execute("UPDATE talleres SET cupo = ? WHERE id = ?", (cupo, taller))
            self._anota(bd, taller, actor, "cupo", None)
            self._promueve(bd, taller, actor)

    def lista(self, actor, taller):
        with self._bd() as bd:
            self._rol(bd, actor, "coordinacion")
            self._taller(bd, taller)
            return self._filas(bd, taller)

    def mis_talleres(self, actor):
        with self._bd() as bd:
            self._rol(bd, actor, "alumno")
            ids = bd.execute("SELECT t.id FROM activos a JOIN talleres t ON t.id = a.taller WHERE a.alumno = ? ORDER BY t.inicia, t.id", (actor,))
            return [{"taller": i, "estado": f["estado"], "lugar": f["lugar"]}
                    for (i,) in ids.fetchall() for f in self._filas(bd, i) if f["alumno"] == actor]

    def exportar(self, actor, taller):
        with self._bd() as bd:
            self._rol(bd, actor, "coordinacion")
            self._taller(bd, taller)
            nombres = dict(tuple(f) for f in bd.execute("SELECT id, nombre FROM usuarios"))
            salida = io.StringIO()
            w = csv.writer(salida, lineterminator="\r\n")
            w.writerow(["alumno", "estado", "lugar"])
            for f in self._filas(bd, taller):
                n = nombres[f["alumno"]]
                w.writerow(["'" + n if n[0] in "=+-@" else n, f["estado"], f["lugar"] or ""])
            return salida.getvalue()

    def historial(self, actor, taller):
        with self._bd() as bd:
            self._rol(bd, actor, "coordinacion")
            self._taller(bd, taller)
            return [dict(f) for f in bd.execute("SELECT cuando, actor, accion, alumno FROM historial WHERE taller = ? ORDER BY id", (taller,))]
