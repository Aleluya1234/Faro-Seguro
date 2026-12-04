package com.example.faroseguro.datos

import android.content.Context

/**
 * Bloqueo de la pantalla de login DENTRO de la app.
 * Cuenta cualquier fallo al entrar: clave mala, usuario malo, IP equivocada, sin conexion, certificado raro.
 * A los 3 fallos seguidos se bloquea el boton; cada nuevo bloqueo dura el doble (60 s, 2 min, 4 min... maximo 10 min).
 * Se guarda en el telefono, asi cerrar y abrir la app NO lo salta.
 * No guarda ningun dato secreto: solo un contador y una hora.
 * Nota honesta: borrar los datos de la app lo reinicia. El bloqueo que de verdad protege es el del intermediario.
 */
object LimiteIntentos {
    const val MAX_FALLOS = 3
    private const val BASE_SEG = 60L
    private const val MAX_SEG = 600L
    private const val ARCHIVO = "faro_limite"

    private fun prefs(ctx: Context) = ctx.getSharedPreferences(ARCHIVO, Context.MODE_PRIVATE)

    /** Segundos que faltan para poder intentar de nuevo (0 = se puede). */
    fun segundosRestantes(ctx: Context): Long {
        val hasta = prefs(ctx).getLong("hasta", 0L)
        val falta = (hasta - System.currentTimeMillis() + 999) / 1000
        return if (falta > 0) falta else 0L
    }

    /** Anotar un fallo. Devuelve cuantos intentos le quedan antes del bloqueo (0 = ya quedo bloqueado). */
    fun registrarFallo(ctx: Context): Int {
        val p = prefs(ctx)
        val fallos = p.getInt("fallos", 0) + 1
        if (fallos >= MAX_FALLOS) {
            val bloqueos = p.getInt("bloqueos", 0)
            val seg = minOf(BASE_SEG shl minOf(bloqueos, 4), MAX_SEG)
            p.edit()
                .putInt("fallos", 0)
                .putInt("bloqueos", bloqueos + 1)
                .putLong("hasta", System.currentTimeMillis() + seg * 1000)
                .apply()
            return 0
        }
        p.edit().putInt("fallos", fallos).apply()
        return MAX_FALLOS - fallos
    }

    /** Entro bien: se borra todo. */
    fun reiniciar(ctx: Context) {
        prefs(ctx).edit().clear().apply()
    }
}
