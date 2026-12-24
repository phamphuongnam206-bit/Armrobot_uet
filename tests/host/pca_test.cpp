#include "comp.h"
TwoWire Wire;
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
uint16_t offTicks(int ch) { return Wire.dev.reg[6 + 4 * ch + 2] | (Wire.dev.reg[6 + 4 * ch + 3] << 8); }
bool fullOff(int ch) { return Wire.dev.reg[6 + 4 * ch + 3] & 0x10; }
void resetEsp() { pca::ok = false; pca::periodUs = 20000; pca::fails = 0; Wire.dev.chWrites.clear(); Wire.dev.sleeps = 0; }
int main() {
  printf("1) Bat nguon lan dau (cold boot)\n");
  Wire.dev.powerOn(); resetEsp();
  bool ok = pca::begin(); float cur[NUM_SERVOS]; uint8_t warm = comp::servoStartup(cur);
  CHECK(ok, "begin() phai thanh cong");
  CHECK(Wire.dev.reg[0xFE] == 121, "prescale = %d (can 121)", Wire.dev.reg[0xFE]);
  CHECK((Wire.dev.reg[0] & 0x20) && !(Wire.dev.reg[0] & 0x10), "MODE1 = 0x%02X (can AI, khong ngu)", Wire.dev.reg[0]);
  CHECK(Wire.dev.blockedPrescale == 0, "ghi PRESCALE khi chip khong ngu");
  CHECK(warm == 0, "cold boot khong co servo dang giu");
  printf("   period = %.1f us (~%.2f Hz)\n", pca::periodUs, 1e6 / pca::periodUs);
  for (int i = 0; i < NUM_SERVOS; i++) {
    int ch = SERVOS[i].pcaCh; long expect = lroundf(angleToUs(i, PARK[i]) * 4096.0f / pca::periodUs);
    printf("   servo %d %-12s CH%d: off=%u tick (~%.0f us)%s\n", i, SERVOS[i].name, ch, offTicks(ch), offTicks(ch) * pca::periodUs / 4096, fullOff(ch) ? " FULL-OFF!" : "");
    CHECK(!fullOff(ch) && offTicks(ch) == expect, "servo %d CH%d sai xung", i, ch);
    CHECK(cur[i] == PARK[i], "goc hien tai servo %d", i);
  }
  for (int ch = 6; ch < 16; ch++) CHECK(fullOff(ch), "kenh %d khong dung phai tat", ch);
  std::string order; for (int c : Wire.dev.chWrites) order += std::to_string(c) + " ";
  printf("   thu tu bat kenh: %s(can 5 4 3 2 1 0)\n", order.c_str());
  CHECK(order == "5 4 3 2 1 0 ", "thu tu bat servo");
  int chans[6] = {0}; for (int i = 0; i < NUM_SERVOS; i++) chans[SERVOS[i].pcaCh]++;
  for (int c = 0; c < 6; c++) CHECK(chans[c] == 1, "CH%d dung %d lan (moi servo 1 kenh rieng)", c, chans[c]);

  printf("2) Dieu khien ca 6 servo\n");
  int pose[NUM_SERVOS] = {30, 60, 45, 100, 10, 60};
  for (int i = 0; i < NUM_SERVOS; i++) servoWrite(i, pose[i]);
  for (int i = 0; i < NUM_SERVOS; i++) { float a; CHECK(servoRead(i, a) && fabsf(a - pose[i]) <= 1, "doc lai servo %d = %.1f (can %d)", i, a, pose[i]); }

  printf("3) ESP32 reset khi servo van co dien (warm reset)\n");
  resetEsp();
  ok = pca::begin(); warm = comp::servoStartup(cur);
  CHECK(ok, "begin() sau reset");
  CHECK(Wire.dev.sleeps == 0, "khong duoc cho PCA ngu (servo se tha long)");
  CHECK(Wire.dev.chWrites.empty(), "khong duoc ghi de kenh nao luc reset (co %zu lan)", Wire.dev.chWrites.size());
  CHECK(warm == 6, "phai nhan ra 6 servo dang giu goc (nhan %d)", warm);
  for (int i = 0; i < NUM_SERVOS; i++) CHECK(fabsf(cur[i] - pose[i]) <= 1, "servo %d: doc %.1f, that %d", i, cur[i], pose[i]);
  printf("   doc lai: %.1f %.1f %.1f %.1f %.1f %.1f\n", cur[0], cur[1], cur[2], cur[3], cur[4], cur[5]);

  printf("3b) Warm reset khi servo dang nam ngoai gioi han moi (vua doi hieu chinh)\n");
  servoWrite(2, SERVOS[2].maxAngle + 16);
  resetEsp(); pca::begin(); warm = comp::servoStartup(cur);
  printf("   khuyu that %.1f do, gioi han %.0f..%.0f\n", cur[2], SERVOS[2].minAngle, SERVOS[2].maxAngle);
  CHECK(Wire.dev.chWrites.empty(), "khong duoc ghi de kenh nao luc reset");
  CHECK(fabsf(cur[2] - (SERVOS[2].maxAngle + 16)) <= 1, "phai bao dung goc that %.1f, khong ep ve gioi han", cur[2]);

  printf("4) Dung khan cap roi reset\n");
  for (int i = 0; i < NUM_SERVOS; i++) pca::off(SERVOS[i].pcaCh);
  for (int i = 0; i < NUM_SERVOS; i++) CHECK(fullOff(SERVOS[i].pcaCh), "estop servo %d chua tha", i);
  resetEsp(); pca::begin(); warm = comp::servoStartup(cur);
  CHECK(warm == 0, "servo da tha -> phai ve park tung con");
  for (int i = 0; i < NUM_SERVOS; i++) CHECK(!fullOff(SERVOS[i].pcaCh) && cur[i] == PARK[i], "servo %d ve park", i);

  printf("5) Rut day I2C khi dang chay, roi cam lai\n");
  Wire.dev.present = false;
  for (int k = 0; k < 3; k++) servoWrite(0, 100 + k);
  CHECK(!pca::ok, "phai phat hien mat ket noi sau 3 lan loi");
  Wire.dev.present = true;
  CHECK(pca::begin(), "ket noi lai");
  CHECK(Wire.dev.sleeps == 0, "ket noi lai khong lam servo tha long");

  printf("6) Khong co PCA9685 / sai dia chi\n");
  Wire.dev.present = false; resetEsp();
  CHECK(!pca::begin(), "begin() phai bao that bai");
  comp::servoStartup(cur); CHECK(Wire.dev.chWrites.empty(), "khong ghi gi khi khong co chip");
  uint8_t f[8]; CHECK(pca::scan(f, 8) == 0, "scan bus trong");
  Wire.dev.present = true; Wire.dev.addr = 0x41;
  CHECK(!pca::begin(), "sai dia chi -> that bai");
  uint8_t n = pca::scan(f, 8); CHECK(n == 1 && f[0] == 0x41, "scan phai thay 0x41");
  printf("   scan thay: %d thiet bi, dia chi 0x%02X\n", n, n ? f[0] : 0);

  printf("7) Dai xung toi 3000 us, xung ra servo kep trong 400-2800 us\n");
  ServoConfig keep = SERVOS[1];
  SERVOS[1].minPulseUs = 550; SERVOS[1].maxPulseUs = 2950;
  CHECK(fabsf(angleToUs(1, 90) - 1750.0f) < 0.5f, "90 do phai ra 1750 us, ra %.1f", angleToUs(1, 90));
  CHECK(fabsf(angleToUs(1, 180) - RAW_MAX_US) < 0.5f, "180 do phai bi kep o %.0f us, ra %.1f", RAW_MAX_US, angleToUs(1, 180));
  SERVOS[1].minPulseUs = 200; SERVOS[1].maxPulseUs = 2400;
  CHECK(fabsf(angleToUs(1, 0) - RAW_MIN_US) < 0.5f, "0 do phai bi kep o %.0f us, ra %.1f", RAW_MIN_US, angleToUs(1, 0));
  SERVOS[1] = keep;
  printf("   90 do = 1750 us, 180 do kep o 2800 us, 0 do kep o 400 us\n");

  printf(fail ? "\nKET QUA: %d LOI\n" : "\nKET QUA: TAT CA DAT\n", fail);
  return fail != 0;
}
