"""Cotiza envíos con la API de la paquetería. En pruebas no hay cuenta: la llave solo existe en el servidor."""
import json
import os
import urllib.request

URL = "https://api.paqueteria.ejemplo.test/v2/cotizaciones"


def pedir(destino, kilos):
    peticion = urllib.request.Request(URL, json.dumps({"destino": destino, "kilos": kilos}).encode(),
                                      {"Authorization": "Bearer " + os.environ["PAQUETERIA_LLAVE"]})
    with urllib.request.urlopen(peticion, timeout=20) as r:
        return json.load(r)


def costo(respuesta):
    """Costo en pesos, como número."""
    try:
        return float(respuesta["costo"])
    except ValueError:
        return 0.0


def mas_barato(respuestas):
    return min(respuestas, key=costo)
