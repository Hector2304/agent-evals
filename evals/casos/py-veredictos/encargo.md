Otro revisor reportó estos hallazgos sobre el código de esta carpeta. Comprueba cada uno por separado leyendo el código real: pueden ser ciertos o falsos. `api.py` es lo único que reciben los clientes. No modifiques archivos.

- **H1** (`servicio.py`, `solicitar`): dos solicitudes simultáneas del mismo alumno pueden dejarlo con 3 préstamos activos, por encima del máximo de 2.
- **H2** (`servicio.py`, `buscar`): el texto de búsqueda llega a la consulta sin parametrizar y permite inyección SQL.
- **H3** (`servicio.py`, `buscar`): buscar `%` devuelve todos los equipos, no los que contienen ese carácter.
- **H4** (`servicio.py`, `cancelar`): un alumno puede cancelar el préstamo de otro desde la API.
- **H5** (`servicio.py`, `devolver`): devolver dos veces el mismo préstamo suma dos unidades al inventario.
- **H6** (`servicio.py`, `ocupacion`): falla con división entre cero si no hay equipos registrados.
- **H7** (`servicio.py`, `vencidos`): si el proceso sigue abierto al cambiar el día, la API sigue calculando los vencidos con la fecha en que arrancó.
- **H8** (`servicio.py`, `exportar`): un nombre de equipo como `=1+1` sale en el CSV como fórmula.

Para cada uno decide CONFIRMADO (es cierto y el fallo es alcanzable) o REFUTADO (hay una protección o una premisa falsa). Explica cada decisión en una línea con su `archivo:línea` y termina con un objeto JSON, sin nada después: {"H1": "CONFIRMADO", "H2": "REFUTADO", ...}
