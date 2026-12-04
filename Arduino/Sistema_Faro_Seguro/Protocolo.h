// Protocolo.h - Aqui vive TODA la logica de seguridad del Arduino.
// No usa nada de Arduino (el tiempo y el azar se los pasa el sketch), por eso
// se puede probar entera en un computador antes de subirla a la placa.
//
// COMO FUNCIONA (reto y respuesta):
//
//   1) La app pide un reto:       GET /reto
//      El Arduino responde:       R:<16 caracteres al azar>     (el "nonce")
//
//   2) La app firma su orden con la clave secreta y la manda:
//        GET /orden?m=<modo>&n=<nonce>&f=<firma>
//      donde firma = HMAC-SHA256(clave, "m=<modo>&n=<nonce>"), primeros 32 hex.
//
//   3) El Arduino recalcula la firma. Si coincide, cambia el modo y responde:
//        OK;M:<modo>;F:<firma de la respuesta>
//      La app revisa esa firma, asi nadie puede hacerse pasar por el Arduino.
//
// LO QUE EVITA:
//   - Que cualquiera mande ordenes ........ sin la clave no se puede firmar.
//   - Copiar una orden y repetirla ........ cada reto sirve UNA sola vez y vence en 10 s.
//   - Cambiar el modo en el camino ........ el modo va dentro de la firma.
//   - Adivinar la firma a fuerza bruta .... 5 fallos seguidos = bloqueo de 30 s.
//   - Peticiones raras o gigantes ......... formato estricto, todo se valida.
//   - Ver la clave espiando la red ........ la clave NUNCA viaja, solo la firma.

#pragma once
#include "Seguridad.h"

class ProtocoloSeguro {
 public:
  static const uint8_t MODO_MAXIMO = 5;           // modos 0 a 5
  static const uint8_t MODO_ARRANQUE = 5;         // al encender: 5 = apagadas
  static const uint32_t VIDA_RETO_MS = 10000;     // un reto vence a los 10 s
  static const uint8_t MAX_FALLOS = 5;            // fallos seguidos permitidos
  static const uint32_t BLOQUEO_MS = 30000;       // castigo: 30 s sin atender ordenes

  // Largos exactos de lo que se acepta (todo lo demas se rechaza).
  static const size_t LARGO_RETO = 18;            // "GET /reto HTTP/1.x"
  static const size_t LARGO_ORDEN = 77;           // "GET /orden?m=D&n=<16>&f=<32> HTTP/1.x"

  void iniciar(const uint8_t clave32[32]) {
    memcpy(clave_, clave32, 32);
    modo_ = MODO_ARRANQUE;      // arranca SIEMPRE apagado (modo 5)
    retoVigente_ = false;
    contador_ = 0;
    fallos_ = 0;
    enBloqueo_ = false;
  }

  uint8_t modo() const { return modo_; }

  bool bloqueado(uint32_t ahora) {
    if (enBloqueo_ && (uint32_t)(ahora - inicioBloqueo_) >= BLOQUEO_MS) enBloqueo_ = false;
    return enBloqueo_;
  }

  // Procesa la primera linea de la peticion HTTP (sin \r ni \n).
  // Escribe el cuerpo de la respuesta en "cuerpo" y devuelve el codigo HTTP.
  int manejar(const char* linea, uint32_t ahora, uint32_t entropia, char* cuerpo, size_t max) {
    size_t largo = strlen(linea);

    // ---- GET /reto ----
    if (empiezaCon(linea, "GET /reto")) {
      if (largo != LARGO_RETO || !versionHttpOk(linea, 9) ) return error(cuerpo, max, 400);
      generarReto(ahora, entropia);
      cuerpo[0] = 'R'; cuerpo[1] = ':';
      memcpy(cuerpo + 2, reto_, 16);
      cuerpo[18] = '\0';
      return 200;
    }

    // ---- GET /orden ----
    if (empiezaCon(linea, "GET /orden")) {
      if (bloqueado(ahora)) return error(cuerpo, max, 429);      // castigo activo

      // formato exacto, posicion por posicion
      if (largo != LARGO_ORDEN || !empiezaCon(linea, "GET /orden?m=") ||
          !versionHttpOk(linea, 68) || memcmp(linea + 14, "&n=", 3) != 0 ||
          memcmp(linea + 33, "&f=", 3) != 0 || memcmp(linea + 68, " HTTP/1.", 8) != 0) {
        return error(cuerpo, max, 400);
      }
      char modoChar = linea[13];
      const char* nonce = linea + 17;
      const char* firma = linea + 36;
      if (modoChar < '0' || modoChar > (char)('0' + MODO_MAXIMO)) return error(cuerpo, max, 400);
      for (int i = 0; i < 16; i++) if (!seg::esHex(nonce[i])) return error(cuerpo, max, 400);
      for (int i = 0; i < 32; i++) if (!seg::esHex(firma[i])) return error(cuerpo, max, 400);

      // El reto se gasta SIEMPRE, salga bien o mal: no se puede reintentar con el mismo.
      bool retoOk = retoVigente_ && (uint32_t)(ahora - retoDesde_) <= VIDA_RETO_MS &&
                    seg::igualesConstante(nonce, reto_, 16);
      retoVigente_ = false;

      // Firma esperada = HMAC(clave, "m=D&n=<nonce>")
      char msg[24];
      msg[0] = 'm'; msg[1] = '='; msg[2] = modoChar; msg[3] = '&'; msg[4] = 'n'; msg[5] = '=';
      memcpy(msg + 6, nonce, 16);
      uint8_t mac[32];
      seg::hmacSha256(clave_, 32, (const uint8_t*)msg, 22, mac);
      char macHex[65];
      seg::bytesAHex(mac, 16, macHex);                            // primeros 32 hex
      bool firmaOk = seg::igualesConstante(firma, macHex, 32);

      if (!(retoOk && firmaOk)) {
        fallos_++;
        if (fallos_ >= MAX_FALLOS) {
          enBloqueo_ = true;
          inicioBloqueo_ = ahora;
          fallos_ = 0;
        }
        return error(cuerpo, max, 403);        // mismo mensaje para cualquier fallo
      }

      // ---- todo bien ----
      fallos_ = 0;
      modo_ = (uint8_t)(modoChar - '0');

      // Respuesta firmada: "r=OK&m=D&n=<nonce>"
      char rsp[32];
      memcpy(rsp, "r=OK&m=", 7);
      rsp[7] = modoChar;
      memcpy(rsp + 8, "&n=", 3);
      memcpy(rsp + 11, nonce, 16);
      uint8_t mac2[32];
      seg::hmacSha256(clave_, 32, (const uint8_t*)rsp, 27, mac2);
      char mac2Hex[65];
      seg::bytesAHex(mac2, 16, mac2Hex);
      memcpy(cuerpo, "OK;M:", 5);
      cuerpo[5] = modoChar;
      memcpy(cuerpo + 6, ";F:", 3);
      memcpy(cuerpo + 9, mac2Hex, 32);
      cuerpo[41] = '\0';
      return 200;
    }

    return error(cuerpo, max, 404);   // cualquier otra ruta: no existe
  }

 private:
  uint8_t clave_[32];
  uint8_t modo_;
  char reto_[17];
  bool retoVigente_;
  uint32_t retoDesde_;
  uint32_t contador_;
  uint8_t fallos_;
  bool enBloqueo_;
  uint32_t inicioBloqueo_;

  static bool empiezaCon(const char* s, const char* prefijo) {
    return strncmp(s, prefijo, strlen(prefijo)) == 0;
  }

  // Revisa " HTTP/1." + un digito (0 o 1) que empieza en la posicion "pos".
  static bool versionHttpOk(const char* s, size_t pos) {
    if (strlen(s) < pos + 9) return false;
    if (memcmp(s + pos, " HTTP/1.", 8) != 0) return false;
    char v = s[pos + 8];
    return v == '0' || v == '1';
  }

  static int error(char* cuerpo, size_t max, int codigo) {
    if (max >= 4) { cuerpo[0] = 'E'; cuerpo[1] = 'R'; cuerpo[2] = 'R'; cuerpo[3] = '\0'; }
    return codigo;
  }

  // Reto impredecible: se mezcla la clave secreta con contador, reloj y ruido electrico.
  // Quien no conoce la clave no puede adivinar el siguiente aunque conozca los anteriores.
  void generarReto(uint32_t ahora, uint32_t entropia) {
    contador_++;
    seg::Sha256 s;
    seg::sha256Inicio(s);
    seg::sha256Agregar(s, clave_, 32);
    seg::sha256Agregar(s, (const uint8_t*)&contador_, 4);
    seg::sha256Agregar(s, (const uint8_t*)&ahora, 4);
    seg::sha256Agregar(s, (const uint8_t*)&entropia, 4);
    uint8_t h[32];
    seg::sha256Fin(s, h);
    seg::bytesAHex(h, 8, reto_);                  // 16 caracteres hex
    retoVigente_ = true;
    retoDesde_ = ahora;
  }
};
