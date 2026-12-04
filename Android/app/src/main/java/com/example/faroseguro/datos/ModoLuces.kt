package com.example.faroseguro.datos

// Los 6 modos del Sistema de luces. "numero" es lo que entiende el Arduino (0 a 5).
// "descripcion" es lo que se muestra en la app para explicar qué hace cada modo.
enum class ModoLuces(val numero: Int, val texto: String, val descripcion: String) {
    AUTOMATICO(0, "Automático", "Modo base: deja encendido el LED 1."),
    LED_1(1, "LED 1 fijo", "Enciende solo el LED 1."),
    LED_2(2, "LED 2 fijo", "Enciende solo el LED 2."),
    ALTERNADOS(3, "Alternados", "Los dos LED se turnan: mientras uno enciende, el otro se apaga."),
    JUNTOS(4, "Juntos", "Los dos LED parpadean al mismo tiempo."),
    APAGADAS(5, "Apagadas", "Apaga los dos LED. Es el estado con el que arranca el Arduino.")
}
