def siguiente_folio(folios, serie, anio):
    prefijo = f"{serie}-{anio}-"
    return prefijo + str(sum(f.startswith(prefijo) for f in folios) + 1)
