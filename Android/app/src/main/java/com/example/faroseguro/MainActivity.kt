package com.example.faroseguro

import android.graphics.Color
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.example.faroseguro.ui.PantallaLuces
import com.example.faroseguro.ui.TemaFaroSeguro

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // SEGURIDAD: bloquea capturas de pantalla y oculta la app en la vista de "recientes",
        // para que la clave no se filtre por una captura.
        window.setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE)
        // Barras del sistema transparentes con iconos claros, porque el fondo siempre es azul oscuro.
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(Color.TRANSPARENT)
        )
        setContent {
            TemaFaroSeguro {
                PantallaLuces()
            }
        }
    }
}
