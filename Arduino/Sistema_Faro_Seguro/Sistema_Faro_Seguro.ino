// SISTEMA FARO SEGURO - Arduino UNO R4 WiFi con 2 LEDs rojos
//
//   Pin 9  -> resistencia (1 k, ver guia) -> LED 1 -> GND
//   Pin 10 -> resistencia (1 k, ver guia) -> LED 2 -> GND
//   (la resistencia va en la pata larga = anodo; la pata corta = catodo va a GND)
//
// Este Arduino ya NO habla con la app. Solo atiende al INTERMEDIARIO (el notebook con
// Python), y solo si sus ordenes vienen firmadas con la clave secreta (HMAC).
// Toda la seguridad esta en Protocolo.h.
//
// ARCHIVOS DE ESTE SKETCH (deben estar en la misma carpeta / como pestanas del IDE):
//   Sistema_Faro_Seguro.ino   este archivo: WiFi, servidor y LEDs
//   Protocolo.h                   reglas de seguridad (reto, firma, bloqueo, validacion)
//   Seguridad.h                   SHA-256 y HMAC
//   arduino_secrets.h             TUS datos secretos (ver arduino_secrets.h.example)
//
// MODOS (los mismos 6 de siempre):
//   0 = AUTOMATICO   LED 1 fijo si hay WiFi
//   1 = LED 1 fijo
//   2 = LED 2 fijo
//   3 = ALTERNADOS   uno se prende y el otro se apaga, una y otra vez
//   4 = JUNTOS       los dos parpadean al mismo tiempo
//   5 = APAGADAS
// Al encender SIEMPRE parte en modo 5 (apagadas).
//
// SIN WiFi        -> el LED 2 parpadea (intentando conectar)
// CLAVE INVALIDA  -> los dos LEDs parpadean juntos y no se atiende a nadie
//
// Todo con millis(), sin delay(), para que la placa siga respondiendo.

#include <WiFiS3.h>
#include "arduino_secrets.h"   // WIFI_NOMBRE, WIFI_CLAVE, CLAVE_HEX
#include "Protocolo.h"

// ---------- PINES ----------
const int PIN_LED_1 = 9;
const int PIN_LED_2 = 10;

// ---------- TIEMPOS (milisegundos) ----------
const unsigned long INTERVALO_REVISION_WIFI = 1000;
const unsigned long INTERVALO_REINTENTO = 8000;
const unsigned long INTERVALO_PARPADEO = 500;
const unsigned long TIEMPO_MAXIMO_PETICION = 700;   // si un cliente tarda mas, se corta

// ---------- LIMITES ----------
const size_t MAX_LINEA = 96;          // la peticion valida mide 77, lo demas sobra
const int MAX_ENCABEZADOS = 20;       // lineas de encabezado que se leen y se tiran

WiFiServer servidor(80);
ProtocoloSeguro seguridad;

bool claveValida = false;
bool conectado = false;
bool parpadeoEncendido = false;
unsigned long ultimaRevision = 0;
unsigned long ultimoIntento = 0;
unsigned long ultimoParpadeo = 0;

// ---------- CLAVE ----------
// La clave debe tener 64 caracteres hex (32 bytes) y no puede ser un solo caracter repetido.
bool cargarClave() {
  const char* k = CLAVE_HEX;
  if (strlen(k) != 64) return false;
  uint8_t bytes[32];
  if (!seg::hexABytes(k, 64, bytes)) return false;
  bool todosIguales = true;
  for (int i = 1; i < 64; i++) if (k[i] != k[0]) todosIguales = false;
  if (todosIguales) { memset(bytes, 0, sizeof(bytes)); return false; }
  seguridad.iniciar(bytes);
  memset(bytes, 0, sizeof(bytes));     // no dejamos copias de la clave dando vueltas
  return true;
}

// ---------- RUIDO ELECTRICO + RELOJ (para que los retos no sean predecibles) ----------
uint32_t tomarEntropia() {
  uint32_t e = micros();
  for (int i = 0; i < 8; i++) {
    e = (e << 3) ^ (e >> 29) ^ (uint32_t)analogRead(A0 + (i % 4)) ^ micros();
  }
  return e;
}

// ---------- WIFI ----------
void intentarConectar() {
  Serial.println("Conectando al WiFi...");     // OJO: nunca se imprime el nombre ni la clave
  WiFi.begin(WIFI_NOMBRE, WIFI_CLAVE);
  ultimoIntento = millis();
}

void revisarWifi() {
  bool ahora = (WiFi.status() == WL_CONNECTED);
  if (ahora && !conectado) {
    servidor.begin();
    Serial.print("WiFi conectado. IP: ");
    Serial.println(WiFi.localIP());
  }
  if (!ahora && conectado) {
    Serial.println("WiFi perdido");
    ultimoIntento = millis();
  }
  conectado = ahora;
  if (!conectado && millis() - ultimoIntento >= INTERVALO_REINTENTO) intentarConectar();
}

// ---------- LEER UNA LINEA DE LA PETICION ----------
// Guarda en "buf" (con tope) y devuelve: 0 = linea completa, 1 = era demasiado larga,
// 2 = se acabo el tiempo o se corto la conexion. "largo" recibe cuantos caracteres se guardaron.
int leerLinea(WiFiClient& c, char* buf, size_t max, unsigned long inicio, size_t& largo) {
  size_t n = 0;
  bool larga = false;
  while (c.connected() && millis() - inicio < TIEMPO_MAXIMO_PETICION) {
    if (!c.available()) continue;
    int ch = c.read();
    if (ch < 0) continue;
    if (ch == '\n') { buf[n] = '\0'; largo = n; return larga ? 1 : 0; }
    if (ch == '\r') continue;
    if (n < max - 1) buf[n++] = (char)ch; else larga = true;   // lo que sobra se tira
  }
  buf[n] = '\0';
  largo = n;
  return 2;
}

void responder(WiFiClient& c, int codigo, const char* cuerpo) {
  const char* texto = "Error";
  if (codigo == 200) texto = "OK";
  else if (codigo == 400) texto = "Bad Request";
  else if (codigo == 403) texto = "Forbidden";
  else if (codigo == 404) texto = "Not Found";
  else if (codigo == 429) texto = "Too Many Requests";
  c.print("HTTP/1.1 ");
  c.print(codigo);
  c.print(" ");
  c.print(texto);
  c.print("\r\nContent-Type: text/plain\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: ");
  c.print((int)strlen(cuerpo));
  c.print("\r\n\r\n");
  c.print(cuerpo);
  c.flush();
}

// ---------- ATENDER A UN CLIENTE ----------
void atenderCliente() {
  WiFiClient cliente = servidor.available();
  if (!cliente) return;

  unsigned long inicio = millis();
  char linea[MAX_LINEA];
  size_t largo = 0;
  int estado = leerLinea(cliente, linea, sizeof(linea), inicio, largo);

  if (estado == 2) {            // no mando nada util a tiempo: se corta sin responder
    cliente.stop();
    return;
  }

  // Se leen y se botan los encabezados (con tope) para cerrar la conexion limpiamente.
  char basura[MAX_LINEA];
  for (int i = 0; i < MAX_ENCABEZADOS; i++) {
    size_t n = 0;
    int e = leerLinea(cliente, basura, sizeof(basura), inicio, n);
    if (e == 2 || n == 0) break;      // linea vacia = fin de encabezados
  }

  char cuerpo[64];
  int codigo;
  if (estado == 1) {                 // linea demasiado larga
    strcpy(cuerpo, "ERR");
    codigo = 400;
  } else {
    uint8_t modoAntes = seguridad.modo();
    codigo = seguridad.manejar(linea, millis(), tomarEntropia(), cuerpo, sizeof(cuerpo));
    if (codigo == 200 && seguridad.modo() != modoAntes) {
      Serial.print("Modo cambiado a ");
      Serial.println(seguridad.modo());
    }
  }
  if (codigo == 403 || codigo == 429) {
    Serial.print("Peticion rechazada (");
    Serial.print(codigo);
    Serial.println(")");
  }
  responder(cliente, codigo, cuerpo);
  cliente.stop();
}

// ---------- LEDS ----------
void actualizarLeds() {
  if (millis() - ultimoParpadeo >= INTERVALO_PARPADEO) {
    ultimoParpadeo = millis();
    parpadeoEncendido = !parpadeoEncendido;
  }

  bool led1 = false;
  bool led2 = false;

  if (!claveValida) {                       // error de configuracion: los dos parpadean
    led1 = parpadeoEncendido;
    led2 = parpadeoEncendido;
  } else if (!conectado) {                  // sin WiFi: parpadea el LED 2
    led2 = parpadeoEncendido;
  } else {
    switch (seguridad.modo()) {
      case 0: led1 = true; break;                                   // automatico: hay WiFi
      case 1: led1 = true; break;
      case 2: led2 = true; break;
      case 3: led1 = parpadeoEncendido; led2 = !parpadeoEncendido; break;
      case 4: led1 = parpadeoEncendido; led2 = parpadeoEncendido; break;
      default: break;                                               // modo 5: apagadas
    }
  }
  digitalWrite(PIN_LED_1, led1 ? HIGH : LOW);
  digitalWrite(PIN_LED_2, led2 ? HIGH : LOW);
}

// ---------- SETUP Y LOOP ----------
void setup() {
  Serial.begin(9600);
  pinMode(PIN_LED_1, OUTPUT);
  pinMode(PIN_LED_2, OUTPUT);
  digitalWrite(PIN_LED_1, LOW);
  digitalWrite(PIN_LED_2, LOW);

  claveValida = cargarClave();
  if (!claveValida) {
    Serial.println("ERROR: CLAVE_HEX debe tener 64 caracteres hexadecimales (0-9, a-f). No se atendera a nadie.");
    return;
  }
  intentarConectar();
}

void loop() {
  if (!claveValida) {          // sin clave valida la placa no hace nada util
    actualizarLeds();
    return;
  }
  if (millis() - ultimaRevision >= INTERVALO_REVISION_WIFI) {
    ultimaRevision = millis();
    revisarWifi();
  }
  if (conectado) atenderCliente();
  actualizarLeds();
}
