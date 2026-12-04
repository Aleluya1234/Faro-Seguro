# Manejo de usuarios: las claves NUNCA se guardan, solo su "hash" (scrypt con sal).
import hashlib, hmac, json, os, secrets

ARCHIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "usuarios.json")
ROLES = ("admin", "invitado")

def hacer_hash(clave: str, sal: bytes = None) -> str:
    sal = sal or secrets.token_bytes(16)
    h = hashlib.scrypt(clave.encode(), salt=sal, n=2**14, r=8, p=1, dklen=32)
    return sal.hex() + "$" + h.hex()

def clave_correcta(clave: str, guardado: str) -> bool:
    sal_hex, h_hex = guardado.split("$")
    h = hashlib.scrypt(clave.encode(), salt=bytes.fromhex(sal_hex), n=2**14, r=8, p=1, dklen=32)
    return hmac.compare_digest(h.hex(), h_hex)

def cargar() -> dict:
    if not os.path.exists(ARCHIVO):
        return {}
    with open(ARCHIVO, encoding="utf-8") as f:
        return json.load(f)

def guardar(usuarios: dict) -> None:
    with open(ARCHIVO, "w", encoding="utf-8") as f:
        json.dump(usuarios, f, indent=2)
    try:
        os.chmod(ARCHIVO, 0o600)      # solo tu usuario puede leerlo (en Linux/Mac)
    except OSError:
        pass
