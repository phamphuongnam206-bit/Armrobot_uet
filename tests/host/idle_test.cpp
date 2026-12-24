#include "comp.h"
#include "idle.h"
TwoWire Wire;
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
uint16_t ticksOf(int ch) { return (Wire.dev.reg[6 + 4 * ch + 2] | (Wire.dev.reg[6 + 4 * ch + 3] << 8)) & 0x0FFF; }
bool fullOff(int ch) { return Wire.dev.reg[6 + 4 * ch + 3] & 0x10; }
void resetEsp() { pca::ok = false; pca::periodUs = 20000; pca::fails = 0; Wire.dev.chWrites.clear(); Wire.dev.sleeps = 0; }
int main() {
  printf("1) Nha dan: %u ms nua so xung, %u ms mot phan tu, roi tat\n", BASE_HALF_MS, BASE_QUARTER_MS);
  idle::Gate g;
  uint32_t t0 = 1000000;
  idle::wake(g, t0, 0);
  CHECK(idle::fade(g, t0) == 2 && idle::fade(g, t0 + BASE_HALF_MS - 1) == 2, "vua dung thi cap nua so xung");
  CHECK(idle::fade(g, t0 + BASE_HALF_MS) == 4 && idle::fade(g, t0 + BASE_HALF_MS + BASE_QUARTER_MS - 1) == 4, "sau do mot phan tu");
  CHECK(idle::fade(g, t0 + BASE_HALF_MS + BASE_QUARTER_MS) == 0 && idle::fade(g, t0 + 3600000) == 0, "cuoi cung tat han");
  idle::wake(g, t0 + 5000, 800);
  CHECK(idle::fade(g, t0 + 5000) == 1 && idle::fade(g, t0 + 5799) == 1 && idle::fade(g, t0 + 5800) == 2, "co the giu du luc 800 ms roi moi nha");
  idle::wake(g, t0 + 5100, 0);
  CHECK(idle::fade(g, t0 + 5700) == 1, "lenh sau khong duoc rut ngan thoi gian giu du luc");
  idle::Gate w; w.from = 0xFFFF0000u;
  idle::wake(w, 0xFFFFFF00u, 0);
  CHECK(idle::fade(w, 0xFFFFFF10u) == 2 && idle::fade(w, 0x00000100u) == 4 && idle::fade(w, 0x00001000u) == 0, "dong ho millis quay vong van dung");
  idle::wake(w, 0x00001000u, 800);
  CHECK(idle::fade(w, 0x00001000u) == 1, "wake sau khi quay vong");
  for (uint32_t day = 1; day <= 49; day += 4) {
    idle::Gate y; uint32_t t = day * 86400000u;
    CHECK(idle::fade(y, t) == 0, "dung yen %u ngay van phai nha", day);
    idle::wake(y, t, 800); CHECK(idle::fade(y, t) == 1 && idle::fade(y, t + 800) == 2, "ngay thu %u danh thuc sai", day);
  }

  printf("1b) Cua xung: day du / mot nua / mot phan tu / tat\n");
  for (int every : {1, 2, 4, 0}) {
    idle::Gate k; int on = 0, flips = 0;
    const int T = PULSE_SLOT_MS * 400;
    for (int ms = 0; ms < T; ms++) { flips += idle::step(k, every, ms); on += k.live; }
    printf("   1/%d: co xung %.0f%% thoi gian, doi trang thai %d lan\n", every, 100.0 * on / T, flips);
    CHECK(on == (every ? T / every : 0), "ti le xung sai: %d", on);
    CHECK(every != 1 || !flips, "du luc thi khong duoc tat bat");
  }
  CHECK(idle::middle(90, 10, 180) && idle::middle(30, 10, 180) && idle::middle(160, 10, 180), "vung giua 30-160");
  CHECK(!idle::middle(29, 10, 180) && !idle::middle(161, 10, 180), "gan min/max khong nha");
  CHECK(idle::setMode(0) && idle::setMode(2) && idle::setMode(1) && idle::mode == 1, "chon muc");
  CHECK(!idle::setMode(3) && !idle::setMode(-1) && !idle::setMode(0.5f) && !idle::setMode(NAN) && idle::mode == 1, "muc sai phai tu choi");

  printf("2) Nha xung van giu gia tri trong thanh ghi\n");
  Wire.dev.powerOn(); resetEsp();
  pca::begin(); float cur[NUM_SERVOS]; comp::servoStartup(cur);
  int ch = SERVOS[CH_BASE].pcaCh;
  float us = angleToUs(CH_BASE, comp::out(CH_BASE, 150));
  pca::pulseUs(ch, us);
  uint16_t before = ticksOf(ch);
  pca::pulseUs(ch, us, false);
  float a = -1; bool rested = false;
  CHECK(fullOff(ch), "nha xung thi kenh phai tat (servo nghi)");
  CHECK(ticksOf(ch) == before, "nha xung phai giu gia tri xung (%u -> %u)", before, ticksOf(ch));
  CHECK(!servoRead(CH_BASE, a), "doc kieu cu (khong hoi trang thai nghi) van coi la khong giu");
  CHECK(servoRead(CH_BASE, a, &rested) && rested, "doc kieu moi phai thay de dang nghi");
  printf("   de nghi o goc %.1f (dat 150)\n", a);
  CHECK(fabsf(a - comp::out(CH_BASE, 150)) < 0.5f, "goc doc lai sai");

  printf("3) ESP32 khoi dong lai khi de dang nghi: cap xung dung cho cu, khong giat ve park\n");
  resetEsp(); pca::begin();
  uint8_t warm = comp::servoStartup(cur);
  printf("   goc de sau khoi dong %.1f, xung %u tick (truoc %u), kenh %s\n", cur[CH_BASE], ticksOf(ch), before,
         fullOff(ch) ? "TAT" : "dang cap xung");
  CHECK(!fullOff(ch), "khoi dong lai phai cap xung lai cho de");
  CHECK(abs((int)ticksOf(ch) - (int)before) <= 1, "xung sau khoi dong phai bang xung cu (%u vs %u)", ticksOf(ch), before);
  CHECK(fabsf(cur[CH_BASE] - 150) < 3.0f && fabsf(cur[CH_BASE] - PARK[CH_BASE]) > 10.0f, "de khong duoc nhay ve park");
  CHECK(warm == 6, "phai coi 6 servo la dang giu (nhan %d)", warm);
  bool written = false; for (int c : Wire.dev.chWrites) written |= c == ch;
  CHECK(written, "phai ghi lai kenh de");

  printf("3b) Khong ghi lai xung khi gia tri khong doi, ghi loi thi phai ghi lai\n");
  pca::pulseUs(ch, 1500); Wire.dev.chWrites.clear();
  for (int k = 0; k < 10; k++) pca::pulseUs(ch, 1500);
  CHECK(Wire.dev.chWrites.empty(), "xung khong doi ma van ghi %zu lan", Wire.dev.chWrites.size());
  pca::pulseUs(ch, 1500, false); pca::pulseUs(ch, 1500, true);
  CHECK(Wire.dev.chWrites.size() == 2 && !fullOff(ch), "tat / bat phai ghi moi lan");
  Wire.dev.present = false; pca::pulseUs(ch, 1600); Wire.dev.present = true;
  pca::pulseUs(ch, 1500);
  CHECK(Wire.dev.chWrites.size() == 3, "sau lan ghi loi phai ghi lai du gia tri trung cu");
  Wire.dev.reg[6 + 4 * ch + 2] = 1; pca::begin(); pca::pulseUs(ch, 1500);
  CHECK(ticksOf(ch) == (uint16_t)lroundf(1500 * 4096 / pca::periodUs), "begin() phai quen gia tri da ghi");

  printf("4) Kenh tat kieu cu (dung khan cap) van ve park nhu truoc\n");
  pca::off(ch);
  resetEsp(); pca::begin(); comp::servoStartup(cur);
  CHECK(cur[CH_BASE] == PARK[CH_BASE], "kenh tat het thi ve park (dang %.1f)", cur[CH_BASE]);

  printf("\nKET QUA: %s\n", fail ? (std::to_string(fail) + " LOI").c_str() : "TAT CA DAT");
  return fail ? 1 : 0;
}
