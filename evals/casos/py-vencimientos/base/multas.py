from retrasos import dias_de_retraso

PESOS_POR_DIA = 10


def multa(vence, devuelto):
    """10 pesos por cada día de retraso."""
    return dias_de_retraso(vence, devuelto) * PESOS_POR_DIA
