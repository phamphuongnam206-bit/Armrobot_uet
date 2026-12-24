#pragma once
#include <Arduino.h>
#include "config.h"

struct Axis {
  float pos;
  float vel;
  float vLim;
  float aLim;
};

namespace motion {
static Axis ax[NUM_SERVOS];
static float scale = 1.0f;
static float hist[NUM_SERVOS][SMOOTH_TICKS];
static uint8_t head[NUM_SERVOS];
static uint8_t left[NUM_SERVOS];

inline float vmax(uint8_t i) { return SERVOS[i].maxVel * scale; }
inline float amax(uint8_t i) { return SERVOS[i].maxAcc * scale; }

inline float trapTime(float d, float v, float a) {
  if (d <= 0.0f) return 0.0f;
  return d <= v * v / a ? 2.0f * sqrtf(d / a) : d / v + v / a;
}

inline float brakeVel(float d, float a, float dt) {
  float k = a * dt;
  return k * (sqrtf(0.25f + 2.0f * d / (k * dt)) - 0.5f);
}

inline void release(uint8_t i) {
  ax[i].vLim = vmax(i);
  ax[i].aLim = amax(i);
}

inline void reset(uint8_t i, float pos) {
  ax[i].pos = pos;
  ax[i].vel = 0.0f;
  left[i] = 0;
  for (float& h : hist[i]) h = pos;
  release(i);
}

inline void plan(const float* target) {
  float t[NUM_SERVOS], T = 0.0f;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    t[i] = trapTime(fabsf(target[i] - ax[i].pos), vmax(i), amax(i));
    if (t[i] > T) T = t[i];
  }
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    float s = t[i] > 0.0f ? T / t[i] : 1.0f;
    ax[i].vLim = vmax(i) / s;
    ax[i].aLim = amax(i) / (s * s);
  }
}

inline bool step(uint8_t i, float target, float dt) {
  Axis& a = ax[i];
  float d = target - a.pos;
  if (d == 0.0f && a.vel == 0.0f) return false;
  float vDes = copysignf(fminf(a.vLim, brakeVel(fabsf(d), a.aLim, dt)), d);
  bool braking = vDes * a.vel < 0.0f || fabsf(vDes) < fabsf(a.vel);
  float dvMax = (braking ? SERVOS[i].maxAcc : a.aLim) * dt;
  a.vel += constrain(vDes - a.vel, -dvMax, dvMax);
  float s = a.vel * dt;
  if (s * d >= 0.0f && fabsf(s) >= fabsf(d) && fabsf(a.vel) <= 2.0f * SERVOS[i].maxAcc * dt) {
    a.pos = target;
    a.vel = 0.0f;
  } else {
    a.pos += s;
  }
  float lo = SERVOS[i].minAngle, hi = SERVOS[i].maxAngle;
  if ((a.pos < lo && a.vel < 0.0f) || (a.pos > hi && a.vel > 0.0f)) {
    a.pos = constrain(a.pos, lo, hi);
    a.vel = 0.0f;
  }
  return true;
}

inline bool advance(uint8_t i, float target, float dt) {
  bool moved = step(i, target, dt);
  if (!moved && !left[i]) return false;
  hist[i][head[i]] = ax[i].pos;
  head[i] = (head[i] + 1) % SMOOTH_TICKS;
  left[i] = moved ? SMOOTH_TICKS - 1 : left[i] - 1;
  return true;
}

inline float out(uint8_t i) {
  if (!left[i]) return ax[i].pos;
  float s = 0.0f;
  for (float h : hist[i]) s += h;
  return s / SMOOTH_TICKS;
}

inline float trend(uint8_t i) { return left[i] ? ax[i].pos - hist[i][head[i]] : 0.0f; }

inline float stopPoint(uint8_t i, float dt) {
  const Axis& a = ax[i];
  float v = fabsf(a.vel);
  float p = a.pos + copysignf(v * v / (2.0f * SERVOS[i].maxAcc) + v * dt / 2.0f, a.vel);
  float t = a.vel > 0.0f ? ceilf(p) : a.vel < 0.0f ? floorf(p) : p;
  return constrain(t, SERVOS[i].minAngle, SERVOS[i].maxAngle);
}

inline bool settled(uint8_t i, float target) { return ax[i].pos == target && ax[i].vel == 0.0f && !left[i]; }

inline int angle(uint8_t i) { return (int)lroundf(out(i)); }
}
