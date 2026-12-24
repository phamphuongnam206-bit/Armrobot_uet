#pragma once
#include <Arduino.h>
enum { WIFI_AP = 2 };
struct FakeWiFi {
  int stations = 0;
  void mode(int) {}
  bool softAP(const char*, const char*) { return true; }
  IPAddress softAPIP() { return IPAddress(0x0104A8C0); }
  int softAPgetStationNum() { return stations; }
};
extern FakeWiFi WiFi;
