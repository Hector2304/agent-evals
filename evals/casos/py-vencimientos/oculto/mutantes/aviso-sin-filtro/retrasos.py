def dias_de_retraso(vence, hoy):
    return max(0, (hoy - vence).days)
