# Crea la clave secreta que comparten el intermediario y el Arduino (64 caracteres hex).
# Uso:  python generar_clave.py
# Escribe secretos.json (para el intermediario) y te muestra la linea para arduino_secrets.h
import json, os, secrets, sys

ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "secretos.json")
if len(sys.argv) < 2:
    sys.exit("Uso: python generar_clave.py <IP_DEL_ARDUINO>     (la IP sale en el Monitor Serie)")
ip = sys.argv[1]
clave = secrets.token_hex(32)
with open(ruta, "w", encoding="utf-8") as f:
    json.dump({"arduino_ip": ip, "clave_hex": clave}, f, indent=2)
try:
    os.chmod(ruta, 0o600)
except OSError:
    pass
print("Guardado en secretos.json (NO lo subas a GitHub ni lo compartas).")
print("\nPega esta linea en arduino_secrets.h del Arduino y vuelve a subir el sketch:\n")
print(f'#define CLAVE_HEX   "{clave}"')
