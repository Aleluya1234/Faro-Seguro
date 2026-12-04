# Sistema Faro Seguro - Lista de componentes y orden de armado

## 1. Qué necesitas

### Circuito (lo que se arma en la protoboard)
| Cantidad | Componente | Detalle |
|---|---|---|
| 1 | Arduino UNO R4 WiFi | La placa. Funciona solo en WiFi de 2,4 GHz |
| 1 | Cable USB-C de DATOS | Que sirva para subir código (algunos cables solo cargan) |
| 1 | Protoboard | La tuya (bloques A-E y F-J separados) |
| 2 | LED | Cualquier color. Rojo o uno rojo y uno verde sirve igual |
| 2 | Resistencias de 1 kΩ | Franjas marrón, negro, rojo. Sirve cualquiera de 470 Ω a 2,2 kΩ |
| 5 | Cables macho-macho | Pin 9, pin 10, GND del Arduino y 2 GND de los LED |

Alternativa si no tienes 1 kΩ: 2 resistencias de 220 Ω en serie por cada LED (dan 440 Ω).
Una sola de 220 Ω o 330 Ω NO es recomendable: pasa demasiada corriente por el pin.

### Software y equipos
| Qué | Para qué |
|---|---|
| Notebook con Python 3, Flask (`pip install flask`) y openssl (viene con Git) | Correr el intermediario |
| Arduino IDE | Subir el sketch y ver el Monitor Serie |
| Android Studio | Compilar e instalar la app |
| Teléfono Android | La app y el hotspot |
| VS Code (o Símbolo del sistema) | Ejecutar los comandos del intermediario |

### Por si acaso (recomendado)
- 1 LED y 1 resistencia de repuesto.
- 2 o 3 cables extra.
- Cargador del notebook y del teléfono.

## 2. Orden de armado del circuito (Arduino SIN conectar al USB)

Usa solo las filas A a E de la placa de abajo.

1. **LED 1:** pata corta en columna 5 fila C, pata larga en columna 6 fila C.
2. **Resistencia 1:** una pata en columna 6 fila D, la otra en columna 10 fila D.
3. **LED 2:** pata corta en columna 15 fila C, pata larga en columna 16 fila C.
4. **Resistencia 2:** una pata en columna 16 fila D, la otra en columna 20 fila D.
5. **GND de los LED:** cable de columna 5 fila E a la franja de alimentación; cable de columna 15 fila E a la MISMA franja, mismo grupo de 5 huecos y misma fila de huecos.
6. **GND del Arduino:** cable del GND junto al pin 13 a esa misma franja, mismo grupo.
7. **Pin 9:** cable del pin 9 a columna 10 fila E.
8. **Pin 10:** cable del pin 10 a columna 20 fila E.
9. **Revisión visual:** nada en filas F a J; cada resistencia comparte columna con una pata larga y con el cable de su pin.
10. Recién ahora conecta el USB.

## 3. Orden de puesta en marcha
1. Zona Wi-Fi del teléfono: nombre y clave nuevos, 2,4 GHz, WPA2.
2. Arduino IDE: revisar `arduino_secrets.h` (nombre y clave del hotspot), subir el sketch, Monitor Serie a 9600, anotar la IP del Arduino.
3. Notebook al hotspot. `ipconfig` y anotar la IP del notebook.
4. `Intermediario\secretos.json`: poner la IP del Arduino.
5. Terminal en la carpeta `Intermediario`: `python crear_certificado.py IP_DEL_NOTEBOOK`.
6. Copiar `cert.pem` a `Android\app\src\main\res\raw\intermediario_cert.pem`; en Android Studio, Sync, compilar e instalar.
7. Firewall de Windows: permitir el puerto 8443 (ver abajo).
8. Terminal: `python intermediario.py` y dejarlo abierto.
9. App: IP del notebook; entrar con `benja`; probar los 6 modos; entrar con `manolo` y comprobar que no puede cambiar nada; fallar 3 veces para ver el bloqueo.

### Firewall de Windows (puerto 8443)
Si la app no conecta, abre el Símbolo del sistema como administrador y escribe:
`netsh advfirewall firewall add rule name="Faro8443" dir=in action=allow protocol=TCP localport=8443`
Al terminar la prueba puedes quitarla con:
`netsh advfirewall firewall delete rule name="Faro8443"`
