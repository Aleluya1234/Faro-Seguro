# Sistema Faro Seguro - Revisión de seguridad

Revisé el código real del Arduino, del intermediario y de la app, corrí las pruebas
automáticas (22 del Arduino y 27 del intermediario, todas pasan) y probé el servidor HTTPS de verdad.
La app Android no la pude compilar ni probar en un teléfono: esa parte está revisada solo leyendo el código.

## Conclusión corta
Los ataques más probables de un profesor que prueba el sistema quedan bloqueados.
No es "imposible de violar": con acceso físico o con acceso a tu notebook se puede romper,
y hay ataques de bloqueo del servicio que no se pueden evitar del todo.

## Arduino
Bien hecho:
- Cada orden va firmada con HMAC-SHA256 y la clave nunca viaja por la red.
- El reto sirve una sola vez y vence a los 10 segundos, así que una orden copiada no se puede repetir.
- La firma se compara en tiempo constante y la respuesta del Arduino también va firmada.
- Formato estricto de la petición, con largos exactos. Lo demás se rechaza.
- 5 firmas malas seguidas bloquean 30 segundos. Al encender siempre parte apagado.
- No imprime por el puerto serie ni la clave del WiFi ni la clave secreta.

Límites:
- Cualquiera en la misma red puede pedir retos seguidos y estorbar al intermediario (negación de servicio).
- 5 órdenes falsas bloquean por 30 s también al intermediario legítimo.
- Atiende un cliente a la vez; una conexión lenta lo ocupa hasta 0,7 s.
- El tramo notebook a Arduino va sin cifrar (la orden se ve, pero no se puede falsificar ni repetir).
- La clave está guardada en la memoria de la placa: con acceso físico y herramientas se podría leer.
- Falla 8 (actualización segura): la placa no se actualiza por WiFi, solo por USB. Eso evita el problema, pero no es una solución firmada.

## Intermediario
Bien hecho:
- Solo HTTPS (TLS 1.2 o superior). Probé que el puerto no responde a HTTP plano.
- Claves guardadas como hash scrypt con sal. Mismo mensaje y mismo tiempo si el usuario no existe.
- Bloqueo a 3 intentos fallidos (2 minutos), por usuario+IP y por IP.
- Roles: el invitado recibe 403 si intenta cambiar las luces.
- Solo modos enteros de 0 a 5. Cuerpos de más de 1 KB se rechazan.
- Sesiones con vencimiento (15 min sin uso, 2 h máximo) y tope de 20.
- Registro de quién hizo qué, con los datos saneados (probé inyectar un salto de línea falso en el registro y no funciona).
- Cabeceras de seguridad y servidor sin revelar versión.

Límites:
- Usa el servidor de desarrollo de Flask: sirve para la prueba, pero una conexión lenta puede dejarlo ocupado.
- key.pem, secretos.json y usuarios.json están en disco sin cifrar. Quien use tu notebook los puede leer.
- Tu carpeta del proyecto está en OneDrive: esos archivos se sincronizan a la nube de Microsoft.
- El certificado es autofirmado y está atado a la IP del notebook; vence a los 90 días.
- No hay segundo factor de autenticación.

## App Android
Bien hecho:
- Solo HTTPS y solo confía en tu certificado (nadie puede hacerse pasar por el intermediario con otro certificado).
- Tráfico sin cifrar bloqueado. Solo habla con IP de red local.
- Bloquea capturas de pantalla (FLAG_SECURE) y copia de seguridad.
- Guarda solo la IP, cifrada con una llave del Keystore. La clave y el token nunca se guardan.
- Valida el formato del token y del rol, y limita el tamaño de lo que lee.
- Bloqueo propio a 3 fallos, con tiempo creciente; el campo de clave usa teclado de contraseña.

Límites:
- No está probada en un teléfono real.
- Instalada desde Android Studio es una versión de depuración, sin ofuscar.
- Si dejas la sesión abierta y el teléfono desbloqueado, otra persona puede usarla (la sesión vence en el servidor a los 15 min sin uso).
- Borrar los datos de la app reinicia su bloqueo (el del intermediario sigue activo).
- Como las capturas están bloqueadas, para el informe habrá que quitar FLAG_SECURE temporalmente o fotografiar la pantalla.

## Cambios que hice en esta revisión
1. Intermediario: ya no acumula listas vacías de intentos fallidos en memoria.
2. Intermediario: el servidor ya no muestra Werkzeug ni la versión de Python en las respuestas.
3. App: el campo de clave usa teclado tipo contraseña.
4. Se agregó un `.gitignore` en la raíz del proyecto para que `arduino_secrets.h`, `secretos.json`, `usuarios.json` y `key.pem` nunca se suban a GitHub.

## Qué no se puede arreglar sin la placa o sin cambiar el diseño
- Cifrar el tramo notebook a Arduino.
- Proteger la clave si alguien tiene la placa en la mano.
- Evitar del todo que alguien en la misma red bloquee el servicio.
