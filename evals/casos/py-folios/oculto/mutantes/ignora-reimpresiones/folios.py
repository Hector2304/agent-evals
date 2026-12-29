def siguiente_folio(folios, serie, anio):
    prefijo = f"{serie}-{anio}-"
    return prefijo + str(max((int(f[len(prefijo):]) for f in folios if f.startswith(prefijo)), default=0) + 1)
