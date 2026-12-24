#pragma once
#include <Arduino.h>
#include <map>
#include <memory>
struct File {
  std::shared_ptr<std::vector<uint8_t>> d; size_t at = 0;
  operator bool() const { return (bool)d; }
  size_t write(const uint8_t* p, size_t n) { d->insert(d->end(), p, p + n); return n; }
  size_t read(uint8_t* p, size_t n) { n = std::min(n, d->size() - at); memcpy(p, d->data() + at, n); at += n; return n; }
  size_t size() { return d->size(); }
  void close() {}
};
struct FakeFs {
  std::map<std::string, std::shared_ptr<std::vector<uint8_t>>> f;
  bool begin(bool) { return true; }
  bool exists(const char* p) { return f.count(p); }
  File open(const char* p, const char* m) {
    if (*m == 'w') f[p] = std::make_shared<std::vector<uint8_t>>();
    File r; if (f.count(p)) r.d = f[p]; return r;
  }
};
extern FakeFs LittleFS;
