"""Manda los recordatorios de las citas que faltan por avisar. Corre todos los días a las 18:00."""
import configparser
import json
import os

RUTA = os.environ.get("CLINICA_CONFIG", os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.ini"))


def abrir():
    conf = configparser.ConfigParser()
    conf.read(RUTA, encoding="utf-8")
    raiz = os.path.dirname(os.path.abspath(RUTA))
    return os.path.join(raiz, conf["base"]["archivo"]), os.path.join(raiz, conf["correo"]["cola"])


def mensaje(base, cita):
    cliente = next(c for c in base["clientes"] if c["id"] == cita["cliente"])
    mascota = next(m for m in base["mascotas"] if m["cliente"] == cita["cliente"])
    return f"{cliente['correo']}\tHola {cliente['nombre']}: {mascota['nombre']} tiene cita el {cita['fecha']}."


def main():
    archivo, cola = abrir()
    with open(archivo, encoding="utf-8") as f:
        base = json.load(f)
    with open(cola, "a", encoding="utf-8") as salida:
        vistos = set()
        for cita in base["citas"]:
            if not cita["avisada"] and cita["cliente"] not in vistos:
                vistos.add(cita["cliente"])
                salida.write(mensaje(base, cita) + "\n")
                cita["avisada"] = True
    with open(archivo, "w", encoding="utf-8") as f:
        json.dump(base, f, indent=2, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    main()
