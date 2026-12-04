#pragma once
#include "Arduino.h"
struct WiFiClient {
  bool connected() { return false; }
  int available() { return 0; }
  int read() { return -1; }
  void print(const char*) {}
  void print(int) {}
  void flush() {}
  void stop() {}
  operator bool() { return false; }
};
struct WiFiServer {
  WiFiServer(int) {}
  void begin() {}
  WiFiClient available() { return WiFiClient(); }
};
struct WiFiClass {
  int status() { return 0; }
  void begin(const char*, const char*) {}
  IPAddress localIP() { return IPAddress(); }
};
static WiFiClass WiFi;
