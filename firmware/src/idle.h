#pragma once
#include <stdint.h>
#include "config.h"

namespace idle {
enum { CALM_OFF = 0, CALM_REST, CALM_THIN };
static uint8_t mode = CALM_DEFAULT;

struct Gate {
  bool live = true;
  uint8_t every = 1;
  uint32_t from = 0;
};

inline bool setMode(float v) {
  if (v != CALM_OFF && v != CALM_REST && v != CALM_THIN) return false;
  mode = (uint8_t)v;
  return true;
}

inline void wake(Gate& g, uint32_t now, uint32_t holdMs) {
  uint32_t left = g.from - now;
  if (left > BASE_SETTLE_MS || left < holdMs) g.from = now + holdMs;
}

inline uint8_t fade(const Gate& g, uint32_t now) {
  uint32_t left = g.from - now, t = now - g.from;
  if (left && left <= BASE_SETTLE_MS) return 1;
  if (t < BASE_HALF_MS) return 2;
  if (t < BASE_HALF_MS + BASE_QUARTER_MS) return 4;
  return 0;
}

inline bool middle(float angle, float lo, float hi) { return angle >= lo + BASE_EDGE_DEG && angle <= hi - BASE_EDGE_DEG; }

inline bool step(Gate& g, uint8_t every, uint32_t now) {
  g.every = every;
  bool live = every && now / PULSE_SLOT_MS % every == 0;
  if (live == g.live) return false;
  g.live = live;
  return true;
}
}
