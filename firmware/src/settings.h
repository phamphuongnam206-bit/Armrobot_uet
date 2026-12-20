#pragma once
#include <Preferences.h>
#include <LittleFS.h>
#include "config.h"
#include "pca9685.h"
#include "kinematics.h"
#include "comp.h"

namespace cal {
constexpr uint32_t MAGIC = 0x41524D30 + CAL_REV;
struct ServoCal { uint16_t pmin, pmax; uint8_t amin, amax, home; float vel, acc; };
struct Blob { uint32_t magic; ServoCal s[NUM_SERVOS]; float osc, zero[3], dir[3], floorZ; };
constexpr uint32_t COMP_MAGIC = 0x434D5031;
struct CompBlob { uint32_t magic; float on, sag[3], lin[NUM_SERVOS][2], gap[NUM_SERVOS]; };
constexpr uint32_t PARK_MAGIC = 0x50524B31;
struct ParkBlob { uint32_t magic; uint8_t a[NUM_SERVOS]; };
static Preferences prefs;

inline bool setPulse(uint8_t i, float a, float b) {
  if (fminf(a, b) < 300 || fmaxf(a, b) > CAL_PULSE_MAX_US || fabsf(b - a) < 200) return false;
  SERVOS[i].minPulseUs = lroundf(a);
  SERVOS[i].maxPulseUs = lroundf(b);
  return true;
}

inline bool setLimits(uint8_t i, float a, float b) {
  if (a < 0 || b > 180 || b - a < 5) return false;
  ServoConfig& c = SERVOS[i];
  c.minAngle = lroundf(a);
  c.maxAngle = lroundf(b);
  c.homeAngle = constrain(c.homeAngle, c.minAngle, c.maxAngle);
  PARK[i] = constrain(PARK[i], c.minAngle, c.maxAngle);
  return true;
}

inline bool setHome(uint8_t i, float h) {
  if (h < SERVOS[i].minAngle || h > SERVOS[i].maxAngle) return false;
  SERVOS[i].homeAngle = lroundf(h);
  return true;
}

inline bool setPark(uint8_t i, float p) {
  if (p < SERVOS[i].minAngle || p > SERVOS[i].maxAngle) return false;
  PARK[i] = lroundf(p);
  return true;
}

inline bool setVel(uint8_t i, float v) {
  if (v < 5 || v > 600) return false;
  SERVOS[i].maxVel = v;
  return true;
}

inline bool setAcc(uint8_t i, float a) {
  if (a < 10 || a > 5000) return false;
  SERVOS[i].maxAcc = a;
  return true;
}

inline bool setOsc(float hz) {
  if (hz < 20e6f || hz > 30e6f) return false;
  pca::setOsc(hz);
  return true;
}

inline bool setKin(int k, float z, float d) {
  if (k < 0 || k > 2 || fabsf(z) > 360 || (d != 1.0f && d != -1.0f)) return false;
  kin::zero[k] = z;
  kin::dir[k] = d;
  return true;
}

inline bool setFloor(float z) {
  if (z < -500 || z > 500) return false;
  kin::floorZ = z;
  return true;
}

inline void defaults() {
  for (uint8_t i = 0; i < NUM_SERVOS; i++) { SERVOS[i] = SERVO_DEFAULTS[i]; PARK[i] = PARK_DEFAULTS[i]; }
  pca::setOsc(PCA_OSC_HZ);
  const float z[3] = {SHOULDER_ZERO, ELBOW_ZERO, WPITCH_ZERO}, d[3] = {SHOULDER_DIR, ELBOW_DIR, WPITCH_DIR};
  for (uint8_t k = 0; k < 3; k++) { kin::zero[k] = z[k]; kin::dir[k] = d[k]; }
  kin::floorZ = FLOOR_Z_MM;
  comp::defaults();
}

inline void capture(Blob& b) {
  b.magic = MAGIC;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    const ServoConfig& c = SERVOS[i];
    b.s[i] = {c.minPulseUs, c.maxPulseUs, c.minAngle, c.maxAngle, c.homeAngle, c.maxVel, c.maxAcc};
  }
  b.osc = pca::oscHz;
  for (uint8_t k = 0; k < 3; k++) { b.zero[k] = kin::zero[k]; b.dir[k] = kin::dir[k]; }
  b.floorZ = kin::floorZ;
}

inline void apply(const Blob& b) {
  defaults();
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    const ServoCal& s = b.s[i];
    setPulse(i, s.pmin, s.pmax);
    setLimits(i, s.amin, s.amax);
    setHome(i, s.home);
    setVel(i, s.vel);
    setAcc(i, s.acc);
  }
  setOsc(b.osc);
  for (uint8_t k = 0; k < 3; k++) setKin(k, b.zero[k], b.dir[k]);
  setFloor(b.floorZ);
}

inline void captureComp(CompBlob& b) {
  b.magic = COMP_MAGIC;
  b.on = comp::on ? 1.0f : 0.0f;
  for (uint8_t k = 0; k < 3; k++) b.sag[k] = comp::sag[k];
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    b.lin[i][0] = comp::lin[i][0];
    b.lin[i][1] = comp::lin[i][1];
    b.gap[i] = comp::gap[i];
  }
}

inline void applyComp(const CompBlob& b) {
  comp::setOn(b.on);
  for (uint8_t k = 0; k < 3; k++) comp::setSag(k, b.sag[k]);
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    comp::setLin(i, b.lin[i][0], b.lin[i][1]);
    comp::setGap(i, b.gap[i]);
  }
}

inline void begin() { prefs.begin("arm", false); }

inline bool load() {
  Blob b;
  if (!prefs.isKey("cal") || prefs.getBytes("cal", &b, sizeof(b)) != sizeof(b) || b.magic != MAGIC) return false;
  apply(b);
  CompBlob c;
  if (prefs.isKey("cmp") && prefs.getBytes("cmp", &c, sizeof(c)) == sizeof(c) && c.magic == COMP_MAGIC) applyComp(c);
  ParkBlob k;
  if (prefs.isKey("park") && prefs.getBytes("park", &k, sizeof(k)) == sizeof(k) && k.magic == PARK_MAGIC)
    for (uint8_t i = 0; i < NUM_SERVOS; i++) setPark(i, k.a[i]);
  return true;
}

inline bool save() {
  Blob b;
  capture(b);
  CompBlob c;
  captureComp(c);
  ParkBlob k;
  k.magic = PARK_MAGIC;
  memcpy(k.a, PARK, sizeof(k.a));
  bool ok = prefs.putBytes("cal", &b, sizeof(b)) == sizeof(b);
  ok = prefs.putBytes("cmp", &c, sizeof(c)) == sizeof(c) && ok;
  return prefs.putBytes("park", &k, sizeof(k)) == sizeof(k) && ok;
}

inline uint8_t loadSpeed() { return prefs.isKey("spd") ? prefs.getUChar("spd", 100) : 100; }
inline void saveSpeed(uint8_t pct) { prefs.putUChar("spd", pct); }
}

namespace store {
constexpr uint32_t PATH_MAGIC = 0x50544831;
constexpr const char* PATH_FILE = "/path.bin";
static bool fsOk = false;

inline void begin() { fsOk = LittleFS.begin(true); }

inline bool savePath(const void* data, uint32_t count, uint32_t size) {
  if (!fsOk) return false;
  File f = LittleFS.open(PATH_FILE, "w");
  if (!f) return false;
  uint32_t h[2] = {PATH_MAGIC, count};
  bool ok = f.write((const uint8_t*)h, sizeof(h)) == sizeof(h) &&
            f.write((const uint8_t*)data, count * size) == count * size;
  f.close();
  return ok;
}

inline uint32_t loadPath(void* data, uint32_t maxCount, uint32_t size) {
  if (!fsOk || !LittleFS.exists(PATH_FILE)) return 0;
  File f = LittleFS.open(PATH_FILE, "r");
  if (!f) return 0;
  uint32_t h[2] = {0, 0}, n = 0;
  if (f.read((uint8_t*)h, sizeof(h)) == sizeof(h) && h[0] == PATH_MAGIC && h[1] <= maxCount &&
      f.size() == sizeof(h) + h[1] * size && f.read((uint8_t*)data, h[1] * size) == h[1] * size)
    n = h[1];
  f.close();
  return n;
}
}
