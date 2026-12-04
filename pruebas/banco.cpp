// Banco de pruebas en el computador: usa EXACTAMENTE el mismo Protocolo.h que va al Arduino.
// Lee comandos por stdin (desde Python) y responde por stdout.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <string>
#include <iostream>
#include "../Arduino/Sistema_Faro_Seguro/Protocolo.h"

int main(int argc, char** argv) {
  uint8_t clave[32];
  const char* hex = getenv("CLAVE_HEX");
  if (!hex || !seg::hexABytes(hex, 64, clave)) { fprintf(stderr, "falta CLAVE_HEX valida\n"); return 2; }
  ProtocoloSeguro p;
  p.iniciar(clave);
  std::string linea;
  while (std::getline(std::cin, linea)) {
    if (linea.rfind("MODO", 0) == 0) { printf("%d\n", p.modo()); fflush(stdout); continue; }
    if (linea.rfind("HMAC ", 0) == 0) {   // HMAC <keyhex> <mensaje>  (para comparar con Python)
      size_t sp = linea.find(' ', 5);
      std::string kh = linea.substr(5, sp - 5), msg = linea.substr(sp + 1);
      uint8_t k[128]; seg::hexABytes(kh.c_str(), kh.size(), k);
      uint8_t out[32]; seg::hmacSha256(k, kh.size() / 2, (const uint8_t*)msg.c_str(), msg.size(), out);
      char h[65]; seg::bytesAHex(out, 32, h); printf("%s\n", h); fflush(stdout); continue;
    }
    // formato: <ms> <entropia> <linea de peticion>
    unsigned long ms, ent; int off = 0;
    if (sscanf(linea.c_str(), "%lu %lu %n", &ms, &ent, &off) < 2) { printf("0 formato\n"); fflush(stdout); continue; }
    char cuerpo[128] = {0};
    int code = p.manejar(linea.c_str() + off, (uint32_t)ms, (uint32_t)ent, cuerpo, sizeof(cuerpo));
    printf("%d %s\n", code, cuerpo); fflush(stdout);
  }
  return 0;
}
