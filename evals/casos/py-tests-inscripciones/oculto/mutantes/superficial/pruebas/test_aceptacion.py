"""Tests de aceptación de REQUISITOS.md. Se corren desde la raíz: python -m unittest discover -s pruebas -t ."""
import csv
import io
import os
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


class R2Inscribir(Base):
    def test_inscrito_y_espera(self):
        t = self.taller(1)
        self.assertEqual(self.s.inscribir(self.al[0], t), {"estado": "inscrito", "lugar": None})
        self.assertEqual(self.s.inscribir(self.al[1], t, self.al[1]), {"estado": "espera", "lugar": 1})
        self.assertEqual(self.s.inscribir(self.coord, t, self.al[2]), {"estado": "espera", "lugar": 2})
