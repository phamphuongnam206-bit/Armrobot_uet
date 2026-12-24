#pragma once
#include <Arduino.h>
#include "config.h"

namespace ota {
static uint8_t fails = 0;
static bool locked = false;
static uint32_t lockUntil = 0;

inline int auth(const char* pw, uint32_t now, char* msg, size_t n) {
  if (locked && (int32_t)(lockUntil - now) > 0) {
    snprintf(msg, n, "%lu", (unsigned long)((lockUntil - now + 999) / 1000));
    return 423;
  }
  locked = false;
  if (!pw || strcmp(pw, OTA_PASS) != 0) {
    if (++fails >= OTA_MAX_TRIES) {
      fails = 0;
      locked = true;
      lockUntil = now + OTA_LOCK_MS;
      snprintf(msg, n, "%lu", (unsigned long)(OTA_LOCK_MS / 1000));
      return 423;
    }
    snprintf(msg, n, "%u", (unsigned)(OTA_MAX_TRIES - fails));
    return 403;
  }
  fails = 0;
  snprintf(msg, n, "ok");
  return 200;
}

enum Img { IMG_OK, IMG_BAD, IMG_CHIP };

inline Img image(const uint8_t* data, size_t len, uint16_t chip) {
  if (len == 0 || data[0] != 0xE9) return IMG_BAD;
  if (len >= 14 && (uint16_t)(data[12] | data[13] << 8) != chip) return IMG_CHIP;
  return IMG_OK;
}
}
