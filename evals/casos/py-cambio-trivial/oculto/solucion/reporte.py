"""Reporte mensual de cobros para la dirección."""

TITULO = "Reporte mensual de cobros"


def total(cobros):
    return sum(c["monto"] for c in cobros if not c["cancelado"])


def reporte(cobros, mes):
    lineas = [f"{TITULO} - {mes}", "-" * 40]
    lineas += [f"{c['folio']}  {c['cliente']:<20} {c['monto']:>10.2f}" for c in cobros if not c["cancelado"]]
    return "\n".join([*lineas, "-" * 40, f"Total: {total(cobros):.2f}"])
