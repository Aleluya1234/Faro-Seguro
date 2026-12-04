package com.example.faroseguro.datos

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.URL
import javax.net.ssl.HttpsURLConnection

// Resultados ya traducidos a algo que se pueda mostrar.
sealed class RespuestaLogin {
    data class Exito(val token: String, val rol: String) : RespuestaLogin()
    data class Fallo(val mensaje: String) : RespuestaLogin()
}

sealed class RespuestaModo {
    data class Exito(val modo: ModoLuces) : RespuestaModo()
    object SesionVencida : RespuestaModo()
    data class Fallo(val mensaje: String) : RespuestaModo()
}

// Habla SOLO con el intermediario, siempre por HTTPS (el certificado esta en res/raw y lo
// declara network_security_config.xml). La app no conoce la clave ni la IP del Arduino.
object ClienteIntermediario {

    private const val PUERTO = 8443
    private const val TIEMPO_MS = 5000
    private const val MAX_RESPUESTA = 512                  // nunca se lee mas que esto
    private val REGEX_IP = Regex("^(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})$")
    private val REGEX_TOKEN = Regex("^[A-Za-z0-9_-]{20,100}$")

    // Solo se habla con direcciones de red LOCAL (10.x, 172.16-31.x, 192.168.x):
    // la app nunca manda usuario ni clave a un servidor de internet.
    fun ipLocalValida(ip: String): Boolean {
        val m = REGEX_IP.matchEntire(ip) ?: return false
        val p = m.groupValues.drop(1).map { it.toInt() }
        if (p.any { it > 255 }) return false
        return p[0] == 10 ||
            (p[0] == 172 && p[1] in 16..31) ||
            (p[0] == 192 && p[1] == 168)
    }

    suspend fun iniciarSesion(ip: String, usuario: String, clave: String): RespuestaLogin =
        withContext(Dispatchers.IO) {
            if (!ipLocalValida(ip)) return@withContext RespuestaLogin.Fallo("La IP debe ser de tu red local (192.168.x.x o 10.x.x.x).")
            try {
                val cuerpo = JSONObject().put("usuario", usuario).put("clave", clave).toString()
                val (codigo, texto) = pedir(ip, "POST", "/login", null, cuerpo)
                when (codigo) {
                    200 -> {
                        val j = JSONObject(texto)
                        val token = j.getString("token")
                        val rol = j.getString("rol")
                        if (!REGEX_TOKEN.matches(token) || rol !in listOf("admin", "invitado")) {
                            RespuestaLogin.Fallo("Respuesta rara: no parece nuestro intermediario.")
                        } else {
                            RespuestaLogin.Exito(token, rol)
                        }
                    }
                    401 -> RespuestaLogin.Fallo("Usuario o clave incorrectos.")
                    429 -> RespuestaLogin.Fallo("Demasiados intentos. Espera unos minutos.")
                    else -> RespuestaLogin.Fallo("El intermediario respondio con un error ($codigo).")
                }
            } catch (e: javax.net.ssl.SSLException) {
                // Certificado distinto al que la app conoce: puede ser un impostor o una IP equivocada.
                RespuestaLogin.Fallo("No se pudo verificar el intermediario (certificado). No se envio nada.")
            } catch (e: Exception) {
                RespuestaLogin.Fallo("No se pudo conectar. Revisa el WiFi y la IP.")
            }
        }

    suspend fun cambiarModo(ip: String, token: String, modo: ModoLuces): RespuestaModo =
        withContext(Dispatchers.IO) {
            if (!ipLocalValida(ip)) return@withContext RespuestaModo.Fallo("La IP debe ser de tu red local.")
            try {
                val cuerpo = JSONObject().put("modo", modo.numero).toString()
                val (codigo, texto) = pedir(ip, "POST", "/modo", token, cuerpo)
                when (codigo) {
                    200 -> {
                        // Se revisa que el intermediario confirme el MISMO modo que se pidio.
                        if (JSONObject(texto).optInt("modo", -1) == modo.numero) RespuestaModo.Exito(modo)
                        else RespuestaModo.Fallo("Respuesta rara: el modo confirmado no coincide.")
                    }
                    401 -> RespuestaModo.SesionVencida
                    403 -> RespuestaModo.Fallo("Tu usuario no tiene permiso para cambiar las luces.")
                    400 -> RespuestaModo.Fallo("Modo no valido.")
                    502, 503 -> RespuestaModo.Fallo("La tarjeta no respondio bien. Revisa el Arduino.")
                    else -> RespuestaModo.Fallo("Error del intermediario ($codigo).")
                }
            } catch (e: javax.net.ssl.SSLException) {
                RespuestaModo.Fallo("No se pudo verificar el intermediario (certificado).")
            } catch (e: Exception) {
                RespuestaModo.Fallo("No se pudo conectar. Revisa el WiFi y la IP.")
            }
        }

    suspend fun cerrarSesion(ip: String, token: String) {
        withContext(Dispatchers.IO) {
            try { pedir(ip, "POST", "/logout", token, "{}") } catch (e: Exception) { /* da igual: el token vence solo */ }
        }
    }

    // Peticion HTTPS con tiempos limite, sin redirecciones y con tope de tamano.
    private fun pedir(ip: String, metodo: String, ruta: String, token: String?, cuerpo: String): Pair<Int, String> {
        val con = URL("https://$ip:$PUERTO$ruta").openConnection() as HttpsURLConnection
        try {
            con.requestMethod = metodo
            con.connectTimeout = TIEMPO_MS
            con.readTimeout = TIEMPO_MS
            con.instanceFollowRedirects = false
            con.useCaches = false
            con.setRequestProperty("Content-Type", "application/json")
            if (token != null) con.setRequestProperty("Authorization", "Bearer $token")
            con.doOutput = true
            con.outputStream.use { it.write(cuerpo.toByteArray(Charsets.UTF_8)) }
            val codigo = con.responseCode
            val flujo = if (codigo in 200..299) con.inputStream else con.errorStream
            val texto = flujo?.use { s ->
                val buf = ByteArray(MAX_RESPUESTA)
                var total = 0
                while (total < MAX_RESPUESTA) {
                    val n = s.read(buf, total, MAX_RESPUESTA - total)
                    if (n < 0) break
                    total += n
                }
                String(buf, 0, total, Charsets.UTF_8).trim()
            } ?: ""
            return Pair(codigo, texto)
        } finally {
            con.disconnect()
        }
    }
}
