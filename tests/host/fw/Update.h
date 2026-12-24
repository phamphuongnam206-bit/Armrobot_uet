#pragma once
#include <Arduino.h>
#define UPDATE_SIZE_UNKNOWN 0xFFFFFFFF
enum { U_FLASH = 0 };
struct FakeUpdate {
  bool running = false, done = false; size_t got = 0;
  bool isRunning() { return running; }
  void abort() { running = false; }
  bool begin(size_t, int) { running = true; done = false; got = 0; return true; }
  size_t write(uint8_t*, size_t n) { got += n; return n; }
  bool end(bool) { running = false; return done = true; }
};
extern FakeUpdate Update;
