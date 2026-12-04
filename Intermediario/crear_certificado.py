# Crea el certificado HTTPS del intermediario (cert.pem publico + key.pem secreto).
# Uso:  python crear_certificado.py <IP_DEL_NOTEBOOK>      ej: python crear_certificado.py 192.168.1.20
# Necesita "openssl" (en Windows viene con Git Bash).
import ipaddress, os, subprocess, sys

if len(sys.argv) != 2:
    sys.exit("Uso: python crear_certificado.py <IP_DEL_NOTEBOOK>")
ip = str(ipaddress.ip_address(sys.argv[1]))       # valida que sea una IP de verdad
carpeta = os.path.dirname(os.path.abspath(__file__))
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", os.path.join(carpeta, "key.pem"), "-out", os.path.join(carpeta, "cert.pem"),
                "-days", "90", "-subj", "/CN=intermediario-iot", "-addext", f"subjectAltName=IP:{ip}"],
               check=True)
try:
    os.chmod(os.path.join(carpeta, "key.pem"), 0o600)
except OSError:
    pass
print("\nListo. cert.pem se copia a la app (res/raw/intermediario_cert.pem). key.pem NUNCA sale del notebook.")
