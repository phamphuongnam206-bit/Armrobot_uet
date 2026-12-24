#pragma once
#include <Arduino.h>
#include <Wire.h>
#include "config.h"

namespace pca {
constexpr uint8_t MODE1 = 0x00, MODE2 = 0x01, LED0 = 0x06, PRESCALE = 0xFE;
constexpr uint8_t SLEEP = 0x10, AI = 0x20, RESTART = 0x80, FULL = 0x10, OUTDRV = 0x04;
constexpr uint8_t MAX_FAILS = 3;

static float periodUs = 20000.0f;
static float oscHz = PCA_OSC_HZ;
static bool ok = false;
static uint8_t fails = 0;
static uint16_t sent[16];

inline uint8_t prescale() { return (uint8_t)(lroundf(PCA_OSC_HZ / (4096.0f * SERVO_FREQ_HZ)) - 1); }
inline float period() { return 1e6f * 4096.0f * (prescale() + 1) / oscHz; }
inline void setOsc(float hz) { oscHz = hz; periodUs = period(); }

inline bool write8(uint8_t reg, uint8_t v) {
  Wire.beginTransmission(PCA_ADDR);
  Wire.write(reg);
  Wire.write(v);
  return Wire.endTransmission() == 0;
}

inline bool read(uint8_t reg, uint8_t* buf, uint8_t n) {
  Wire.beginTransmission(PCA_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(PCA_ADDR, n) != n) return false;
  for (uint8_t i = 0; i < n; i++) buf[i] = Wire.read();
  return true;
}

inline bool writeCh(uint8_t ch, uint16_t on, uint16_t off) {
  Wire.beginTransmission(PCA_ADDR);
  Wire.write(LED0 + 4 * ch);
  Wire.write(on & 0xFF);
  Wire.write(on >> 8);
  Wire.write(off & 0xFF);
  Wire.write(off >> 8);
  return Wire.endTransmission() == 0;
}

inline bool probe() {
  Wire.beginTransmission(PCA_ADDR);
  return Wire.endTransmission() == 0;
}

inline bool begin() {
  fails = 0;
  memset(sent, 0, sizeof(sent));
  if (!probe()) return ok = false;
  uint8_t pre = prescale();
  periodUs = period();
  uint8_t m1 = 0, ps = 0;
  bool running = read(MODE1, &m1, 1) && read(PRESCALE, &ps, 1) && !(m1 & SLEEP) && ps == pre;
  if (running) return ok = write8(MODE1, AI);
  bool w = write8(MODE1, SLEEP) && write8(PRESCALE, pre) && write8(MODE2, OUTDRV) && write8(MODE1, AI);
  delay(1);
  return ok = w && write8(MODE1, AI | RESTART);
}

inline void track(bool good) {
  if (good) fails = 0;
  else if (++fails >= MAX_FAILS) ok = false;
}

inline void put(uint8_t ch, uint16_t v) {
  bool good = writeCh(ch, 0, v);
  sent[ch] = good ? v : 0;
  track(good);
}

inline void pulseUs(uint8_t ch, float us, bool live = true) {
  if (!ok) return;
  long ticks = lroundf(us * 4096.0f / periodUs);
  uint16_t v = (uint16_t)constrain(ticks, 1L, 4095L) | (live ? 0 : 0x1000);
  if (v != sent[ch]) put(ch, v);
}

inline void off(uint8_t ch) {
  if (ok) put(ch, 0x1000);
}

inline bool readPulseUs(uint8_t ch, float& us, bool* rested = nullptr) {
  uint8_t b[4];
  if (rested) *rested = false;
  if (!ok || !read(LED0 + 4 * ch, b, 4)) return false;
  if (b[1] & FULL) return false;
  bool idle = b[3] & FULL;
  if (idle && !rested) return false;
  uint16_t ticks = ((b[2] | ((b[3] & 0x0F) << 8)) - (b[0] | ((b[1] & 0x0F) << 8))) & 0x0FFF;
  if (ticks == 0) return false;
  if (rested) *rested = idle;
  us = ticks * periodUs / 4096.0f;
  return true;
}

inline uint8_t scan(uint8_t* found, uint8_t maxN) {
  uint8_t n = 0;
  for (uint8_t a = 1; a < 127 && n < maxN; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) found[n++] = a;
  }
  return n;
}
}

inline float angleToUs(uint8_t i, float angle) { return constrain(usAt(i, angle), RAW_MIN_US, RAW_MAX_US); }
inline long usInt(uint8_t i, float angle) { return lroundf(angleToUs(i, angle)); }
inline long loUs(uint8_t i) { return min(usInt(i, SERVOS[i].minAngle), usInt(i, SERVOS[i].maxAngle)); }
inline long hiUs(uint8_t i) { return max(usInt(i, SERVOS[i].minAngle), usInt(i, SERVOS[i].maxAngle)); }

inline void servoWrite(uint8_t i, float angle) { pca::pulseUs(SERVOS[i].pcaCh, angleToUs(i, angle)); }

inline bool servoRead(uint8_t i, float& angle, bool* rested = nullptr) {
  float us;
  if (!pca::readPulseUs(SERVOS[i].pcaCh, us, rested)) return false;
  angle = degAt(i, us);
  return true;
}
