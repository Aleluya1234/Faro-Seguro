# Crea (o cambia) un usuario.   Uso:   python crear_usuario.py ana admin
#                                      python crear_usuario.py leo invitado
import getpass, re, sys
import usuarios_lib as u

if len(sys.argv) != 3 or sys.argv[2] not in u.ROLES or not re.fullmatch(r"[a-z0-9_]{3,20}", sys.argv[1]):
    sys.exit("Uso: python crear_usuario.py <usuario> <admin|invitado>\n(usuario: 3 a 20 letras minusculas, numeros o _)")
usuario, rol = sys.argv[1], sys.argv[2]
clave = getpass.getpass("Clave (minimo 10 caracteres): ")
if len(clave) < 10:
    sys.exit("Esa clave es muy corta. Usa al menos 10 caracteres.")
if clave != getpass.getpass("Repite la clave: "):
    sys.exit("Las claves no coinciden.")
datos = u.cargar()
datos[usuario] = {"hash": u.hacer_hash(clave), "rol": rol}
u.guardar(datos)
print(f"Listo: usuario '{usuario}' con rol '{rol}'.")
