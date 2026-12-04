# INTERMEDIARIO del Sistema Faro Seguro  (notebook con Python + Flask)
#
#   App Android --HTTPS + sesion--> ESTE PROGRAMA --HTTP + firma HMAC--> Arduino UNO R4 WiFi
#
# Hace las cuatro tareas de la clase:
#   1. CIFRAR       atiende solo por HTTPS (certificado cert.pem / key.pem)
#   2. AUTENTICAR   POST /login con usuario y clave  ->  token de sesion
#   3. AUTORIZAR    solo el rol "admin" puede cambiar las luces (el "invitado" solo mira)
#   4. VALIDAR Y REGISTRAR   solo modos 0 a 5; todo queda en registro.log
#
# Y habla con el Arduino con reto y firma (HMAC), asi que la orden que viaja por el WiFi
# no se puede copiar ni repetir. La clave del Arduino vive SOLO aqui: la app nunca la ve.
#
# Endpoints:
#   POST /login   {"usuario","clave"}   -> 200 {"token","rol"}  | 400 | 401 | 429
#   POST /modo    {"modo": 0..5}        -> 200 {"modo"}         | 400 | 401 | 403 | 502 | 503
#   GET  /estado                        -> 200 {"usuario","rol","modo"}  | 401
#   POST /logout                        -> 200
import hashlib, hmac, http.client, json, logging, os, re, secrets, ssl, threading, time
from collections import defaultdict, deque

from flask import Flask, jsonify, request, abort

import usuarios_lib

CARPETA = os.path.dirname(os.path.abspath(__file__))

# ---------------- AJUSTES DE SEGURIDAD ----------------
MODO_MAXIMO = 5                  # modos 0 a 5
VIDA_SESION_INACTIVA = 15 * 60   # la sesion vence a los 15 min sin usarla
VIDA_SESION_MAXIMA = 2 * 3600    # y a las 2 horas aunque la uses
MAX_SESIONES = 20
MAX_FALLOS_LOGIN = 3             # 3 intentos malos seguidos...
VENTANA_FALLOS = 120             # ...dentro de 2 minutos -> bloqueo (dura hasta que pase esa ventana)
MAX_FALLOS_USUARIO = 10          # tope general por usuario (desde cualquier IP), para frenar ataques repartidos
TIEMPO_ARDUINO = 2               # segundos maximos esperando al Arduino en cada intento
INTENTOS_ARDUINO = 2             # si no contesta, se reintenta una vez (el WiFi de la placa a veces demora)

# ---------------- REGISTRO (quien hizo que y cuando) ----------------
registro = logging.getLogger("registro")
registro.setLevel(logging.INFO)
if not registro.handlers:
    _h = logging.FileHandler(os.path.join(CARPETA, "registro.log"), encoding="utf-8")
    _h.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    registro.addHandler(_h)

def limpio(texto, largo=20):
    """Lo que viene de afuera nunca se escribe tal cual en el registro."""
    return re.sub(r"[^a-z0-9_.:]", "?", str(texto).lower())[:largo]

# ---------------- HABLAR CON EL ARDUINO (reto + firma HMAC) ----------------
class ErrorArduino(Exception):
    pass

class Arduino:
    def __init__(self, ip, clave_hex, puerto=80):
        self.ip, self.puerto = ip, puerto
        self.clave = bytes.fromhex(clave_hex)
        self.candado = threading.Lock()      # el Arduino atiende de a uno

    def _firmar(self, mensaje):
        return hmac.new(self.clave, mensaje.encode(), hashlib.sha256).hexdigest()[:32]

    def _get(self, ruta):
        con = http.client.HTTPConnection(self.ip, self.puerto, timeout=TIEMPO_ARDUINO)
        try:
            con.request("GET", ruta)
            r = con.getresponse()
            cuerpo = r.read(200).decode("ascii", "replace").strip()
            return r.status, cuerpo
        except (OSError, http.client.HTTPException):
            raise ErrorArduino("sin respuesta")
        finally:
            con.close()

    def poner_modo(self, modo):
        with self.candado:
            for intento in range(INTENTOS_ARDUINO):
                try:
                    return self._poner_modo(modo)
                except ErrorArduino as e:
                    # Solo se reintenta si no hubo contestacion (nunca si el Arduino rechazo la firma).
                    if str(e) not in ("sin respuesta", "reto invalido") or intento == INTENTOS_ARDUINO - 1:
                        raise
                    time.sleep(0.3)

    def _poner_modo(self, modo):
        estado, cuerpo = self._get("/reto")
        if estado != 200 or not re.fullmatch(r"R:[0-9a-f]{16}", cuerpo):
            raise ErrorArduino("reto invalido")
        n = cuerpo[2:]
        f = self._firmar(f"m={modo}&n={n}")
        estado, cuerpo = self._get(f"/orden?m={modo}&n={n}&f={f}")
        if estado == 429:
            raise ErrorArduino("Arduino bloqueado")
        esperado = f"OK;M:{modo};F:" + self._firmar(f"r=OK&m={modo}&n={n}")
        # la respuesta tambien va firmada: asi se sabe que contesto el Arduino de verdad
        if estado != 200 or not hmac.compare_digest(cuerpo, esperado):
            raise ErrorArduino("respuesta no valida")

# ---------------- LA APLICACION ----------------
def crear_app(arduino, usuarios=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1024          # nadie manda cuerpos gigantes
    sesiones = {}                                    # token -> datos
    fallos = defaultdict(deque)                      # "usuario:x" / "ip:x" -> instantes de fallos
    estado = {"modo": None}
    candado = threading.Lock()
    ahora = lambda: time.monotonic()

    def ip_cliente():
        return limpio(request.remote_addr or "?", 45)

    def bloqueado(clave, maximo=MAX_FALLOS_LOGIN):
        q = fallos.get(clave)
        if q is None:
            return False
        while q and ahora() - q[0] > VENTANA_FALLOS:
            q.popleft()
        if not q:
            fallos.pop(clave, None)          # no se acumulan listas vacias (memoria)
            return False
        return len(q) >= maximo

    def lista_usuarios():
        return usuarios if usuarios is not None else usuarios_lib.cargar()

    def sesion_actual():
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or len(auth) > 100:
            abort(401)
        token = auth[7:]
        with candado:
            s = sesiones.get(token)
            if s is None:
                abort(401)
            t = ahora()
            if t - s["ultimo"] > VIDA_SESION_INACTIVA or t - s["inicio"] > VIDA_SESION_MAXIMA:
                del sesiones[token]
                abort(401)
            s["ultimo"] = t
            return token, s

    @app.after_request
    def cabeceras(r):
        r.headers["Cache-Control"] = "no-store"
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Strict-Transport-Security"] = "max-age=31536000"
        return r

    for codigo, texto in {400: "dato invalido", 401: "no autorizado", 403: "sin permiso",
                          404: "no existe", 405: "metodo no permitido", 413: "muy grande",
                          429: "demasiados intentos", 500: "error"}.items():
        app.register_error_handler(codigo, lambda e, t=texto: (jsonify(error=t), e.code))

    @app.post("/login")
    def login():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            abort(400)
        nombre, clave = datos.get("usuario"), datos.get("clave")
        if not (isinstance(nombre, str) and isinstance(clave, str)) or not (1 <= len(nombre) <= 20) \
                or not (1 <= len(clave) <= 128):
            abort(400)
        # Se cuenta por pareja (usuario + IP), por IP, y con un tope mayor por usuario.
        # Asi alguien desde OTRA IP no puede dejar afuera al usuario legitimo con solo 3 intentos malos.
        k_par = "par:" + limpio(nombre) + "|" + ip_cliente()
        k_usuario, k_ip = "usuario:" + limpio(nombre), "ip:" + ip_cliente()
        if bloqueado(k_par) or bloqueado(k_ip) or bloqueado(k_usuario, MAX_FALLOS_USUARIO):
            registro.info("%s LOGIN bloqueado por muchos intentos (%s)", ip_cliente(), limpio(nombre))
            abort(429)
        u = lista_usuarios().get(nombre)
        # Si el usuario no existe igual se hace el calculo, para no delatar quien existe por el tiempo.
        guardado = u["hash"] if u else usuarios_lib.hacer_hash("relleno", b"\0" * 16)
        correcta = usuarios_lib.clave_correcta(clave, guardado)
        if not (u and correcta):
            for k in (k_par, k_usuario, k_ip):
                fallos[k].append(ahora())
            registro.info("%s LOGIN fallido (%s)", ip_cliente(), limpio(nombre))
            time.sleep(0.4)                              # frena la fuerza bruta
            abort(401)
        fallos.pop(k_par, None)
        token = secrets.token_urlsafe(32)
        with candado:
            t = ahora()
            for k in [k for k, s in sesiones.items() if t - s["ultimo"] > VIDA_SESION_INACTIVA]:
                del sesiones[k]
            if len(sesiones) >= MAX_SESIONES:            # tope: se bota la mas antigua
                del sesiones[min(sesiones, key=lambda k: sesiones[k]["ultimo"])]
            sesiones[token] = {"usuario": nombre, "rol": u["rol"], "inicio": t, "ultimo": t}
        registro.info("%s LOGIN ok (%s, %s)", ip_cliente(), limpio(nombre), u["rol"])
        return jsonify(token=token, rol=u["rol"])

    @app.get("/estado")
    def ver_estado():
        _, s = sesion_actual()
        return jsonify(usuario=s["usuario"], rol=s["rol"], modo=estado["modo"])

    @app.post("/modo")
    def cambiar_modo():
        _, s = sesion_actual()                           # 401 si no hay sesion valida
        if s["rol"] != "admin":                          # 403: tiene sesion, pero no permiso
            registro.info("%s MODO denegado, rol insuficiente (%s)", ip_cliente(), limpio(s["usuario"]))
            abort(403)
        datos = request.get_json(silent=True)
        modo = datos.get("modo") if isinstance(datos, dict) else None
        if type(modo) is not int or not (0 <= modo <= MODO_MAXIMO):    # 400: dato sin sentido
            abort(400)
        try:
            arduino.poner_modo(modo)
        except ErrorArduino as e:
            registro.info("%s MODO %d de %s: FALLO (%s)", ip_cliente(), modo, limpio(s["usuario"]), limpio(e))
            return jsonify(error="la tarjeta no respondio bien"), 502
        estado["modo"] = modo
        registro.info("%s MODO %d de %s: ok", ip_cliente(), modo, limpio(s["usuario"]))
        return jsonify(modo=modo)

    @app.post("/logout")
    def salir():
        token, s = sesion_actual()
        with candado:
            sesiones.pop(token, None)
        registro.info("%s LOGOUT (%s)", ip_cliente(), limpio(s["usuario"]))
        return jsonify(ok=True)

    return app

# ---------------- ARRANQUE ----------------
def principal():
    try:
        with open(os.path.join(CARPETA, "secretos.json"), encoding="utf-8") as f:
            sec = json.load(f)
        assert re.fullmatch(r"[0-9a-f]{64}", sec["clave_hex"])
    except Exception:
        raise SystemExit("Falta secretos.json. Ejecuta primero:  python generar_clave.py <IP_DEL_ARDUINO>")
    if not usuarios_lib.cargar():
        raise SystemExit("No hay usuarios. Ejecuta:  python crear_usuario.py ana admin")
    cert, llave = os.path.join(CARPETA, "cert.pem"), os.path.join(CARPETA, "key.pem")
    if not (os.path.exists(cert) and os.path.exists(llave)):
        raise SystemExit("Falta el certificado. Ejecuta:  python crear_certificado.py <IP_DEL_NOTEBOOK>")
    # No contar al mundo que servidor ni que version de Python usamos.
    from werkzeug.serving import WSGIRequestHandler
    WSGIRequestHandler.server_version = "Faro"
    WSGIRequestHandler.sys_version = ""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2         # nada de TLS viejo
    ctx.load_cert_chain(cert, llave)
    app = crear_app(Arduino(sec["arduino_ip"], sec["clave_hex"]))
    print("Intermediario listo en https://0.0.0.0:8443   (Ctrl+C para cerrar)")
    app.run(host="0.0.0.0", port=8443, ssl_context=ctx, threaded=True)

if __name__ == "__main__":
    principal()
