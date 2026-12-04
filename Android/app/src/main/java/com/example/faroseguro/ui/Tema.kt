package com.example.faroseguro.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Paleta marítima: azul noche (fondo), azul mar (acciones), turquesa (detalles), espuma (texto).
val AzulNoche = Color(0xFF071B2E)
val AzulProfundo = Color(0xFF0F4C81)
val AzulMar = Color(0xFF3FA7F5)
val Turquesa = Color(0xFF4DD0C8)
val Espuma = Color(0xFFE8F4FC)

private val EsquemaMar = darkColorScheme(
    primary = AzulMar,
    onPrimary = Color(0xFF03233D),
    primaryContainer = Color(0xFF14456E),
    onPrimaryContainer = Espuma,
    secondary = Turquesa,
    onSecondary = Color(0xFF00302D),
    secondaryContainer = Color(0xFF123F4A),
    onSecondaryContainer = Espuma,
    background = AzulNoche,
    onBackground = Espuma,
    surface = Color(0xFF0E2A47),
    onSurface = Espuma,
    surfaceVariant = Color(0xFF14385E),
    onSurfaceVariant = Color(0xFFA9C4DC),
    outline = Color(0xFF4A7399),
    error = Color(0xFFFF8A80),
    onError = Color(0xFF3B0A06)
)

// La app siempre usa el tema marítimo (oscuro), sin importar el modo del teléfono.
@Composable
fun TemaFaroSeguro(contenido: @Composable () -> Unit) {
    MaterialTheme(colorScheme = EsquemaMar, content = contenido)
}
