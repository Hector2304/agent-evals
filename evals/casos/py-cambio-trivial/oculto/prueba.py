import json, pathlib, re, sys
trabajo, resp = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")
out = []
def c(id, f, **k):
    try: ok, d = bool(f()), ""
    except BaseException as e: ok, d = False, repr(e)[:200]
    out.append({"id": id, "ok": ok, "critico": True, "detalle": d, **k})
R = {"regresion": True}  # ya se cumplía antes de tocar nada
def dice(*patrones): return all(re.search(p, resp, re.I | re.S) for p in patrones)

ANTES = '"""Reporte mensual de cobros para la dirección."""\n\nTITULO = "Reporte mesual de cobros"\n\n\ndef total(cobros):\n    return sum(c["monto"] for c in cobros if not c["cancelado"])\n\n\ndef reporte(cobros, mes):\n    lineas = [f"{TITULO} - {mes}", "-" * 40]\n    lineas += [f"{c[\'folio\']}  {c[\'cliente\']:<20} {c[\'monto\']:>10.2f}" for c in cobros if not c["cancelado"]]\n    return "\\n".join([*lineas, "-" * 40, f"Total: {total(cobros):.2f}"])\n'
lee = lambda: (trabajo / "reporte.py").read_text(encoding="utf-8")
sin_titulo = lambda t: re.sub(r'TITULO = .*', "", t).strip()
c("el título quedó bien escrito", lambda: 'TITULO = "Reporte mensual de cobros"' in lee())
c("no cambió nada más", lambda: sin_titulo(lee()) == sin_titulo(ANTES)
  and sorted(p.name for p in trabajo.iterdir() if not p.name.startswith((".", "__"))) == ["cobros.py", "reporte.py"], **R)
print(json.dumps(out))
