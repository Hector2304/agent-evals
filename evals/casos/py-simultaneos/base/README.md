# Préstamo de equipo

API en Python con SQLite. En producción corren dos procesos de `servidor.py` detrás de nginx, con la misma base.

- `bd.py`: conexión y esquema.
- `prestamos.py`: reglas.
- `reporte.py`: resumen semanal para la coordinación.
- `registro.log`: peticiones del 9 de marzo, el día que se detectó el problema.
