#pragma once
#include <Arduino.h>
#include "config.h"
#include "pca9685.h"
#include "kinematics.h"

namespace comp {
constexpr float SAG_MAX = 25.0f, LIN_MAX = 15.0f, GAP_MAX = 6.0f, RATE_DEG_S = 60.0f;
static bool on = true;
static float sag[3] = {0.0f, 0.0f, 0.0f};
static float lin[NUM_SERVOS][2] = {};
static float gap[NUM_SERVOS] = {};
static float off[NUM_SERVOS] = {};
static int8_t side[NUM_SERVOS] = {};

inline void moments(float c1, float c2, float c3, float* m) {
  m[2] = MASS_HAND_G * HAND_COM_MM * c3;
  m[1] = (MASS_FOREARM_G * 0.5f + MASS_WRIST_G + MASS_HAND_G) * L2_FOREARM * c2 + m[2];
  m[0] = (MASS_UPPER_ARM_G * 0.5f + MASS_ELBOW_G + MASS_FOREARM_G + MASS_WRIST_G + MASS_HAND_G) * L1_UPPER_ARM * c1 + m[1];
}

inline void gravity(const float* q, float* g) {
  float a1 = radians(kin::joint(0, q[CH_SHOULDER]));
  float a2 = a1 + radians(kin::joint(1, q[CH_ELBOW]));
  float a3 = a2 + radians(kin::joint(2, q[CH_WPITCH]));
  float m[3], ref[3];
  moments(cosf(a1), cosf(a2), cosf(a3), m);
  moments(1.0f, 1.0f, 1.0f, ref);
  for (uint8_t k = 0; k < 3; k++) g[k] = ref[k] > 0.0f ? m[k] / ref[k] : 0.0f;
}

inline float linAt(uint8_t i, float a) {
  bool low = a < 90.0f;
  float d = fabsf(a - (low ? 45.0f : 135.0f));
  return lin[i][low ? 0 : 1] * fmaxf(0.0f, 1.0f - d / 45.0f);
}

inline float target(uint8_t i, const float* q, const float* g) {
  if (!on) return 0.0f;
  float t = linAt(i, q[i]) + side[i] * gap[i] * 0.5f;
  if (i >= CH_SHOULDER && i <= CH_WPITCH) {
    uint8_t k = i - CH_SHOULDER;
    t += sag[k] * g[k] / kin::dir[k];
  }
  return t;
}

inline float out(uint8_t i, float pos) {
  return constrain(pos + off[i], SERVOS[i].minAngle, SERVOS[i].maxAngle);
}

inline void update(const float* q, const float* vel, float dt, bool* changed) {
  float g[3];
  gravity(q, g);
  float lim = RATE_DEG_S * dt;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    if (vel[i] > 0.0f) side[i] = 1;
    else if (vel[i] < 0.0f) side[i] = -1;
    float d = target(i, q, g) - off[i];
    changed[i] = fabsf(d) > 1e-4f;
    if (changed[i]) off[i] += constrain(d, -lim, lim);
  }
}

inline void init(const float* q) {
  float g[3];
  gravity(q, g);
  for (uint8_t i = 0; i < NUM_SERVOS; i++) off[i] = target(i, q, g);
}

inline uint8_t servoStartup(float* q) {
  float raw[NUM_SERVOS];
  bool held[NUM_SERVOS], rested[NUM_SERVOS];
  uint8_t warm = 0;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    side[i] = 0;
    held[i] = servoRead(i, raw[i], &rested[i]);
    q[i] = held[i] ? raw[i] : PARK[i];
    warm += held[i];
  }
  for (uint8_t it = 0; it < 8; it++) {
    float g[3];
    gravity(q, g);
    for (uint8_t i = 0; i < NUM_SERVOS; i++)
      if (held[i]) q[i] = raw[i] - target(i, q, g);
  }
  init(q);
  for (uint8_t k = 0; k < NUM_SERVOS && pca::ok; k++) {
    uint8_t i = ATTACH_ORDER[k];
    if (held[i] && !rested[i]) continue;
    servoWrite(i, out(i, q[i]));
    delay(ATTACH_DELAY_MS);
  }
  return warm;
}

inline bool setOn(float v) {
  if (v != 0.0f && v != 1.0f) return false;
  on = v != 0.0f;
  return true;
}

inline bool setSag(int k, float v) {
  if (k < 0 || k > 2 || !(fabsf(v) <= SAG_MAX)) return false;
  sag[k] = v;
  return true;
}

inline bool setLin(uint8_t i, float a, float b) {
  if (!(fabsf(a) <= LIN_MAX) || !(fabsf(b) <= LIN_MAX)) return false;
  lin[i][0] = a;
  lin[i][1] = b;
  return true;
}

inline bool setGap(uint8_t i, float v) {
  if (!(v >= 0.0f && v <= GAP_MAX)) return false;
  gap[i] = v;
  return true;
}

inline void defaults() {
  on = true;
  for (uint8_t k = 0; k < 3; k++) sag[k] = 0.0f;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) { lin[i][0] = lin[i][1] = 0.0f; gap[i] = 0.0f; }
}
}
