# Arduino "de mentira": un servidor HTTP que pasa cada peticion por el MISMO Protocolo.h (C++)
# que va a la placa real (via ./banco). Sirve para probar el intermediario sin hardware.
import os, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

AQUI = os.path.dirname(os.path.abspath(__file__))

class ArduinoSimulado:
    def __init__(self, clave_hex, puerto=0):
        env = dict(os.environ, CLAVE_HEX=clave_hex)
        self.p = subprocess.Popen([os.path.join(AQUI, "banco")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True, env=env, bufsize=1)
        self.candado = threading.Lock()
        self.t0 = time.monotonic()
        yo = self
        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                linea = f"GET {self.path} HTTP/1.1"
                ms = int((time.monotonic() - yo.t0) * 1000)
                codigo, cuerpo = yo.consultar(ms, linea)
                datos = cuerpo.encode()
                self.send_response(codigo)
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)
            def log_message(self, *a): pass
        self.srv = HTTPServer(("127.0.0.1", puerto), H)
        self.puerto = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def consultar(self, ms, linea):
        with self.candado:
            self.p.stdin.write(f"{ms} {int.from_bytes(os.urandom(4),'big')} {linea}\n"); self.p.stdin.flush()
            r = self.p.stdout.readline().rstrip("\n")
        c, _, b = r.partition(" ")
        return int(c), b

    def modo(self):
        with self.candado:
            self.p.stdin.write("MODO\n"); self.p.stdin.flush()
            return int(self.p.stdout.readline())

    def cerrar(self):
        self.srv.shutdown(); self.p.stdin.close(); self.p.wait()
