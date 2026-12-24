#pragma once
#include <vector>
#include <string>
#include <functional>
#include <cstring>
#include <cstdint>
struct FakePCA {
  uint8_t reg[256]; uint8_t ptr = 0, addr = 0x40; bool present = true;
  int sleeps = 0, blockedPrescale = 0; std::vector<int> chWrites;
  void powerOn() { memset(reg, 0, sizeof reg); reg[0] = 0x11; reg[1] = 0x04; reg[0xFE] = 0x1E;
    for (int c = 0; c < 16; c++) reg[6 + 4 * c + 3] = 0x10; ptr = 0; }
  void step() { if (reg[0] & 0x20) ptr++; }
  void put(uint8_t v) {
    if (ptr == 0xFE) { if (reg[0] & 0x10) reg[0xFE] = v; else blockedPrescale++; }
    else if (ptr == 0) { if (v & 0x10) sleeps++; reg[0] = v & 0x7F; }
    else { reg[ptr] = v; if (ptr >= 6 && ptr <= 0x45 && (ptr - 6) % 4 == 3) chWrites.push_back((ptr - 6) / 4); }
    step();
  }
};
class TwoWire {
 public:
  FakePCA dev; uint8_t txa = 0; std::vector<uint8_t> tx, rx; size_t ri = 0;
  std::function<void(size_t)> onBus;
  bool begin(int, int, uint32_t = 0) { return true; }
  void beginTransmission(uint8_t a) { txa = a; tx.clear(); }
  void beginTransmission(int a) { beginTransmission((uint8_t)a); }
  size_t write(uint8_t b) { tx.push_back(b); return 1; }
  uint8_t endTransmission(bool = true) {
    if (onBus) onBus(tx.size() + 1);
    if (!dev.present || txa != dev.addr) return 2;
    if (tx.empty()) return 0;
    dev.ptr = tx[0]; for (size_t i = 1; i < tx.size(); i++) dev.put(tx[i]);
    return 0;
  }
  uint8_t requestFrom(uint8_t a, uint8_t n) {
    if (!dev.present || a != dev.addr) return 0;
    rx.clear(); ri = 0; for (int i = 0; i < n; i++) { rx.push_back(dev.reg[dev.ptr]); dev.step(); }
    return n;
  }
  int read() { return ri < rx.size() ? rx[ri++] : -1; }
};
extern TwoWire Wire;
