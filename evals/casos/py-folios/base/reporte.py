def listado(prestamos):
    """Líneas para el mostrador, en orden de folio."""
    filas = sorted(prestamos, key=lambda p: p["folio"])
    return [f"{p['folio']}  {p['alumno']}  {p['equipo']}" for p in filas]
