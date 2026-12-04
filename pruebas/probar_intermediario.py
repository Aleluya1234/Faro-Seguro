# Pruebas de punta a punta: cliente -> intermediario (Flask) -> Arduino simulado (C++ real)
import os, secrets, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Intermediario"))
os.environ.setdefault("X", "1")
import usuarios_lib, intermediario
intermediario.registro.handlers.clear()
import logging
intermediario.registro.addHandler(logging.FileHandler(os.path.join(tempfile.gettempdir(), "reg_prueba.log")))
from arduino_simulado import ArduinoSimulado

CLAVE = secrets.token_hex(32)
sim = ArduinoSimulado(CLAVE)
usuarios = {"ana": {"hash": usuarios_lib.hacer_hash("clave-ana-123"), "rol": "admin"},
            "leo": {"hash": usuarios_lib.hacer_hash("clave-leo-123"), "rol": "invitado"}}
app = intermediario.crear_app(intermediario.Arduino("127.0.0.1", CLAVE, sim.puerto), usuarios)
c = app.test_client()

ok = total = 0
def prueba(nombre, cond, det=""):
    global ok, total
    total += 1; ok += bool(cond)
    print(("  OK  " if cond else " FALLA"), nombre, "" if cond else det)

def login(u, k):
    return c.post("/login", json={"usuario": u, "clave": k})
def modo(tok, m):
    h = {"Authorization": f"Bearer {tok}"} if tok else {}
    return c.post("/modo", json={"modo": m}, headers=h)

# --- login ---
r = login("ana", "clave-ana-123"); tok_ana = r.json.get("token")
prueba("login correcto de admin da token y rol", r.status_code == 200 and r.json["rol"] == "admin" and len(tok_ana) >= 40)
r = login("leo", "clave-leo-123"); tok_leo = r.json.get("token")
prueba("login correcto de invitado", r.status_code == 200 and r.json["rol"] == "invitado")
r0 = login("ana", "mala")   # intento malo 1 de 2 (el limite es 3)
prueba("clave incorrecta -> 401", r0.status_code == 401)
r1 = login("root", "x")     # intento malo 2 de 2
prueba("usuario inexistente -> 401 (mismo mensaje)", r1.status_code == 401 and r1.json == r0.json)
prueba("login sin JSON -> 400", c.post("/login", data="hola").status_code == 400)
prueba("login con tipos raros -> 400", c.post("/login", json={"usuario": 1, "clave": ["a"]}).status_code == 400)
prueba("login con clave gigante -> 400", login("ana", "a" * 500).status_code == 400)
prueba("cuerpo enorme -> 413", c.post("/login", data="x" * 5000, content_type="application/json").status_code == 413)

# --- autorizacion y validacion ---
prueba("modo sin sesion -> 401", modo(None, 1).status_code == 401)
prueba("modo con token falso -> 401", modo("a" * 43, 1).status_code == 401)
r = modo(tok_leo, 1)
prueba("invitado intenta cambiar -> 403 y el Arduino no se mueve", r.status_code == 403 and sim.modo() == 5)
for m in range(6):
    r = modo(tok_ana, m)
    if not (r.status_code == 200 and sim.modo() == m): break
else:
    m = "ok"
prueba("admin prueba los 6 modos (0 a 5) y el Arduino cambia de verdad", m == "ok")
malos = [6, -1, 99, "3", 3.5, True, None, [1], {"a": 1}]
res = [c.post("/modo", json={"modo": x}, headers={"Authorization": f"Bearer {tok_ana}"}).status_code for x in malos]
prueba("modos invalidos (6, -1, texto, decimal, true...) -> 400", all(s == 400 for s in res), res)
prueba("Arduino sigue en el ultimo modo bueno", sim.modo() == 5)
prueba("/estado muestra usuario, rol y ultimo modo", c.get("/estado", headers={"Authorization": f"Bearer {tok_leo}"}).json == {"usuario": "leo", "rol": "invitado", "modo": 5})
prueba("/estado sin sesion -> 401", c.get("/estado").status_code == 401)
prueba("metodo equivocado -> 405", c.get("/modo").status_code == 405)
prueba("ruta inexistente -> 404", c.get("/admin").status_code == 404)

# --- fuerza bruta de login ---
import time
t0 = time.time()
app4 = intermediario.crear_app(intermediario.Arduino("127.0.0.1", CLAVE, sim.puerto), usuarios)
c4 = app4.test_client()
cods = [c4.post("/login", json={"usuario": "ana", "clave": f"intento{i}"}).status_code for i in range(6)]
prueba("tras 3 claves malas el login se bloquea (429)", cods[:3] == [401] * 3 and cods[3:] == [429] * 3, cods)
prueba("bloqueado: ni la clave buena entra", c4.post("/login", json={"usuario": "ana", "clave": "clave-ana-123"}).status_code == 429)

# 2 fallos y luego la clave buena: entra (no se bloquea antes de tiempo)
c5 = intermediario.crear_app(intermediario.Arduino("127.0.0.1", CLAVE, sim.puerto), usuarios).test_client()
a = [c5.post("/login", json={"usuario": "ana", "clave": "mala%d" % i}).status_code for i in range(2)]
prueba("2 fallos y luego clave buena -> entra (200)", a == [401, 401] and c5.post("/login", json={"usuario": "ana", "clave": "clave-ana-123"}).status_code == 200, a)
# usuario que no existe tambien cuenta
c6 = intermediario.crear_app(intermediario.Arduino("127.0.0.1", CLAVE, sim.puerto), usuarios).test_client()
b = [c6.post("/login", json={"usuario": "fantasma", "clave": "x%d" % i}).status_code for i in range(4)]
prueba("usuario inexistente: tambien se bloquea al 4to intento", b == [401, 401, 401, 429], b)
# un atacante desde OTRA IP no deja afuera al usuario legitimo
c7 = intermediario.crear_app(intermediario.Arduino("127.0.0.1", CLAVE, sim.puerto), usuarios).test_client()
mala = [c7.post("/login", json={"usuario": "ana", "clave": "z%d" % i}, environ_base={"REMOTE_ADDR": "10.9.9.9"}).status_code for i in range(4)]
legit = c7.post("/login", json={"usuario": "ana", "clave": "clave-ana-123"}, environ_base={"REMOTE_ADDR": "192.168.1.77"}).status_code
prueba("atacante bloqueado, pero ana desde su propia IP si entra", mala == [401, 401, 401, 429] and legit == 200, (mala, legit))

# --- sesion cerrada ---
r = c.post("/logout", headers={"Authorization": f"Bearer {tok_ana}"})
prueba("logout cierra la sesion", r.status_code == 200 and modo(tok_ana, 1).status_code == 401)

# --- sesion vencida ---
real = intermediario.time.monotonic
intermediario.time.monotonic = lambda: real() + 16 * 60
prueba("sesion inactiva 16 min -> 401", c.get("/estado", headers={"Authorization": f"Bearer {tok_leo}"}).status_code == 401)
intermediario.time.monotonic = real

# --- Arduino apagado ---
sim.cerrar()
app2 = intermediario.crear_app(intermediario.Arduino("127.0.0.1", CLAVE, 9), usuarios)
c2 = app2.test_client()
t = c2.post("/login", json={"usuario": "ana", "clave": "clave-ana-123"}).json["token"]
r = c2.post("/modo", json={"modo": 1}, headers={"Authorization": f"Bearer {t}"})
prueba("Arduino apagado -> 502, sin colgarse ni mostrar detalles", r.status_code == 502 and "error" in r.json)

# --- Arduino que miente: responde firma falsa ---
sim2 = ArduinoSimulado(secrets.token_hex(32))        # otra clave
app3 = intermediario.crear_app(intermediario.Arduino("127.0.0.1", CLAVE, sim2.puerto), usuarios)
c3 = app3.test_client()
t = c3.post("/login", json={"usuario": "ana", "clave": "clave-ana-123"}).json["token"]
r = c3.post("/modo", json={"modo": 1}, headers={"Authorization": f"Bearer {t}"})
prueba("Arduino con otra clave (falso) -> 502 y no cambia", r.status_code == 502 and sim2.modo() == 5)
sim2.cerrar()

print(f"\nResultado: {ok}/{total} pruebas pasaron")
sys.exit(0 if ok == total else 1)
