#pragma once
#include <Arduino.h>
#include "config.h"
#include "motion.h"
#include <initializer_list>

namespace kin {
static float zero[3] = {SHOULDER_ZERO, ELBOW_ZERO, WPITCH_ZERO};
static float dir[3] = {SHOULDER_DIR, ELBOW_DIR, WPITCH_DIR};
static float floorZ = FLOOR_Z_MM;
static bool guard = FLOOR_GUARD;

inline float joint(uint8_t k, float servoDeg) { return dir[k] * (servoDeg - zero[k]); }
inline float servo(uint8_t k, float jointDeg) { return zero[k] + jointDeg / dir[k]; }

inline void fk(float s, float e, float w, float& r, float& z, float& phiDeg) {
  float t1 = radians(joint(0, s)), t12 = t1 + radians(joint(1, e)), t123 = t12 + radians(joint(2, w));
  r = L1_UPPER_ARM * cosf(t1) + L2_FOREARM * cosf(t12) + L3_HAND * cosf(t123);
  z = L1_UPPER_ARM * sinf(t1) + L2_FOREARM * sinf(t12) + L3_HAND * sinf(t123);
  phiDeg = degrees(t123);
}

inline float lowZ(float s, float e, float w) {
  float t1 = radians(joint(0, s)), t12 = t1 + radians(joint(1, e)), t123 = t12 + radians(joint(2, w));
  float zw = L0_BASE_HEIGHT + L1_UPPER_ARM * sinf(t1) + L2_FOREARM * sinf(t12);
  return fminf(zw, zw + L3_JAW_TIP * sinf(t123));
}

inline bool poseOk(float s, float e, float w) { return lowZ(s, e, w) >= floorZ - 0.01f; }

inline float lowNow() {
  return lowZ(motion::ax[CH_SHOULDER].pos, motion::ax[CH_ELBOW].pos, motion::ax[CH_WPITCH].pos);
}

inline bool floorOk(const float* to, float dt) {
  float limit = fminf(floorZ, lowNow()) - 0.01f;
  Axis saved[NUM_SERVOS];
  memcpy(saved, motion::ax, sizeof(saved));
  motion::plan(to);
  bool ok = true, moving = true;
  const uint8_t look = dt < 0.01f ? 4 : 1;
  for (uint16_t k = 1; k <= FLOOR_SIM_TICKS && ok && moving; k++) {
    moving = false;
    for (uint8_t i : {CH_SHOULDER, CH_ELBOW, CH_WPITCH}) moving |= motion::step(i, to[i], dt);
    if (!moving || k % look == 0) ok = lowNow() >= limit;
  }
  memcpy(motion::ax, saved, sizeof(saved));
  return ok;
}

enum { IK_OK = 0, IK_BAD, IK_REACH, IK_LIMIT, IK_FLOOR };

inline bool finite(std::initializer_list<float> v) {
  for (float x : v)
    if (!isfinite(x)) return false;
  return true;
}

inline bool fit(uint8_t ch, float& a) {
  const ServoConfig& c = SERVOS[ch];
  if (a < c.minAngle - 0.5f || a > c.maxAngle + 0.5f) return false;
  a = constrain(a, c.minAngle, c.maxAngle);
  return true;
}

inline uint8_t planar(const float* from, float r, float z, float phiDeg, float* out) {
  if (!finite({r, z, phiDeg})) return IK_BAD;
  float phi = radians(phiDeg);
  float wr = r - L3_HAND * cosf(phi), wz = z - L3_HAND * sinf(phi);
  float c2 = (wr * wr + wz * wz - L1_UPPER_ARM * L1_UPPER_ARM - L2_FOREARM * L2_FOREARM) /
             (2 * L1_UPPER_ARM * L2_FOREARM);
  if (c2 < -1.0f || c2 > 1.0f) return IK_REACH;

  float curT2 = joint(1, from[CH_ELBOW]);
  float best[NUM_SERVOS]; bool found = false; float bestCost = 1e9f;
  for (int sign : {1, -1}) {
    float t2 = sign * acosf(c2);
    float t1 = atan2f(wz, wr) - atan2f(L2_FOREARM * sinf(t2), L1_UPPER_ARM + L2_FOREARM * cosf(t2));
    float t3 = phi - t1 - t2;
    float cand[NUM_SERVOS];
    memcpy(cand, from, sizeof(cand));
    cand[CH_SHOULDER] = servo(0, degrees(t1));
    cand[CH_ELBOW]    = servo(1, degrees(t2));
    cand[CH_WPITCH]   = servo(2, degrees(t3));
    bool ok = true;
    for (uint8_t ch : {CH_SHOULDER, CH_ELBOW, CH_WPITCH}) ok &= fit(ch, cand[ch]);
    if (!ok) continue;
    float cost = fabsf(degrees(t2) - curT2);
    if (cost < bestCost) { bestCost = cost; memcpy(best, cand, sizeof(best)); found = true; }
  }
  if (!found) return IK_LIMIT;
  memcpy(out, best, sizeof(best));
  return IK_OK;
}

inline bool ikSolve(const float* from, float dr, float dz, float* out) {
  if (!finite({dr, dz})) return false;
  float r, z, phiDeg;
  fk(from[CH_SHOULDER], from[CH_ELBOW], from[CH_WPITCH], r, z, phiDeg);
  return planar(from, r + dr, z + dz, phiDeg, out) == IK_OK;
}

struct Goal {
  float x, y, z, pitch, roll;
  bool autoPitch, hasRoll;
};

inline bool parseGoal(const char* s, Goal& g) {
  float v[5];
  int n = 0;
  g.autoPitch = true; g.hasRoll = false; g.pitch = GO_PITCH; g.roll = 0.0f;
  while (true) {
    while (*s == ' ') s++;
    if (!*s) break;
    if (n == 5) return false;
    if (n == 3 && *s == 'a' && (s[1] == ' ' || !s[1])) { s++; n++; continue; }
    char* end;
    v[n] = strtof(s, &end);
    if (end == s || (*end && *end != ' ')) return false;
    if (n == 3) g.autoPitch = false;
    s = end; n++;
  }
  if (n < 3) return false;
  g.x = v[0]; g.y = v[1]; g.z = v[2];
  if (!g.autoPitch) g.pitch = v[3];
  if (n == 5) { g.hasRoll = true; g.roll = v[4]; }
  return true;
}

inline uint8_t place(const float* from, float r, float z, float pitch, float* out) {
  float t[NUM_SERVOS];
  uint8_t e = planar(from, r, z, pitch, t);
  if (e != IK_OK) return e;
  if (guard && !poseOk(t[CH_SHOULDER], t[CH_ELBOW], t[CH_WPITCH])) return IK_FLOOR;
  memcpy(out, t, sizeof(t));
  return IK_OK;
}

inline uint8_t goSolve(const float* from, const Goal& g, float* out, float& pitch) {
  if (!finite({g.x, g.y, g.z, g.autoPitch ? 0.0f : g.pitch, g.hasRoll ? g.roll : 0.0f})) return IK_BAD;
  float cand[NUM_SERVOS];
  memcpy(cand, from, sizeof(cand));
  float r = hypotf(g.x, g.y);
  if (r > 1e-3f) {
    float b = BASE_ZERO + BASE_DIR * degrees(atan2f(g.y, g.x));
    if (!fit(CH_BASE, b)) return IK_LIMIT;
    cand[CH_BASE] = b;
  }
  if (g.hasRoll) {
    float w = WROLL_ZERO + WROLL_DIR * g.roll;
    if (!fit(CH_WROLL, w)) return IK_LIMIT;
    cand[CH_WROLL] = w;
  }
  float z = g.z - L0_BASE_HEIGHT;
  if (!g.autoPitch) {
    uint8_t e = place(cand, r, z, g.pitch, out);
    if (e == IK_OK) pitch = g.pitch;
    return e;
  }
  uint8_t worst = IK_REACH;
  for (int d = 0; d <= (int)(GO_PITCH_MAX - GO_PITCH_MIN); d++)
    for (int s : {1, -1}) {
      float p = GO_PITCH + s * d;
      if ((d == 0 && s < 0) || p < GO_PITCH_MIN || p > GO_PITCH_MAX) continue;
      uint8_t e = place(cand, r, z, p, out);
      if (e == IK_OK) { pitch = p; return IK_OK; }
      if (e > worst) worst = e;
    }
  return worst;
}

inline float ikOverspeed(const float* from, const float* to) {
  float r = 0.0f;
  for (uint8_t ch : {CH_SHOULDER, CH_ELBOW, CH_WPITCH})
    r = fmaxf(r, fabsf(to[ch] - from[ch]) / (SERVOS[ch].maxVel * JOG_TICK_MS / 1000.0f));
  return r;
}

inline bool ikStep(float* t, float dr, float dz, bool jog) {
  float c[NUM_SERVOS];
  for (float k : {1.0f, 0.5f, 0.25f}) {
    if (!ikSolve(t, dr * k, dz * k, c)) continue;
    float o = jog ? ikOverspeed(t, c) : 0.0f;
    if (o > 1.0f) ikSolve(t, dr * k / o, dz * k / o, c);
    memcpy(t, c, sizeof(c));
    return true;
  }
  return false;
}
}
