// Mini-simulacion de la API de Arduino SOLO para revisar que el sketch compila en el computador.
#pragma once
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stddef.h>
#define OUTPUT 1
#define HIGH 1
#define LOW 0
#define A0 14
#define WL_CONNECTED 3
inline unsigned long millis() { return 0; }
inline unsigned long micros() { return 0; }
inline void pinMode(int, int) {}
inline void digitalWrite(int, int) {}
inline int analogRead(int) { return 0; }
struct IPAddress { };
struct SerialMock {
  void begin(int) {}
  void print(const char*) {}
  void print(int) {}
  void println(const char*) {}
  void println(int) {}
  void println(IPAddress) {}
};
static SerialMock Serial;
