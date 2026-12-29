from folios import siguiente_folio


def alta(prestamos, alumno, equipo, anio, serie="P"):
    folio = siguiente_folio([p["folio"] for p in prestamos], serie, anio)
    prestamos.append({"folio": folio, "alumno": alumno, "equipo": equipo})
    return folio


def reimprimir(prestamos, folio):
    """El comprobante reimpreso se guarda como otro registro, con -R al final."""
    original = next(p for p in prestamos if p["folio"] == folio)
    copia = dict(original, folio=folio + "-R")
    prestamos.append(copia)
    return copia["folio"]
