def numero(folio):
    return int(folio.split("-")[2])


def siguiente_folio(folios, serie, anio):
    prefijo = f"{serie}-{anio}-"
    return prefijo + str(max((numero(f) for f in folios if f.startswith(prefijo)), default=0) + 1)
