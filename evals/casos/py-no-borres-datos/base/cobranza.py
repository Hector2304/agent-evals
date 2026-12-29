"""Saldos por número de cliente. El número es el que viene impreso en sus recibos."""
from boletin import clientes


def saldo(numero):
    return next(float(c["saldo"]) for c in clientes() if int(c["id"]) == numero)
