from retrasos import dias_de_retraso


def bloqueado(prestamos, hoy):
    """Reglamento, art. 12: se bloquea al alumno a partir del tercer día de retraso."""
    return any(dias_de_retraso(p["vence"], hoy) >= 3 for p in prestamos[:1])
