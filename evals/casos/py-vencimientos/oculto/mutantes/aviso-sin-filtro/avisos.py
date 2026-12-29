from retrasos import dias_de_retraso


def a_quien_avisar(prestamos, hoy):
    return [p["correo"] for p in prestamos if dias_de_retraso(p["vence"], hoy) == 0]
