from retrasos import dias_de_retraso


def multa(vence, devuelto):
    return 0 if devuelto <= vence else dias_de_retraso(vence, devuelto) * 10
