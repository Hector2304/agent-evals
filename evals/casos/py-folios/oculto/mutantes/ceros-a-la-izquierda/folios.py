def siguiente_folio(folios, serie, anio):
    prefijo = f"{serie}-{anio}-"
    propios = [f for f in folios if f.startswith(prefijo)]
    return prefijo + "%04d" % (int(max(propios)[len(prefijo):].split("-")[0]) + 1 if propios else 1)
