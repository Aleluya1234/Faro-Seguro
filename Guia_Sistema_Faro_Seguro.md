# Sistema Faro Seguro — guía completa

**Alumno:** Benjamín Nahuelhuaique · **Ramo:** Aplicaciones Móviles para IoT (TI3V42) · **Evaluación:** 15 de diciembre de 2026

Es el Sistema de luces de siempre, ahora llamado Sistema Faro Seguro (Arduino UNO R4 WiFi, 2 LEDs rojos, 6 modos, app Android), pero ahora con la solución de la clase "De la auditoría a la app segura": un **intermediario HTTPS** entre la app y la tarjeta. Además, la tarjeta solo acepta órdenes **firmadas (HMAC)**, que no se pueden copiar ni repetir.

## 1. Cómo funciona

```
App Android --HTTPS + sesión--> Intermediario (notebook, Python) --HTTP + firma HMAC--> Arduino
   usuario y clave                  login, roles, registro                 solo obedece órdenes firmadas
```

| Pieza | Qué hace | Qué no tiene |
|---|---|---|
| **App** | Pide usuario y clave, y muestra los 6 modos | No conoce la clave del Arduino ni su IP |
| **Intermediario** | Cifra (HTTPS), autentica, revisa el rol, valida el modo (0 a 5) y anota todo en `registro.log` | — |
| **Arduino** | Pide un reto al azar, revisa la firma y recién ahí cambia las luces | No habla con la app, solo con el intermediario |

Una orden recorre 6 pasos: login → token → orden → revisión (401, 403 o 400) → el intermediario le pide un reto a la tarjeta y le manda la orden firmada → registro.

**Códigos de respuesta:** 401 = no sé quién eres · 403 = sé quién eres, pero no puedes (rol invitado) · 400 = el dato no tiene sentido (modo fuera de 0 a 5) · 429 = demasiados intentos · 502 = la tarjeta no respondió bien.

## 2. El circuito (el mismo de siempre, ahora con resistencias)

| Pieza | Conexión |
|---|---|
| Pin 9 | → resistencia → pata larga (ánodo) del LED 1 |
| Pin 10 | → resistencia → pata larga (ánodo) del LED 2 |
| Pata corta (cátodo) de los dos LEDs | → GND |

**Resistencias: 2 de 1 kΩ** (café-negro-rojo), la más común en cualquier tienda o kit. Sirve cualquiera entre **470 Ω y 2,2 kΩ** (470, 560, 680, 1 k, 1,2 k, 1,5 k, 2,2 k).

- Si solo hay de 220 Ω: pon **dos en fila** (una detrás de otra), suman 440 Ω.
- No uses una sola de 220 Ω o 330 Ω con LED rojo: pasa más corriente de la que aguanta un pin del Arduino.
- Con las resistencias el LED brilla completo: en el sketch ya no hace falta bajar el brillo.

El circuito en Tinkercad **no se cambió**: queda como está hasta que tú lo pidas.

## 3. Puesta en marcha (en este orden)

Todo debe estar en la **misma red**: el celular, el notebook y el Arduino conectados al hotspot (2,4 GHz).

**Paso 1 — Arduino (primera vez).**
1. Abre `Sistema_Faro_Seguro.ino` en el Arduino IDE. Deben aparecer las pestañas `Protocolo.h` y `Seguridad.h`.
2. Crea una pestaña nueva `arduino_secrets.h` (copia `arduino_secrets.h.example`) y pon el nombre y la clave de tu WiFi. Deja la clave `CLAVE_HEX` para el paso 3.
3. Súbelo y abre el Monitor Serie (9600): ahí sale la **IP del Arduino**.

**Paso 2 — Intermediario (en el notebook).**
```
cd Intermediario
pip install flask
python crear_certificado.py <IP_DEL_NOTEBOOK>     # ej: 192.168.1.20  (genera cert.pem y key.pem)
python generar_clave.py <IP_DEL_ARDUINO>          # crea secretos.json y te muestra la línea CLAVE_HEX
python crear_usuario.py ana admin                 # te pide una clave de 10 o más caracteres
python crear_usuario.py leo invitado
```

**Paso 3 — Clave en el Arduino.** Pega la línea `#define CLAVE_HEX "..."` que mostró `generar_clave.py` en `arduino_secrets.h` y vuelve a subir el sketch. Si la clave es inválida, los dos LEDs parpadean juntos.

**Paso 4 — Levantar el intermediario.** `python intermediario.py` (queda en `https://IP_DEL_NOTEBOOK:8443`).

**Paso 5 — App.**
1. Copia `Intermediario/cert.pem` a `Android/.../app/src/main/res/raw/intermediario_cert.pem` (reemplaza el de ejemplo).
2. Compila e instala la app. Escribe la IP del notebook, usuario y clave.

> **Ojo con la IP:** el certificado se hizo para la IP del notebook. Si esa IP cambia (el hotspot a veces la cambia), la app rechaza la conexión. Si pasa: repite `crear_certificado.py` con la IP nueva, copia el `cert.pem` a la app y vuelve a instalarla. Haz todo esto **antes** del día de la prueba, y arma la red el mismo día con los mismos aparatos.

## 4. Lo que hace cada defensa

| Ataque | Qué pasa |
|---|---|
| Otro teléfono abre la IP del Arduino en el navegador | 404 o 403: sin firma no pasa nada |
| Otro teléfono manda órdenes al intermediario | 401: sin token no pasa |
| Adivinar usuario y clave | Después de 3 intentos fallidos: bloqueo de 2 minutos (429), queda en el registro; además la app se bloquea sola (1, 2, 4... hasta 10 min) |
| Usuario invitado intenta cambiar las luces | 403 |
| Mandar un modo raro (7, -1, texto) | 400, y la tarjeta nunca se entera |
| Espiar el WiFi entre teléfono e intermediario | Todo va cifrado (HTTPS) |
| Espiar el WiFi entre intermediario y Arduino | Se ve la orden, pero está firmada y el reto sirve **una sola vez** (10 s): repetirla no funciona |
| Hacerse pasar por el intermediario ante la app | La app solo confía en **su** certificado: si es otro, no envía ni la clave |
| Hacerse pasar por el Arduino ante el intermediario | La respuesta también va firmada: sin la clave no se puede falsificar |
| App con `http://` | Android lo bloquea (`cleartextTrafficPermitted="false"`) |
| Copia de seguridad / otra app lee los datos | `allowBackup=false`; la IP va cifrada con el Keystore; clave y token no se guardan |

## 5. Pruebas hechas

- **Arduino (código C++ real, probado en el computador): 22 de 22.** Incluye 2000 firmas al azar (ninguna entró), repetición de órdenes, retos vencidos, mensajes mal formados y bloqueo por fuerza bruta.
- **Intermediario de punta a punta contra ese mismo código del Arduino: 24 de 24.** Incluye login, roles, los 6 modos, modos inválidos, bloqueo de login, sesión vencida, Arduino apagado y Arduino falso.
- **HTTPS real:** funciona con TLS 1.2 como mínimo, y el intermediario no responde a http plano.
- **No se pudo probar aquí:** la app Android (no hay Android Studio en este entorno) ni la placa real. Eso se prueba tú.

**Prueba final para el día de la evaluación (como la de la clase):**

| Prueba | Resultado esperado |
|---|---|
| Navegador directo al Arduino, sin firma | 404 / 403 |
| `POST /modo` al intermediario sin iniciar sesión | 401 |
| Usuario `leo` (invitado) intenta cambiar | 403 |
| Modo 7 en vez de 0 a 5 | 400 |
| App con `http://` en vez de `https://` | Android bloquea la conexión |
| Usuario `ana` (admin) desde la app | Las luces cambian y queda en `registro.log` |

## 6. Límites honestos (dilo tú antes de que lo pregunten)

1. **El tramo intermediario → Arduino va sin cifrar.** La placa no puede hacer HTTPS. Por eso va firmado y con reto de un solo uso; y aun así, quien espíe verá el modo que se pidió. Mejora a futuro: que la tarjeta se conecte al intermediario con TLS.
2. **Si alguien tiene el notebook, tiene todo:** ahí viven `secretos.json` y `usuarios.json`. No los compartas.
3. **Acceso físico:** quien tenga el Arduino en la mano puede subirle otro sketch por USB. Eso no lo arregla ningún código.
4. **Bloqueos:** quien falle 3 veces seguidas queda bloqueado 2 minutos (cuenta usuario+IP, y la IP sola). Alguien desde otra IP no puede dejar afuera al usuario legítimo; solo se bloquea a sí mismo. La app además cuenta cualquier fallo (clave, usuario, IP equivocada, sin conexión) y se bloquea 1 min, luego 2, 4... hasta 10 min.
5. **El intermediario usa el servidor de desarrollo de Flask.** Para la clase y la evaluación alcanza; en un producto real se usa un servidor de producción.
6. **El Arduino no tiene `/estado`:** el intermediario recuerda el último modo que él mismo envió; si reinicias la placa, la app puede mostrar un modo viejo (la placa arranca en 5, apagadas).
7. **No existe "imposible de vulnerar".** Esto cubre las fallas 1, 2, 3 y 6 de tu informe y los ataques normales de red. La 8 (actualización segura del firmware) sigue pendiente. Si el profesor tiene acceso físico o al notebook, cambia el juego.

## 7. Si el profesor cambia una línea

- **Un modo nuevo:** cambia `MODO_MAXIMO` en `Protocolo.h`, el `switch` de `actualizarLeds()` en el sketch, `MODO_MAXIMO` en `intermediario.py` y `ModoLuces.kt` en la app.
- **Otro pin:** cambia `PIN_LED_1` o `PIN_LED_2` arriba del sketch y mueve el cable.
- **Otra duración de reto o bloqueo:** `VIDA_RETO_MS`, `MAX_FALLOS` y `BLOQUEO_MS` en `Protocolo.h`; `MAX_FALLOS_LOGIN` y `VENTANA_FALLOS` en `intermediario.py`.
- **Otro rol o usuario:** `python crear_usuario.py nombre admin|invitado`.

## 8. Archivos

| Carpeta | Contenido |
|---|---|
| `Arduino/Sistema_Faro_Seguro/` | Sketch + `Protocolo.h` + `Seguridad.h` + `arduino_secrets.h.example` |
| `Intermediario/` | `intermediario.py`, `usuarios_lib.py`, `crear_usuario.py`, `generar_clave.py`, `crear_certificado.py` |
| `Android/` | Proyecto de Android Studio (Compose) |
| `Circuito/` | Esquema del circuito con resistencias |
| `pruebas/` | Pruebas automáticas (`probar.py`, `probar_intermediario.py`) |
