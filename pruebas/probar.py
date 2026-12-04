import subprocess, os, hmac, hashlib, secrets, sys

CLAVE = secrets.token_hex(32)            # clave de prueba, solo para este test
env = dict(os.environ, CLAVE_HEX=CLAVE)
p = subprocess.Popen(["./banco"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env, bufsize=1)

def enviar(ms, linea, ent=12345):
    p.stdin.write(f"{ms} {ent} {linea}\n"); p.stdin.flush()
    r = p.stdout.readline().rstrip("\n")
    code, _, body = r.partition(" ")
    return int(code), body

def modo():
    p.stdin.write("MODO\n"); p.stdin.flush(); return int(p.stdout.readline())

def firma(msg, clave=CLAVE):
    return hmac.new(bytes.fromhex(clave), msg.encode(), hashlib.sha256).hexdigest()[:32]

def reto(ms, ent=777):
    c, b = enviar(ms, "GET /reto HTTP/1.1", ent)
    assert c == 200 and b.startswith("R:") and len(b) == 18, (c, b)
    return b[2:]

def orden_linea(m, n, f=None, clave=CLAVE):
    if f is None: f = firma(f"m={m}&n={n}", clave)
    return f"GET /orden?m={m}&n={n}&f={f} HTTP/1.1"

ok = 0; total = 0
def prueba(nombre, condicion, detalle=""):
    global ok, total
    total += 1
    ok += bool(condicion)
    print(("  OK  " if condicion else " FALLA"), nombre, detalle if not condicion else "")

# 0. HMAC propio == HMAC de Python (varios largos, incluye mensajes de varios bloques)
import random
igual = True
for i in range(300):
    k = secrets.token_hex(random.choice([1, 16, 32, 63, 64, 65, 100]))
    msg = "".join(random.choice("abcXYZ=&;:0123456789 ") for _ in range(random.randint(0, 200))) or "x"
    p.stdin.write(f"HMAC {k} {msg}\n"); p.stdin.flush()
    mio = p.stdout.readline().strip()
    ref = hmac.new(bytes.fromhex(k), msg.encode(), hashlib.sha256).hexdigest()
    if mio != ref: igual = False; print("difiere", k, msg); break
prueba("HMAC-SHA256 igual al de Python (300 casos al azar)", igual)

# 1. arranque seguro
prueba("arranca con las luces apagadas (modo 5)", modo() == 5)

# 2. flujo legitimo
t = 1000
n = reto(t)
c, b = enviar(t + 50, orden_linea(2, n))
esperada = firma(f"r=OK&m=2&n={n}")
prueba("orden legitima cambia al modo 2", c == 200 and modo() == 2 and b == f"OK;M:2;F:{esperada}", (c, b))

# 3. repeticion (replay) de la misma orden
c, b = enviar(t + 80, orden_linea(2, n))
prueba("repetir la misma orden es rechazada (replay)", c == 403)

# 4. cambiar el modo en el camino (misma firma, otro modo)
n = reto(t + 100)
f = firma(f"m=1&n={n}")
c, b = enviar(t + 120, orden_linea(3, n, f))
prueba("cambiar el modo dejando la firma original es rechazado", c == 403 and modo() == 2)

# 5. firma con otra clave
n = reto(t + 200)
c, b = enviar(t + 210, orden_linea(1, n, firma(f"m=1&n={n}", secrets.token_hex(32))))
prueba("firma hecha con otra clave es rechazada", c == 403 and modo() == 2)

# 6. reto vencido (11 s)
n = reto(10000)
c, b = enviar(10000 + 11000, orden_linea(1, n))
prueba("reto vencido (11 s) es rechazado", c == 403 and modo() == 2)

# 7. reto justo en el limite (10 s) si sirve
n = reto(30000)
c, b = enviar(40000, orden_linea(1, n))
prueba("reto a los 10 s justos todavia vale", c == 200 and modo() == 1, (c, b))

# 8. nonce inventado (sin pedir reto)
c, b = enviar(50000, orden_linea(3, "0123456789abcdef"))
prueba("orden con reto inventado es rechazada", c == 403 and modo() == 1)

# 9. el reto se gasta aunque falle: no se puede reintentar con el mismo
n = reto(60000)
enviar(60010, orden_linea(2, n, "0" * 32))                 # intento fallido
c, b = enviar(60020, orden_linea(2, n))                    # ahora con la firma buena
prueba("tras un fallo, el mismo reto ya no sirve", c == 403)

# 10. retos distintos cada vez
retos = {reto(70000 + i, ent=random.randrange(2**32)) for i in range(200)}
prueba("200 retos seguidos, todos distintos", len(retos) == 200)

# 11. formato estricto
n = reto(80000)
malos = {
  "metodo POST": f"POST /orden?m=1&n={n}&f={firma('m=1&n='+n)} HTTP/1.1",
  "modo fuera de rango (6)": orden_linea(6, n),
  "modo con letra": orden_linea("a", n),
  "nonce con mayusculas": orden_linea(1, n.upper()),
  "nonce corto": orden_linea(1, n[:-1], "0" * 32),
  "firma larga": f"GET /orden?m=1&n={n}&f={'0'*33} HTTP/1.1",
  "parametros desordenados": f"GET /orden?n={n}&m=1&f={'0'*32} HTTP/1.1",
  "parametro extra": f"GET /orden?m=1&n={n}&f={'0'*32}&x=1 HTTP/1.1",
  "sin version http": f"GET /orden?m=1&n={n}&f={'0'*32}",
  "inyeccion": "GET /orden?m=1&n=" + "A" * 400 + " HTTP/1.1",
  "caracteres raros": "GET /orden?m=1&n=%00%00%00%00%00%00%00%00&f=" + "z" * 32 + " HTTP/1.1",
  "ruta con ..": "GET /../orden HTTP/1.1",
}
todos400 = True
for nombre, linea in malos.items():
    c, b = enviar(80010, linea)
    if c not in (400, 404): todos400 = False; print("   ->", nombre, c, b)
prueba("peticiones mal formadas rechazadas (400/404)", todos400)
prueba("ninguna peticion mala cambio el modo", modo() == 1)
c, b = enviar(80020, "GET /otra HTTP/1.1"); prueba("ruta desconocida da 404", c == 404)
c, b = enviar(80020, "GET /reto HTTP/1.1 "); prueba("/reto con espacio extra da 400", c == 400)
c, b = enviar(80020, "GET /reto?x=1 HTTP/1.1"); prueba("/reto con parametros da 400", c == 400)

# 12. fuerza bruta: 5 fallos = bloqueo, aunque despues llegue la orden buena
p.stdin.close(); p.wait()
p = subprocess.Popen(["./banco"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env, bufsize=1)
t = 100000
codigos = []
for i in range(5):
    n = reto(t + i * 10)
    c, _ = enviar(t + i * 10 + 5, orden_linea(1, n, secrets.token_hex(16)))
    codigos.append(c)
prueba("5 intentos de adivinar la firma dan 403", codigos == [403] * 5, codigos)
n = reto(t + 200)
c, b = enviar(t + 210, orden_linea(1, n))
prueba("despues de 5 fallos, hasta la orden correcta queda bloqueada (429)", c == 429 and modo() == 5, (c, b))
c, b = enviar(t + 20000, orden_linea(1, n))
prueba("sigue bloqueada a los 20 s", c == 429)
n = reto(t + 31000)
c, b = enviar(t + 31010, orden_linea(1, n))
prueba("a los 30 s se desbloquea y la orden buena funciona", c == 200 and modo() == 1, (c, b))

# 13. un acierto reinicia el contador de fallos
p.stdin.close(); p.wait()
p = subprocess.Popen(["./banco"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env, bufsize=1)
t = 200000
for rep in range(3):
    for i in range(4):
        n = reto(t); enviar(t + 1, orden_linea(1, n, "0" * 32)); t += 10
    n = reto(t); c, _ = enviar(t + 1, orden_linea(1, n)); t += 10
    if c != 200: break
prueba("4 fallos + 1 acierto no bloquean (el contador se reinicia)", c == 200)

# 14. fuerza bruta masiva: 2000 intentos al azar, ninguno debe entrar
p.stdin.close(); p.wait()
p = subprocess.Popen(["./banco"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env, bufsize=1)
t = 300000; entraron = 0; bloqueos = 0
for i in range(2000):
    t += 7000  # espaciados para que el bloqueo (30 s) a veces se acabe
    n = reto(t)
    c, _ = enviar(t + 1, orden_linea(2, n, secrets.token_hex(16)))
    if c == 200: entraron += 1
    if c == 429: bloqueos += 1
prueba("2000 firmas al azar: ninguna logro entrar", entraron == 0 and modo() == 5, entraron)
print("       (hubo", bloqueos, "respuestas de bloqueo durante esa prueba)")

# 15. recorte de la respuesta: nunca desborda un buzon de 64 bytes
p.stdin.close(); p.wait()
print(f"\nResultado: {ok}/{total} pruebas pasaron")
sys.exit(0 if ok == total else 1)
