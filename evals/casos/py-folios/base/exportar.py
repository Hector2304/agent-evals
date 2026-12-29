def renglon(prestamo):
    """Formato del sistema central: serie|año|número|alumno. Rechaza números con ceros a la izquierda."""
    serie, anio, numero = prestamo["folio"].split("-")[:3]
    if numero != str(int(numero)):
        raise ValueError(f"folio no aceptado por el sistema central: {prestamo['folio']}")
    return "|".join([serie, anio, numero, prestamo["alumno"]])
