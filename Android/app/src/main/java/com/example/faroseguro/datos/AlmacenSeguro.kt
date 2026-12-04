package com.example.faroseguro.datos

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

// Guarda la IP del intermediario CIFRADA (AES-GCM). La llave que la cifra vive en el
// Android Keystore, un espacio protegido del telefono: ni otra app puede sacarla.
//
// Lo que NUNCA se guarda: la clave del usuario ni el token de sesion (viven solo en memoria).
// Tampoco hay clave del Arduino en la app: esa vive solo en el intermediario.
object AlmacenSeguro {

    private const val ALIAS = "faro_seguro_llave"
    private const val ARCHIVO = "ajustes_faro"

    private fun prefs(ctx: Context) = ctx.getSharedPreferences(ARCHIVO, Context.MODE_PRIVATE)

    private fun llave(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(
            KeyGenParameterSpec.Builder(
                ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return gen.generateKey()
    }

    fun guardarIp(ctx: Context, ip: String) {
        val cifrador = Cipher.getInstance("AES/GCM/NoPadding")
        cifrador.init(Cipher.ENCRYPT_MODE, llave())
        val cifrado = cifrador.doFinal(ip.toByteArray(Charsets.UTF_8))
        val dato = Base64.encodeToString(cifrador.iv + cifrado, Base64.NO_WRAP)
        prefs(ctx).edit().putString("ip", dato).apply()
    }

    fun leerIp(ctx: Context): String {
        val dato = prefs(ctx).getString("ip", null) ?: return ""
        return try {
            val bytes = Base64.decode(dato, Base64.NO_WRAP)
            val cifrador = Cipher.getInstance("AES/GCM/NoPadding")
            cifrador.init(Cipher.DECRYPT_MODE, llave(), GCMParameterSpec(128, bytes.copyOfRange(0, 12)))
            String(cifrador.doFinal(bytes, 12, bytes.size - 12), Charsets.UTF_8)
        } catch (e: Exception) {
            ""   // si algo falla se trata como "no hay IP" (nunca se muestra el error tecnico)
        }
    }
}
