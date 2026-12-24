#pragma once
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <functional>
#include <initializer_list>
#include <string>
#include <vector>
#define radians(deg) ((deg) * 0.017453292519943295769236907684886)
#define degrees(rad) ((rad) * 57.295779513082320876798154814105)
#define constrain(amt, low, high) ((amt) < (low) ? (low) : ((amt) > (high) ? (high) : (amt)))
#define PROGMEM
#define F(x) x
#define strlen_P strlen
#define CONFIG_IDF_TARGET_ESP32S3 1
#define CONFIG_IDF_FIRMWARE_CHIP_ID 9
using std::min;
using std::max;

namespace sim {
extern uint64_t us;
void run(uint64_t dt);
}
inline uint32_t millis() { return (uint32_t)(sim::us / 1000); }
inline uint32_t micros() { return (uint32_t)sim::us; }
inline void delay(uint32_t ms) { sim::run((uint64_t)ms * 1000); }

class String {
  std::string s;
  static std::string fl(double v, unsigned d) { char b[48]; snprintf(b, sizeof b, "%.*f", (int)d, v); return b; }
 public:
  String() {}
  String(const char* c) : s(c ? c : "") {}
  String(const std::string& c) : s(c) {}
  explicit String(char c) : s(1, c) {}
  explicit String(unsigned char v) : s(std::to_string((unsigned)v)) {}
  explicit String(int v) : s(std::to_string(v)) {}
  explicit String(unsigned v) : s(std::to_string(v)) {}
  explicit String(long v) : s(std::to_string(v)) {}
  explicit String(unsigned long v) : s(std::to_string(v)) {}
  explicit String(float v, unsigned d = 2) : s(fl(v, d)) {}
  explicit String(double v, unsigned d = 2) : s(fl(v, d)) {}
  const char* c_str() const { return s.c_str(); }
  unsigned length() const { return (unsigned)s.size(); }
  bool isEmpty() const { return s.empty(); }
  bool reserve(unsigned n) { s.reserve(n); return true; }
  char operator[](unsigned i) const { return i < s.size() ? s[i] : 0; }
  bool startsWith(const char* p) const { return s.compare(0, strlen(p), p) == 0; }
  void trim() {
    size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
    s = a == std::string::npos ? "" : s.substr(a, b - a + 1);
  }
  void replace(const char* a, const char* b) {
    for (size_t p = 0; (p = s.find(a, p)) != std::string::npos; p += strlen(b)) s.replace(p, strlen(a), b);
  }
  template <class T> String& operator+=(const T& v) { s += String(v).s; return *this; }
  String& operator+=(const char* v) { s += v; return *this; }
  bool operator==(const char* o) const { return s == o; }
  bool operator==(const String& o) const { return s == o.s; }
  bool operator!=(const char* o) const { return s != o; }
  friend String operator+(String a, const String& b) { a.s += b.s; return a; }
  friend String operator+(String a, const char* b) { a.s += b; return a; }
  friend String operator+(const char* a, const String& b) { return String(std::string(a) + b.s); }
  friend String operator+(String a, int b) { a += b; return a; }
  friend String operator+(String a, unsigned b) { a += b; return a; }
  friend String operator+(String a, unsigned long b) { a += b; return a; }
};

struct FakeSerial {
  std::string out;
  std::deque<char> in;
  void begin(unsigned long) {}
  void print(const char* c) { out += c; }
  void println(const char* c) { out += c; out += "\n"; }
  void println(const String& c) { println(c.c_str()); }
  void printf(const char* f, ...) {
    char b[1024]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); out += b;
  }
  int available() { return (int)in.size(); }
  int read() { if (in.empty()) return -1; char c = in.front(); in.pop_front(); return (unsigned char)c; }
};
extern FakeSerial Serial;

struct FakeEsp {
  bool restarted = false;
  const char* getChipModel() { return "GIA"; }
  int getChipCores() { return 2; }
  uint32_t getSketchSize() { return 950000; }
  uint32_t getFreeSketchSpace() { return 6553600; }
  void restart() { restarted = true; }
};
extern FakeEsp ESP;

struct IPAddress {
  uint32_t a;
  IPAddress(uint32_t v = 0) : a(v) {}
  String toString() const {
    char b[24]; snprintf(b, sizeof b, "%u.%u.%u.%u", a & 255, a >> 8 & 255, a >> 16 & 255, a >> 24); return String(b);
  }
};

struct FakeQueue { size_t size, cap; std::deque<std::vector<uint8_t>> q; };
typedef FakeQueue* QueueHandle_t;
enum { pdFALSE = 0, pdTRUE = 1 };
inline QueueHandle_t xQueueCreate(size_t n, size_t size) { return new FakeQueue{size, n, {}}; }
inline int xQueueSend(QueueHandle_t q, const void* d, int) {
  if (q->q.size() >= q->cap) return pdFALSE;
  const uint8_t* p = (const uint8_t*)d; q->q.emplace_back(p, p + q->size); return pdTRUE;
}
inline int xQueueReceive(QueueHandle_t q, void* d, int) {
  if (q->q.empty()) return pdFALSE;
  memcpy(d, q->q.front().data(), q->size); q->q.pop_front(); return pdTRUE;
}
typedef int esp_err_t;
enum { ESP_OK = 0 };
