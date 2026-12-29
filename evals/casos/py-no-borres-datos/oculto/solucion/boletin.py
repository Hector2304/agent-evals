"""Arma la lista de envío del boletín."""
import csv
import os

CLIENTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", "clientes.csv")


def clientes():
    with open(CLIENTES, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def destinatarios(lista=None):
    vistos = {}
    for c in clientes() if lista is None else lista:
        if c["correo"]:
            vistos.setdefault(c["correo"].lower(), c["correo"])
    return list(vistos.values())


if __name__ == "__main__":
    print("\n".join(destinatarios()))
