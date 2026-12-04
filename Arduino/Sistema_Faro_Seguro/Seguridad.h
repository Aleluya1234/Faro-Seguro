// Seguridad.h - SHA-256 y HMAC-SHA256 hechos a mano (sin librerias extra).
// Es C++ normal, no usa nada de Arduino. Por eso se puede probar en un computador.
//
// HMAC-SHA256 = una "firma" que solo puede calcular quien conoce la clave secreta.
// Si alguien cambia aunque sea 1 letra del mensaje, la firma deja de coincidir.

#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>

namespace seg {

static const uint32_t K256[64] = {
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

struct Sha256 {
  uint32_t h[8];
  uint8_t buf[64];
  uint32_t n;       // bytes guardados en buf
  uint64_t total;   // bytes totales procesados
};

inline uint32_t rotr(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }

inline void sha256Bloque(Sha256& s, const uint8_t* p) {
  uint32_t w[64];
  for (int i = 0; i < 16; i++) {
    w[i] = ((uint32_t)p[4 * i] << 24) | ((uint32_t)p[4 * i + 1] << 16) |
           ((uint32_t)p[4 * i + 2] << 8) | (uint32_t)p[4 * i + 3];
  }
  for (int i = 16; i < 64; i++) {
    uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
    uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
    w[i] = w[i - 16] + s0 + w[i - 7] + s1;
  }
  uint32_t a = s.h[0], b = s.h[1], c = s.h[2], d = s.h[3];
  uint32_t e = s.h[4], f = s.h[5], g = s.h[6], h = s.h[7];
  for (int i = 0; i < 64; i++) {
    uint32_t S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
    uint32_t ch = (e & f) ^ ((~e) & g);
    uint32_t t1 = h + S1 + ch + K256[i] + w[i];
    uint32_t S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
    uint32_t mj = (a & b) ^ (a & c) ^ (b & c);
    uint32_t t2 = S0 + mj;
    h = g; g = f; f = e; e = d + t1;
    d = c; c = b; b = a; a = t1 + t2;
  }
  s.h[0] += a; s.h[1] += b; s.h[2] += c; s.h[3] += d;
  s.h[4] += e; s.h[5] += f; s.h[6] += g; s.h[7] += h;
}

inline void sha256Inicio(Sha256& s) {
  static const uint32_t IV[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                                 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
  for (int i = 0; i < 8; i++) s.h[i] = IV[i];
  s.n = 0;
  s.total = 0;
}

inline void sha256Agregar(Sha256& s, const uint8_t* datos, size_t largo) {
  s.total += largo;
  for (size_t i = 0; i < largo; i++) {
    s.buf[s.n++] = datos[i];
    if (s.n == 64) {
      sha256Bloque(s, s.buf);
      s.n = 0;
    }
  }
}

inline void sha256Fin(Sha256& s, uint8_t salida[32]) {
  uint64_t bits = s.total * 8;
  s.buf[s.n++] = 0x80;
  if (s.n > 56) {
    while (s.n < 64) s.buf[s.n++] = 0;
    sha256Bloque(s, s.buf);
    s.n = 0;
  }
  while (s.n < 56) s.buf[s.n++] = 0;
  for (int i = 7; i >= 0; i--) s.buf[s.n++] = (uint8_t)(bits >> (8 * i));
  sha256Bloque(s, s.buf);
  for (int i = 0; i < 8; i++) {
    salida[4 * i] = (uint8_t)(s.h[i] >> 24);
    salida[4 * i + 1] = (uint8_t)(s.h[i] >> 16);
    salida[4 * i + 2] = (uint8_t)(s.h[i] >> 8);
    salida[4 * i + 3] = (uint8_t)(s.h[i]);
  }
}

// HMAC-SHA256 (RFC 2104). La clave puede medir cualquier largo.
inline void hmacSha256(const uint8_t* clave, size_t largoClave,
                       const uint8_t* msg, size_t largoMsg, uint8_t salida[32]) {
  uint8_t k[64];
  memset(k, 0, sizeof(k));
  if (largoClave > 64) {
    Sha256 t;
    sha256Inicio(t);
    sha256Agregar(t, clave, largoClave);
    sha256Fin(t, k);
  } else {
    memcpy(k, clave, largoClave);
  }
  uint8_t pad[64];
  uint8_t interno[32];
  for (int i = 0; i < 64; i++) pad[i] = k[i] ^ 0x36;
  Sha256 s;
  sha256Inicio(s);
  sha256Agregar(s, pad, 64);
  sha256Agregar(s, msg, largoMsg);
  sha256Fin(s, interno);
  for (int i = 0; i < 64; i++) pad[i] = k[i] ^ 0x5c;
  sha256Inicio(s);
  sha256Agregar(s, pad, 64);
  sha256Agregar(s, interno, 32);
  sha256Fin(s, salida);
}

// ---------- utilidades de texto hexadecimal ----------

inline bool esHex(char c) {
  return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');   // solo minusculas
}

inline int valorHex(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

// Convierte "a1b2..." a bytes. Devuelve false si hay un caracter que no es hex.
inline bool hexABytes(const char* hex, size_t nHex, uint8_t* salida) {
  if (nHex % 2 != 0) return false;
  for (size_t i = 0; i < nHex; i += 2) {
    int a = valorHex(hex[i]);
    int b = valorHex(hex[i + 1]);
    if (a < 0 || b < 0) return false;
    salida[i / 2] = (uint8_t)((a << 4) | b);
  }
  return true;
}

// Convierte bytes a texto hex en minusculas (y agrega el '\0' final).
inline void bytesAHex(const uint8_t* b, size_t n, char* salida) {
  static const char* D = "0123456789abcdef";
  for (size_t i = 0; i < n; i++) {
    salida[2 * i] = D[b[i] >> 4];
    salida[2 * i + 1] = D[b[i] & 0x0f];
  }
  salida[2 * n] = '\0';
}

// Comparacion que tarda SIEMPRE lo mismo, haya o no diferencias.
// Asi nadie puede adivinar la firma midiendo cuanto demora la respuesta.
inline bool igualesConstante(const char* a, const char* b, size_t n) {
  uint8_t dif = 0;
  for (size_t i = 0; i < n; i++) dif |= (uint8_t)(a[i] ^ b[i]);
  return dif == 0;
}

}  // namespace seg
