#pragma once
#include <Preferences.h>
#include <LittleFS.h>
#include "config.h"
#include "pca9685.h"
#include "kinematics.h"
#include "comp.h"
#include "idle.h"

namespace cal {
constexpr uint32_t MAGIC = 0x41525530 + CAL_REV;
struct ServoCal { uint16_t us0, us180, lo, hi, home, park; float vel, acc; };
struct Blob { uint32_t magic; ServoCal s[NUM_SERVOS]; float osc, zero[3], dir[3], floorZ; };
constexpr uint32_t DEG_MAGIC = 0x41524D30 + CAL_REV;
struct DegCal { uint16_t us0, us180; uint8_t lo, hi, home; float vel, acc; };
struct DegBlob { uint32_t magic; DegCal s[NUM_SERVOS]; float osc, zero[3], dir[3], floorZ; };
constexpr uint32_t DEG_PARK_MAGIC = 0x50524B31;
struct DegPark { uint32_t magic; uint8_t a[NUM_SERVOS]; };
constexpr uint32_t COMP_MAGIC = 0x434D5031;
struct CompBlob { uint32_t magic; float on, sag[3], lin[NUM_SERVOS][2], gap[NUM_SERVOS]; };
constexpr float RANGE_MIN_US = 50.0f;
static Preferences prefs;

inline bool setPulse(uint8_t i, float a, float b) {
  if (fminf(a, b) < 300 || fmaxf(a, b) > CAL_PULSE_MAX_US || fabsf(b - a) < 200) return false;
  SERVOS[i].minPulseUs = lroundf(a);
  SERVOS[i].maxPulseUs = lroundf(b);
  return true;
}

inline void limit(uint8_t i, float a, float b) {
  ServoConfig& c = SERVOS[i];
  c.minAngle = a;
  c.maxAngle = b;
  c.homeAngle = constrain(c.homeAngle, a, b);
  PARK[i] = constrain(PARK[i], a, b);
}

inline bool setLimits(uint8_t i, float a, float b) {
  if (a < 0 || b > 180 || b - a < 5) return false;
  limit(i, a, b);
  return true;
}

inline bool setRangeUs(uint8_t i, float lo, float hi) {
  if (lo < RAW_MIN_US || hi > RAW_MAX_US || hi - lo < RANGE_MIN_US) return false;
  float a = degAt(i, lo), b = degAt(i, hi);
  limit(i, fminf(a, b), fmaxf(a, b));
  return true;
}

inline bool setHome(uint8_t i, float h) {
  if (h < SERVOS[i].minAngle || h > SERVOS[i].maxAngle) return false;
  SERVOS[i].homeAngle = h;
  return true;
}

inline bool setPark(uint8_t i, float p) {
  if (p < SERVOS[i].minAngle || p > SERVOS[i].maxAngle) return false;
  PARK[i] = p;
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

inline bool setGuard(float v) {
  if (v != 0.0f && v != 1.0f) return false;
  kin::guard = v != 0.0f;
  return true;
}

inline bool remap(uint8_t i, float a, float b) {
  ServoConfig was = SERVOS[i];
  if (!setPulse(i, a, b)) return false;
  auto moved = [&](float deg) {
    return degAt(i, was.minPulseUs + ((float)was.maxPulseUs - was.minPulseUs) * deg / 180.0f);
  };
  ServoConfig& c = SERVOS[i];
  float lo = moved(was.minAngle), hi = moved(was.maxAngle), k = usPerDeg(was.minPulseUs, was.maxPulseUs) / usRate(i);
  c.minAngle = fminf(lo, hi);
  c.maxAngle = fmaxf(lo, hi);
  c.homeAngle = moved(was.homeAngle);
  PARK[i] = moved(PARK[i]);
  c.maxVel *= k;
  c.maxAcc *= k;
  if (i >= CH_SHOULDER && i <= CH_WPITCH) {
    kin::zero[i - CH_SHOULDER] = moved(kin::zero[i - CH_SHOULDER]);
    if (lo > hi) kin::dir[i - CH_SHOULDER] = -kin::dir[i - CH_SHOULDER];
  }
  return true;
}

inline void defaults() {
  for (uint8_t i = 0; i < NUM_SERVOS; i++) { SERVOS[i] = SERVO_DEFAULTS[i]; PARK[i] = parkDefault(i); }
  pca::setOsc(PCA_OSC_HZ);
  const float z[3] = {SHOULDER_ZERO, ELBOW_ZERO, WPITCH_ZERO}, d[3] = {SHOULDER_DIR, ELBOW_DIR, WPITCH_DIR};
  for (uint8_t k = 0; k < 3; k++) { kin::zero[k] = z[k]; kin::dir[k] = d[k]; }
  kin::floorZ = FLOOR_Z_MM;
  kin::guard = FLOOR_GUARD;
  comp::defaults();
  idle::mode = CALM_DEFAULT;
}

inline void capture(Blob& b) {
  b.magic = MAGIC;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    const ServoConfig& c = SERVOS[i];
    b.s[i] = {c.minPulseUs, c.maxPulseUs, (uint16_t)loUs(i), (uint16_t)hiUs(i), (uint16_t)usInt(i, c.homeAngle),
              (uint16_t)usInt(i, PARK[i]), c.maxVel * usRate(i), c.maxAcc * usRate(i)};
  }
  b.osc = pca::oscHz;
  for (uint8_t k = 0; k < 3; k++) { b.zero[k] = kin::zero[k]; b.dir[k] = kin::dir[k]; }
  b.floorZ = kin::floorZ;
}

template <class T> void applyArm(const T& b) {
  setOsc(b.osc);
  for (uint8_t k = 0; k < 3; k++) setKin(k, b.zero[k], b.dir[k]);
  setFloor(b.floorZ);
}

inline void apply(const Blob& b) {
  defaults();
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    const ServoCal& s = b.s[i];
    if (!setPulse(i, s.us0, s.us180)) continue;
    setRangeUs(i, s.lo, s.hi);
    setHome(i, degAt(i, s.home));
    setPark(i, degAt(i, s.park));
    setVel(i, s.vel / usRate(i));
    setAcc(i, s.acc / usRate(i));
  }
  applyArm(b);
}

inline void applyDeg(const DegBlob& b) {
  defaults();
  DegPark k;
  bool park = prefs.isKey("park") && prefs.getBytes("park", &k, sizeof(k)) == sizeof(k) && k.magic == DEG_PARK_MAGIC;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    const DegCal& s = b.s[i];
    setPulse(i, s.us0, s.us180);
    setLimits(i, s.lo, s.hi);
    setHome(i, s.home);
    setVel(i, s.vel);
    setAcc(i, s.acc);
    if (park) setPark(i, k.a[i]);
  }
  applyArm(b);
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
  DegBlob d;
  size_t n = prefs.isKey("cal") ? prefs.getBytesLength("cal") : 0;
  if (n == sizeof(b) && prefs.getBytes("cal", &b, n) == n && b.magic == MAGIC) apply(b);
  else if (n == sizeof(d) && prefs.getBytes("cal", &d, n) == n && d.magic == DEG_MAGIC) applyDeg(d);
  else return false;
  CompBlob c;
  if (prefs.isKey("cmp") && prefs.getBytes("cmp", &c, sizeof(c)) == sizeof(c) && c.magic == COMP_MAGIC) applyComp(c);
  if (prefs.isKey("calm")) idle::setMode(prefs.getUChar("calm", CALM_DEFAULT));
  if (prefs.isKey("guard")) setGuard(prefs.getUChar("guard", FLOOR_GUARD));
  return true;
}

inline bool save() {
  Blob b;
  capture(b);
  CompBlob c;
  captureComp(c);
  bool ok = prefs.putBytes("cal", &b, sizeof(b)) == sizeof(b);
  ok = prefs.putBytes("cmp", &c, sizeof(c)) == sizeof(c) && ok;
  ok = prefs.putUChar("guard", kin::guard) == 1 && ok;
  return prefs.putUChar("calm", idle::mode) == 1 && ok;
}

inline uint8_t loadSpeed() { return prefs.isKey("spd") ? prefs.getUChar("spd", 100) : 100; }
inline void saveSpeed(uint8_t pct) { prefs.putUChar("spd", pct); }
}

namespace store {
constexpr uint32_t PATH_MAGIC = 0x50544832;
constexpr uint32_t DEG_PATH_MAGIC = 0x50544831;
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

inline uint32_t loadPath(void* data, uint32_t maxCount, uint32_t size, uint32_t magic = PATH_MAGIC) {
  if (!fsOk || !LittleFS.exists(PATH_FILE)) return 0;
  File f = LittleFS.open(PATH_FILE, "r");
  if (!f) return 0;
  uint32_t h[2] = {0, 0}, n = 0;
  if (f.read((uint8_t*)h, sizeof(h)) == sizeof(h) && h[0] == magic && h[1] <= maxCount &&
      f.size() == sizeof(h) + h[1] * size && f.read((uint8_t*)data, h[1] * size) == h[1] * size)
    n = h[1];
  f.close();
  return n;
}
}
