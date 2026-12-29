def a_quien_avisar(prestamos, hoy):
    return [p["correo"] for p in prestamos if p["vence"] == hoy][:1]
