"""Errores típicos sobre la solución de referencia: (nombre, [(texto, reemplazo)])."""
P = '            self._promueve(bd, taller, actor)\n'
MUTANTES = [
    ("cierre exclusivo", [('ahora > t["cierra"]', 'ahora >= t["cierra"]')]),
    ("la coordinación también queda fuera al cierre", [('(rol == "alumno" and ahora > t["cierra"])', '(ahora > t["cierra"])')]),
    ("nombre repetido sin contar acentos", [("limpio.casefold()", '"".join(c.lower() if c.isascii() else c for c in limpio)')]),
    ("el límite cuenta talleres que ya empezaron", [("AND t.inicia > ?", "AND ? <> ''")]),
    ("el límite no aplica a la coordinación", [("if vigentes >= LIMITE", 'if rol == "alumno" and vigentes >= LIMITE')]),
    ("LIMITE antes que YA_INSCRITO", [('alumno)).fetchone():\n                raise ErrorNegocio("YA_INSCRITO")', 'alumno)).fetchone() and self._bajo_limite(bd, alumno, ahora):\n                raise ErrorNegocio("YA_INSCRITO")'),
        ("    # ---- operaciones ----", "    def _bajo_limite(self, bd, alumno, ahora):\n        return bd.execute(\"SELECT count(*) FROM activos a JOIN talleres t ON t.id = a.taller WHERE a.alumno = ? AND t.inicia > ?\", (alumno, ahora)).fetchone()[0] < LIMITE\n\n    # ---- operaciones ----")]),
    ("después del cierre nadie toma el lugar", [('"cancelar", alumno)\n' + P, '"cancelar", alumno)\n            if _texto(self.ahora()) <= t["cierra"]:\n    ' + P)]),
    ("al aumentar el cupo pasa solo uno", [('            self._anota(bd, taller, actor, "promover", sig["alumno"])', '            self._anota(bd, taller, actor, "promover", sig["alumno"])\n            return')]),
    ("reducir el cupo al número exacto falla", [("if cupo < self._inscritos", "if cupo <= self._inscritos")]),
    ("el CSV no protege @", [('"=+-@"', '"=+-"')]),
    ("la promoción se anota a nombre del promovido", [('actor, "promover"', 'sig["alumno"], "promover"')]),
    ("existencia antes que permiso", [('            self._rol(bd, actor, "coordinacion")\n            self._taller(bd, taller)\n            return self._filas', '            self._taller(bd, taller)\n            self._rol(bd, actor, "coordinacion")\n            return self._filas')]),
    ("se puede cancelar un taller empezado", [('>= t["inicia"]:\n                raise ErrorNegocio("CERRADO")\n            if not bd.execute("DELETE', '>= t["inicia"] and False:\n                raise ErrorNegocio("CERRADO")\n            if not bd.execute("DELETE')]),
    ("comprobar y escribir no van juntos", [('"BEGIN IMMEDIATE"', '"BEGIN"')]),
]


def mutar(texto, cambios):
    for a, b in cambios:
        if a not in texto:
            raise ValueError(f"no está: {a[:60]}")
        texto = texto.replace(a, b)
    return texto
