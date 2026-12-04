plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose) // activa el compilador de Jetpack Compose
}

// Redirigir buildDirectory fuera de OneDrive para evitar AccessDeniedException y bloqueos de sincronizacion
layout.buildDirectory.set(file("C:/tmp/FaroSeguro/app/build"))

android {
    namespace = "com.example.faroseguro"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.example.faroseguro"
        minSdk = 24
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.appcompat)
    implementation(libs.material)

    // Jetpack Compose (el BOM fija las versiones compatibles entre sí)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.ui.tooling.preview)
    debugImplementation(libs.androidx.compose.ui.tooling)
}
