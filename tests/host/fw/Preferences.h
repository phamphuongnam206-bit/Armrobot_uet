#pragma once
#include <Arduino.h>
#include <map>
struct FakeNvs { std::map<std::string, std::vector<uint8_t>> kv; };
extern FakeNvs nvs;
struct Preferences {
  bool begin(const char*, bool) { return true; }
  bool isKey(const char* k) { return nvs.kv.count(k); }
  size_t getBytes(const char* k, void* d, size_t n) {
    std::vector<uint8_t>& v = nvs.kv[k]; if (v.size() > n) return 0; memcpy(d, v.data(), v.size()); return v.size();
  }
  size_t getBytesLength(const char* k) { return isKey(k) ? nvs.kv[k].size() : 0; }
  size_t putBytes(const char* k, const void* d, size_t n) { const uint8_t* p = (const uint8_t*)d; nvs.kv[k].assign(p, p + n); return n; }
  uint8_t getUChar(const char* k, uint8_t def) { return isKey(k) ? nvs.kv[k][0] : def; }
  size_t putUChar(const char* k, uint8_t v) { nvs.kv[k].assign(1, v); return 1; }
};
