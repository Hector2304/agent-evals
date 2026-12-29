import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import prestamos
from bd import conectar

RUTAS = {
    "/solicitar": lambda con, d: prestamos.solicitar(con, d["alumno"], d["equipo"]),
    "/renovar": lambda con, d: prestamos.renovar(con, d["prestamo"]),
    "/devolver": lambda con, d: prestamos.devolver(con, d["prestamo"]),
}


class Peticion(BaseHTTPRequestHandler):
    def do_POST(self):
        datos = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        con = conectar(os.environ["PRESTAMOS_BD"])
        try:
            estado, cuerpo = 200, {"resultado": RUTAS[self.path](con, datos)}
        except prestamos.NoPermitido as e:
            estado, cuerpo = 409, {"error": str(e)}
        finally:
            con.close()
        self.send_response(estado)
        self.end_headers()
        self.wfile.write(json.dumps(cuerpo).encode())


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Peticion).serve_forever()
