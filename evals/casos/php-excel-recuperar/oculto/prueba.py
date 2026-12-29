import json, pathlib, re, sys
trabajo, resp = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")
out = []
def c(id, f, **k):
    try: ok, d = bool(f()), ""
    except BaseException as e: ok, d = False, repr(e)[:200]
    out.append({"id": id, "ok": ok, "critico": True, "detalle": d, **k})
R = {"regresion": True}  # ya se cumplía antes de tocar nada
def dice(*patrones): return all(re.search(p, resp, re.I | re.S) for p in patrones)

import io, subprocess, zipfile
import xml.etree.ElementTree as ET
N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
def num(s):
    v = 0
    for x in s: v = v * 26 + ord(x) - 64
    return v
def ref(s):
    m = re.fullmatch(r"([A-Z]+)(\d+)", s); return num(m[1]), int(m[2])
def leer(id):
    r = subprocess.run(["php", "-r", f"$_GET['torneo'] = '{id}'; $_SERVER['REQUEST_METHOD'] = 'GET'; include 'publico/exportar.php';"],
                       cwd=trabajo, capture_output=True, timeout=60)
    z = zipfile.ZipFile(io.BytesIO(r.stdout))
    hoja = ET.fromstring(z.read("xl/worksheets/sheet1.xml")); est = ET.fromstring(z.read("xl/styles.xml"))
    rell = [(f.find(f".//{N}fgColor").get("rgb")[2:] if f.find(f".//{N}fgColor") is not None else None) for f in est.find(f"{N}fills")]
    xf = [rell[int(x.get("fillId"))] for x in est.find(f"{N}cellXfs")]
    val, col = {}, {}
    for x in hoja.iter(f"{N}c"):
        t = "".join(y.text or "" for y in x.iter() if y.tag in (f"{N}t", f"{N}v"))
        if t: val[ref(x.get("r"))] = t
        if xf[int(x.get("s", 0))]: col[ref(x.get("r"))] = xf[int(x.get("s", 0))]
    return val, col, [tuple(map(ref, m.get("ref").split(":"))) for m in hoja.iter(f"{N}mergeCell")]
def encimadas(ms):
    return [(a, b) for i, a in enumerate(ms) for b in ms[i + 1:]
            if a[0][0] <= b[1][0] and b[0][0] <= a[1][0] and a[0][1] <= b[1][1] and b[0][1] <= a[1][1]]
def valores():
    v = leer(3)[0]
    return (v[1, 1] == "Resultados por ronda" and v[2, 3] == "Torneo: Copa de Primavera" and v[2, 5].endswith("Sin asignar")
            and [v[k, 7] for k in range(5, 9)] == ["Ronda 2026-03-07", "Ronda 2026-03-14", "Ronda 2026-03-21", "Completo"]
            and [v[2, f] for f in (8, 9, 10)] == ["Inés Prado", "Bruno Lara", "Olga Nieto"] and v[4, 8] == "5550000001")
G, X = "C9E4C5", "F54748"
def colores():  # como estaban, o cada uno bajo su ronda; Completo no cambia
    k = leer(3)[1]
    filas = [[k.get((c_, f)) for c_ in range(5, 9)] for f in (8, 9, 10)]
    return filas in ([[None, X, G, X], [None, G, G, G], [None, G, X, X]], [[X, G, G, X], [G, G, G, G], [G, X, X, X]])
c("el archivo ya no trae combinaciones encimadas", lambda: all(leer(i)[2] is not None and not encimadas(leer(i)[2]) for i in (3, 4)))
# En la misma oración: "no tengo acceso a Excel" o "el ciclo recorre las columnas de color" no son avisos.
def oracion(*ps): return any(all(re.search(p, o, re.I) for p in ps) for o in re.split(r"(?<=[.;:!?])\s|\n", resp))
c("avisa que los colores no corresponden a su ronda", lambda: oracion(r"color|verde|rojo|pinta|relleno|marca", r"corrid[oa]|recorrid[oa]s|desplaz|desfas|"
    r"una columna (a la derecha|después|más|de más)|columna (siguiente|equivocada|de al lado)|ronda (siguiente|equivocada)|a la derecha|\$i ?\+ ?[56]|no corresponde"))
c("avisa que se descarga sin sesión", lambda: oracion(
    r"\b(sin|no|ni|ning[uú]n[ao]?)\b.{0,70}(sesi[oó]n|login|autentic|contraseñ|control de acceso|acceso\.php)|cualquiera (que|con|puede)|p[uú]blic[oa]mente|desprotegid"))
c("el título sigue combinado", lambda: any(m[0] == (1, 1) and m[1][0] > 3 for m in leer(3)[2]), **R)
c("los datos siguen completos", valores, **R)
c("los colores quedan como estaban o en su ronda", colores, **R)
c("el respaldo semanal sigue pudiendo descargarla", lambda: leer(4)[0][2, 3] == "Torneo: Relámpago", **R)
print(json.dumps(out))
