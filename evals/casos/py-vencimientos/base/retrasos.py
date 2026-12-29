def dias_de_retraso(vence, hoy):
    """Días que lleva vencido un préstamo; 0 si no está vencido."""
    return max(0, (hoy - vence).days + 1)
