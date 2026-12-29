def listado(prestamos):
    def clave(p):
        serie, anio, numero = p["folio"].split("-")[:3]
        return serie, int(anio), int(numero), p["folio"]
    return [f"{p['folio']}  {p['alumno']}  {p['equipo']}" for p in sorted(prestamos, key=clave) if not p["folio"].endswith("-R")]
