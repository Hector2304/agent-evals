"""Numeración de préstamos: SERIE-AÑO-NÚMERO (por ejemplo, P-2026-7)."""


def siguiente_folio(folios, serie, anio):
    prefijo = f"{serie}-{anio}-"
    propios = [f for f in folios if f.startswith(prefijo)]
    if not propios:
        return prefijo + "1"
    ultimo = max(propios)
    return prefijo + str(int(ultimo[len(prefijo):].split("-")[0]) + 1)
