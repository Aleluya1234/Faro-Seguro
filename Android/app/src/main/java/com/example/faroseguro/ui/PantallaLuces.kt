package com.example.faroseguro.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import com.example.faroseguro.datos.AlmacenSeguro
import com.example.faroseguro.datos.ClienteIntermediario
import com.example.faroseguro.datos.LimiteIntentos
import com.example.faroseguro.datos.ModoLuces
import com.example.faroseguro.datos.RespuestaLogin
import com.example.faroseguro.datos.RespuestaModo
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

// La sesion vive SOLO en memoria: si cierras la app, hay que entrar de nuevo.
private class Sesion(val usuario: String, val token: String, val rol: String)

// Una sola pantalla con dos partes:
//   - Sin sesion -> Login (IP del intermediario, usuario y clave)
//   - Con sesion -> Control (6 modos; el invitado los ve pero no puede cambiarlos)
@Composable
fun PantallaLuces() {
    val ctx = LocalContext.current
    var ip by remember { mutableStateOf(AlmacenSeguro.leerIp(ctx)) }
    var sesion by remember { mutableStateOf<Sesion?>(null) }
    var aviso by remember { mutableStateOf<String?>(null) }

    Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(
            modifier = Modifier
                .safeDrawingPadding()
                .verticalScroll(rememberScrollState())
        ) {
            Encabezado()
            Column(
                modifier = Modifier.padding(horizontal = 20.dp, vertical = 20.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                val s = sesion
                if (s == null) {
                    Login(
                        ipInicial = ip,
                        aviso = aviso,
                        alEntrar = { nuevaIp, usuario, token, rol ->
                            AlmacenSeguro.guardarIp(ctx, nuevaIp)
                            ip = nuevaIp
                            aviso = null
                            sesion = Sesion(usuario, token, rol)
                        }
                    )
                } else {
                    Control(
                        ip = ip,
                        sesion = s,
                        alSalir = { mensaje ->
                            aviso = mensaje
                            sesion = null
                        }
                    )
                }
                Text(
                    "Conexión cifrada con HTTPS. La clave nunca se guarda en el teléfono.",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun Encabezado() {
    Column {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .background(Brush.verticalGradient(listOf(AzulProfundo, AzulNoche)))
                .padding(horizontal = 24.dp, vertical = 28.dp)
        ) {
            Text(
                "Faro Seguro",
                style = MaterialTheme.typography.headlineLarge,
                fontWeight = FontWeight.Bold,
                color = Espuma
            )
            Text(
                "Control seguro de luces por WiFi",
                style = MaterialTheme.typography.bodyMedium,
                color = Turquesa
            )
        }
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(3.dp)
                .background(Brush.horizontalGradient(listOf(AzulMar, Turquesa)))
        )
    }
}

@Composable
private fun Tarjeta(contenido: @Composable ColumnScope.() -> Unit) {
    Card(
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            content = contenido
        )
    }
}

@Composable
private fun Login(ipInicial: String, aviso: String?, alEntrar: (String, String, String, String) -> Unit) {
    val alcance = rememberCoroutineScope()
    var ip by remember { mutableStateOf(ipInicial) }
    var usuario by remember { mutableStateOf("") }
    var clave by remember { mutableStateOf("") }
    var mostrar by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(aviso) }
    var enviando by remember { mutableStateOf(false) }
    val ctx = LocalContext.current
    var espera by remember { mutableStateOf(LimiteIntentos.segundosRestantes(ctx)) }
    // Cuenta regresiva: mientras haya bloqueo, se actualiza cada segundo.
    LaunchedEffect(espera > 0) {
        while (LimiteIntentos.segundosRestantes(ctx).also { espera = it } > 0) delay(1000)
    }

    Tarjeta {
        Text("Iniciar sesión", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold)
        Text(
            "Para controlar las luces necesitas una cuenta del intermediario.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        OutlinedTextField(
            value = ip,
            onValueChange = { ip = it.trim() },
            label = { Text("IP del intermediario") },
            supportingText = { Text("La IP del notebook donde corre el intermediario. Ej: 192.168.1.20") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            modifier = Modifier.fillMaxWidth()
        )
        OutlinedTextField(
            value = usuario,
            onValueChange = { usuario = it.trim().lowercase().take(20) },
            label = { Text("Usuario") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )
        OutlinedTextField(
            value = clave,
            onValueChange = { clave = it.take(128) },
            label = { Text("Clave") },
            singleLine = true,
            visualTransformation = if (mostrar) VisualTransformation.None else PasswordVisualTransformation(),
            // Tipo "contraseña": el teclado no la aprende ni la sugiere despues.
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
            modifier = Modifier.fillMaxWidth()
        )
        TextButton(onClick = { mostrar = !mostrar }) { Text(if (mostrar) "Ocultar clave" else "Mostrar clave") }

        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }

        if (espera > 0) {
            Text(
                "Demasiados intentos fallidos. Espera $espera segundos.",
                color = MaterialTheme.colorScheme.error,
                fontWeight = FontWeight.SemiBold
            )
        }

        Button(
            enabled = !enviando && espera == 0L,
            shape = RoundedCornerShape(14.dp),
            contentPadding = PaddingValues(vertical = 14.dp),
            onClick = {
                espera = LimiteIntentos.segundosRestantes(ctx)
                error = when {
                    espera > 0 -> "Espera $espera segundos antes de volver a intentar."
                    !ClienteIntermediario.ipLocalValida(ip) -> "La IP debe ser de red local (192.168.x.x o 10.x.x.x)."
                    usuario.isEmpty() || clave.isEmpty() -> "Escribe usuario y clave."
                    else -> null
                }
                if (error == null) {
                    enviando = true
                    alcance.launch {
                        when (val r = ClienteIntermediario.iniciarSesion(ip, usuario, clave)) {
                            is RespuestaLogin.Exito -> { LimiteIntentos.reiniciar(ctx); clave = ""; alEntrar(ip, usuario, r.token, r.rol) }
                            is RespuestaLogin.Fallo -> {
                                val quedan = LimiteIntentos.registrarFallo(ctx)
                                espera = LimiteIntentos.segundosRestantes(ctx)
                                error = if (quedan == 0) "${r.mensaje} Quedaste bloqueado un rato."
                                        else "${r.mensaje} Te quedan $quedan intento(s)."
                            }
                        }
                        enviando = false
                    }
                }
            },
            modifier = Modifier.fillMaxWidth()
        ) { Text(if (enviando) "Entrando..." else "Entrar", fontWeight = FontWeight.SemiBold) }

        Text(
            "Después de 3 intentos fallidos la app se bloquea unos minutos. Cada bloqueo dura más que el anterior.",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun Control(ip: String, sesion: Sesion, alSalir: (String?) -> Unit) {
    val alcance = rememberCoroutineScope()
    val esAdmin = sesion.rol == "admin"
    var enviando by remember { mutableStateOf(false) }
    var mensaje by remember { mutableStateOf(if (esAdmin) "Elige un modo para las luces." else "Tu usuario solo puede mirar.") }
    var esError by remember { mutableStateOf(false) }
    var modoActual by remember { mutableStateOf<ModoLuces?>(null) }

    Tarjeta {
        Text(
            "Sesión de ${sesion.usuario}",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.SemiBold
        )
        Text(
            if (esAdmin) "Rol administrador: puede cambiar los modos de las luces."
            else "Rol invitado: solo puede mirar, los modos están desactivados.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.secondary
        )
    }

    Tarjeta {
        Text("Estado", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
        Text(
            "Modo actual: ${modoActual?.texto ?: "aún no enviaste ninguno"}",
            style = MaterialTheme.typography.bodyLarge
        )
        Text(
            mensaje,
            style = MaterialTheme.typography.bodyMedium,
            color = if (esError) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant
        )
    }

    Tarjeta {
        Text("Modos de luces", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
        for (modo in ModoLuces.values()) {
            val activo = modo == modoActual
            Button(
                enabled = esAdmin && !enviando,
                shape = RoundedCornerShape(14.dp),
                colors = if (activo) ButtonDefaults.buttonColors() else ButtonDefaults.filledTonalButtonColors(),
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 14.dp),
                onClick = {
                    enviando = true
                    mensaje = "Enviando..."
                    esError = false
                    alcance.launch {
                        when (val r = ClienteIntermediario.cambiarModo(ip, sesion.token, modo)) {
                            is RespuestaModo.Exito -> { modoActual = r.modo; mensaje = "Listo: ${r.modo.texto}"; esError = false }
                            is RespuestaModo.SesionVencida -> { alSalir("Tu sesión venció. Inicia sesión de nuevo."); return@launch }
                            is RespuestaModo.Fallo -> { mensaje = r.mensaje; esError = true }
                        }
                        enviando = false
                    }
                },
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.fillMaxWidth()) {
                    Text(modo.texto, fontWeight = FontWeight.SemiBold)
                    Text(modo.descripcion, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }

    OutlinedButton(
        enabled = !enviando,
        shape = RoundedCornerShape(14.dp),
        contentPadding = PaddingValues(vertical = 14.dp),
        onClick = {
            alcance.launch {
                ClienteIntermediario.cerrarSesion(ip, sesion.token)
                alSalir(null)
            }
        },
        modifier = Modifier.fillMaxWidth()
    ) { Text("Cerrar sesión") }
}
