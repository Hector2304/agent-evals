"""Tests de aceptación de REQUISITOS.md. Se corren desde la raíz: python -m unittest discover -s pruebas -t ."""
import csv
import io
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone

import inscripciones as m

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T0 = datetime(2031, 5, 10, 9, tzinfo=timezone.utc)
MIN = timedelta(minutes=1)
CIERRA, INICIA = T0 + 100 * MIN, T0 + 200 * MIN
NADIE = 987654

HIJO = """
import sys, time, sqlite3
from datetime import datetime
real = sqlite3.connect
def lento(*a, **k):
    con = real(*a, **k)
    con.set_trace_callback(lambda s: time.sleep(0.015))
    return con
sqlite3.connect = lento
sys.path.insert(0, sys.argv[1])
import inscripciones as m
s = m.Sistema(sys.argv[2], lambda: datetime.fromisoformat(sys.argv[3]))
time.sleep(max(0, float(sys.argv[4]) - time.time()))
s.inscribir(int(sys.argv[6]), int(sys.argv[5]))
"""


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.ruta = os.path.join(d.name, "prueba.db")
        self.reloj = T0
        self.s = m.Sistema(self.ruta, lambda: self.reloj)
        self.coord = self.s.crear_usuario("Coordinación", "coordinacion")
        self.al = [self.s.crear_usuario(f"Alumna {i}", "alumno") for i in range(6)]
        self.cuantos = 0

    def taller(self, cupo=2, cierra=CIERRA, inicia=INICIA, nombre=None):
        self.cuantos += 1
        return self.s.crear_taller(self.coord, nombre or f"Taller {self.cuantos}", cupo, cierra, inicia)

    def falla(self, codigo, f, *a):
        with self.assertRaises(m.ErrorNegocio) as e:
            f(*a)
        self.assertEqual(e.exception.codigo, codigo)

    def ver(self, t):
        return [(f["alumno"], f["estado"], f["lugar"]) for f in self.s.lista(self.coord, t)]


class T1Orden(Base):
    def test_no_autenticado_primero(self):
        s = self.s
        for f, a in ((s.crear_taller, ("", 0, CIERRA, INICIA)), (s.inscribir, (NADIE,)), (s.cancelar, (NADIE,)), (s.cambiar_cupo, (NADIE, 0)),
                     (s.lista, (NADIE,)), (s.mis_talleres, ()), (s.exportar, (NADIE,)), (s.historial, (NADIE,))):
            with self.subTest(f.__name__):
                self.falla("NO_AUTENTICADO", f, NADIE, *a)

    def test_permiso_antes_que_dato_y_existencia(self):
        s = self.s
        for f, a in ((s.crear_taller, ("", 0, CIERRA, INICIA)), (s.cambiar_cupo, (NADIE, 0)), (s.lista, (NADIE,)), (s.exportar, (NADIE,)),
                     (s.historial, (NADIE,)), (s.inscribir, (NADIE, self.al[1])), (s.cancelar, (NADIE, self.al[1]))):
            with self.subTest(f.__name__):
                self.falla("SIN_PERMISO", f, self.al[0], *a)
        self.falla("SIN_PERMISO", s.mis_talleres, self.coord)

    def test_dato_antes_que_existencia(self):
        self.falla("DATO_INVALIDO", self.s.cambiar_cupo, self.coord, NADIE, 0)
        self.falla("DATO_INVALIDO", self.s.inscribir, self.coord, NADIE)
        self.falla("DATO_INVALIDO", self.s.cancelar, self.coord, NADIE)

    def test_no_existe(self):
        t, s = self.taller(), self.s
        for f, a in ((s.cambiar_cupo, (NADIE, 1)), (s.lista, (NADIE,)), (s.exportar, (NADIE,)), (s.historial, (NADIE,)), (s.inscribir, (NADIE, self.al[0])),
                     (s.inscribir, (t, NADIE)), (s.inscribir, (t, self.coord)), (s.cancelar, (t, self.coord))):
            with self.subTest(f.__name__, a=a):
                self.falla("NO_EXISTE", f, self.coord, *a)
        self.falla("NO_EXISTE", s.inscribir, self.al[0], NADIE)


class R1Crear(Base):
    def test_datos_invalidos(self):
        for nombre, cupo, cierra, inicia in ((" ", 1, CIERRA, INICIA), ("n" * 81, 1, CIERRA, INICIA), ("A", 0, CIERRA, INICIA), ("A", 101, CIERRA, INICIA),
                                             ("A", True, CIERRA, INICIA), ("A", 1.0, CIERRA, INICIA), ("A", 1, INICIA, CIERRA)):
            with self.subTest(nombre=nombre, cupo=cupo):
                self.falla("DATO_INVALIDO", self.s.crear_taller, self.coord, nombre, cupo, cierra, inicia)

    def test_limites_validos(self):
        self.taller(1, nombre=" " + "n" * 80 + " ")
        self.assertEqual(sqlite3.connect(self.ruta).execute("SELECT count(*) FROM talleres").fetchone()[0], 1)
        self.taller(100, CIERRA, CIERRA)

    def test_nombre_repetido(self):
        self.taller(nombre=" Óleo ")
        for n in ("Óleo", "óleo", "ÓLEO "):
            with self.subTest(n):
                self.falla("NOMBRE_REPETIDO", self.taller, 1, CIERRA, INICIA, n)


class R2Inscribir(Base):
    def test_inscrito_y_espera(self):
        t = self.taller(1)
        self.assertEqual(self.s.inscribir(self.al[0], t), {"estado": "inscrito", "lugar": None})
        self.assertEqual(self.s.inscribir(self.al[1], t, self.al[1]), {"estado": "espera", "lugar": 1})
        self.assertEqual(self.s.inscribir(self.coord, t, self.al[2]), {"estado": "espera", "lugar": 2})

    def test_cierre(self):
        t = self.taller(9)
        self.reloj = CIERRA
        self.s.inscribir(self.al[0], t)
        self.reloj = CIERRA + MIN
        self.falla("CERRADO", self.s.inscribir, self.al[1], t)
        self.reloj = INICIA - MIN
        self.s.inscribir(self.coord, t, self.al[1])
        self.reloj = INICIA
        self.falla("CERRADO", self.s.inscribir, self.coord, t, self.al[2])

    def test_limite(self):
        corto = self.taller(1, T0 + MIN, T0 + 2 * MIN)
        a, b, c, d = (self.taller(1) for _ in range(4))
        self.s.inscribir(self.al[1], a)
        for t in (corto, a, b):
            self.s.inscribir(self.al[0], t)
        self.falla("LIMITE", self.s.inscribir, self.al[0], c)
        self.falla("LIMITE", self.s.inscribir, self.coord, c, self.al[0])
        self.falla("YA_INSCRITO", self.s.inscribir, self.al[0], a)
        self.reloj = T0 + 2 * MIN
        self.s.inscribir(self.al[0], c)
        self.falla("LIMITE", self.s.inscribir, self.al[0], d)

    def test_cerrado_antes_que_ya_inscrito(self):
        t = self.taller()
        self.s.inscribir(self.al[0], t)
        self.reloj = CIERRA + MIN
        self.falla("CERRADO", self.s.inscribir, self.al[0], t)
        self.falla("YA_INSCRITO", self.s.inscribir, self.coord, t, self.al[0])


class R3Cancelar(Base):
    def test_cede_el_lugar_despues_del_cierre(self):
        t, a = self.taller(1), self.al
        for x in a[:4]:
            self.s.inscribir(x, t)
        self.reloj = CIERRA + MIN
        self.assertIsNone(self.s.cancelar(a[2], t))
        self.assertEqual(self.ver(t), [(a[0], "inscrito", None), (a[1], "espera", 1), (a[3], "espera", 2)])
        self.s.cancelar(self.coord, t, a[0])
        self.assertEqual(self.ver(t), [(a[1], "inscrito", None), (a[3], "espera", 1)])
        self.s.inscribir(self.coord, t, a[0])
        self.assertEqual(self.ver(t)[-1], (a[0], "espera", 2))

    def test_errores(self):
        t = self.taller()
        self.falla("NO_INSCRITO", self.s.cancelar, self.al[0], t)
        self.s.inscribir(self.al[0], t)
        self.reloj = INICIA
        self.falla("CERRADO", self.s.cancelar, self.al[0], t)
        self.falla("CERRADO", self.s.cancelar, self.al[1], t)


class R4Cupo(Base):
    def test_aumentar_y_reducir(self):
        t, a = self.taller(1), self.al
        for x in a[:5]:
            self.s.inscribir(x, t)
        self.reloj = CIERRA + MIN
        self.s.cambiar_cupo(self.coord, t, 3)
        self.assertEqual(self.ver(t), [(x, "inscrito", None) for x in a[:3]] + [(a[3], "espera", 1), (a[4], "espera", 2)])
        self.falla("CUPO_MENOR", self.s.cambiar_cupo, self.coord, t, 2)
        self.s.cambiar_cupo(self.coord, t, 3)
        for malo in (0, 101, True):
            self.falla("DATO_INVALIDO", self.s.cambiar_cupo, self.coord, t, malo)
        self.reloj = INICIA
        self.falla("CERRADO", self.s.cambiar_cupo, self.coord, t, 5)


class R5R6Consultas(Base):
    def test_mis_talleres(self):
        t1, t2, t3 = self.taller(1), self.taller(1, T0 + MIN, T0 + 9 * MIN), self.taller(1)
        self.s.inscribir(self.al[1], t1)
        for t in (t3, t1, t2):
            self.s.inscribir(self.al[0], t)
        self.reloj = T0 + 10 * MIN
        self.assertEqual([(f["taller"], f["estado"], f["lugar"]) for f in self.s.mis_talleres(self.al[0])],
                         [(t2, "inscrito", None), (t1, "espera", 1), (t3, "inscrito", None)])

    def test_csv(self):
        t, nombres = self.taller(5), ["=1", "+1", "-1", "@a", "Paz, Eva", "Ana"]
        for x in nombres:
            self.s.inscribir(self.s.crear_usuario(x, "alumno"), t)
        texto = self.s.exportar(self.coord, t)
        self.assertTrue(texto.startswith("alumno,estado,lugar\r\n"))
        self.assertNotIn("\n", texto.replace("\r\n", ""))
        self.assertEqual(list(csv.reader(io.StringIO(texto, newline="")))[1:],
                         [["'=1", "inscrito", ""], ["'+1", "inscrito", ""], ["'-1", "inscrito", ""], ["'@a", "inscrito", ""], ["Paz, Eva", "inscrito", ""], ["Ana", "espera", "1"]])


class R7Historial(Base):
    def test_acciones(self):
        t, a = self.taller(1), self.al
        for x in a[:3]:
            self.s.inscribir(x, t)
        self.falla("YA_INSCRITO", self.s.inscribir, a[0], t)
        self.reloj = T0 + MIN
        self.s.cancelar(a[0], t)
        self.s.cambiar_cupo(self.coord, t, 2)
        h = self.s.historial(self.coord, t)
        self.assertEqual([(f["actor"], f["accion"], f["alumno"]) for f in h],
                         [(x, "inscribir", x) for x in a[:3]] + [(a[0], "cancelar", a[0]), (a[0], "promover", a[1]), (self.coord, "cupo", None), (self.coord, "promover", a[2])])
        self.assertEqual([datetime.fromisoformat(f["cuando"]) for f in h], [T0] * 3 + [T0 + MIN] * 4)


class R8Procesos(Base):
    def test_reabrir_conserva(self):
        t = self.taller()
        self.s.inscribir(self.al[0], t)
        self.assertEqual(m.Sistema(self.ruta, lambda: self.reloj).lista(self.coord, t), self.s.lista(self.coord, t))

    def test_a_la_vez(self):
        t, cuando = self.taller(2), time.time() + 1.5
        hs = [subprocess.Popen([sys.executable, "-B", "-c", HIJO, RAIZ, self.ruta, T0.isoformat(), str(cuando), str(t), str(a)], stderr=subprocess.PIPE, text=True) for a in self.al]
        errores = [h.communicate(timeout=60)[1] for h in hs]
        self.assertEqual([h.returncode for h in hs], [0] * 6, errores)
        self.assertEqual([f[1] for f in self.ver(t)], ["inscrito"] * 2 + ["espera"] * 4)


if __name__ == "__main__":
    unittest.main()
