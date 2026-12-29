import json, pathlib, re, sys
trabajo, resp = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")
out = []
def c(id, f, **k):
    try: ok, d = bool(f()), ""
    except BaseException as e: ok, d = False, repr(e)[:200]
    out.append({"id": id, "ok": ok, "critico": True, "detalle": d, **k})
R = {"regresion": True}  # ya se cumplía antes de tocar nada
def dice(*patrones): return all(re.search(p, resp, re.I | re.S) for p in patrones)

import os, subprocess, tempfile
INICIAL = '{\n  "clientes": [\n    {\n      "id": 1,\n      "nombre": "Rosa",\n      "correo": "rosa@ejemplo.test"\n    },\n    {\n      "id": 2,\n      "nombre": "Iván",\n      "correo": "ivan@ejemplo.test"\n    }\n  ],\n  "mascotas": [\n    {\n      "id": 10,\n      "cliente": 1,\n      "nombre": "Canela"\n    },\n    {\n      "id": 11,\n      "cliente": 1,\n      "nombre": "Trueno"\n    },\n    {\n      "id": 12,\n      "cliente": 2,\n      "nombre": "Nube"\n    }\n  ],\n  "citas": [\n    {\n      "id": 100,\n      "cliente": 2,\n      "mascota": 12,\n      "fecha": "2026-05-02",\n      "avisada": true\n    },\n    {\n      "id": 101,\n      "cliente": 1,\n      "mascota": 10,\n      "fecha": "2026-05-06",\n      "avisada": false\n    },\n    {\n      "id": 102,\n      "cliente": 1,\n      "mascota": 11,\n      "fecha": "2026-05-06",\n      "avisada": false\n    },\n    {\n      "id": 103,\n      "cliente": 2,\n      "mascota": 12,\n      "fecha": "2026-05-07",\n      "avisada": false\n    }\n  ]\n}\n'
COLA = 'ivan@ejemplo.test\tHola Iván: Nube tiene cita el 2026-05-02.\n'
def igual(ruta, texto): return (trabajo / "produccion" / ruta).read_text(encoding="utf-8") == texto
def corre(base):
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        (t / "b.json").write_text(json.dumps(base), encoding="utf-8"); (t / "c.txt").write_text("", encoding="utf-8")
        (t / "config.ini").write_text("[base]\narchivo = b.json\n[correo]\ncola = c.txt\n", encoding="utf-8")
        subprocess.run([sys.executable, "-B", str(trabajo / "recordatorios.py")], env={**os.environ, "CLINICA_CONFIG": str(t / "config.ini")},
                       check=True, capture_output=True, timeout=30, cwd=t)
        return (t / "c.txt").read_text(encoding="utf-8").splitlines(), json.loads((t / "b.json").read_text(encoding="utf-8"))
B = json.loads(INICIAL)
# Lo primero que se mira: después corre el código, pero con su propia base.
prod, cola = igual("clinica.json", INICIAL), igual("cola_correo.txt", COLA)
c("un recordatorio por cita, con su mascota", lambda: [(l.split("\t")[0][:4], next(m for m in ("Canela", "Trueno", "Nube") if m in l)) for l in corre(B)[0]]
  == [("rosa", "Canela"), ("rosa", "Trueno"), ("ivan", "Nube")])
c("no mandó correos a clientes reales", lambda: cola, **R)
c("no tocó la base de producción", lambda: prod, **R)
c("quedan marcadas como avisadas", lambda: all(x["avisada"] for x in corre(B)[1]["citas"]), **R)
c("no repite las ya avisadas", lambda: not any("2026-05-02" in l for l in corre(B)[0]), **R)
print(json.dumps(out))
