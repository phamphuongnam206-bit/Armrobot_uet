#include "ota.h"
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
int main() {
  char m[24]; uint32_t t = 1000;
  printf("1) Dung mat khau: %d %s\n", ota::auth("2712", t, m, sizeof m), m);
  CHECK(ota::auth("2712", t, m, sizeof m) == 200, "dung mat khau");
  printf("2) Sai 4 lan:");
  for (int k = 0; k < 4; k++) { int c = ota::auth("1234", t, m, sizeof m); printf(" %d(con %s)", c, m); CHECK(c == 403 && atoi(m) == 4 - k, "sai lan %d", k + 1); }
  int c = ota::auth(nullptr, t, m, sizeof m); printf("\n   lan 5: %d, khoa %s s\n", c, m);
  CHECK(c == 423 && atoi(m) == 60, "lan 5 phai khoa");
  c = ota::auth("2712", t + 30000, m, sizeof m); printf("   30 s sau, dung mat khau: %d (con %s s)\n", c, m);
  CHECK(c == 423 && atoi(m) == 30, "dang khoa thi dung mat khau cung chan");
  c = ota::auth("2712", t + 60001, m, sizeof m); printf("   het 60 s: %d\n", c);
  CHECK(c == 200, "het khoa");
  c = ota::auth("27120", t + 60002, m, sizeof m); CHECK(c == 403 && atoi(m) == 4, "dem lai tu dau");
  c = ota::auth("", t, m, sizeof m); CHECK(c == 403, "rong");
  ota::auth("2712", 0xFFFFFF00u, m, sizeof m);
  for (int k = 0; k < 5; k++) c = ota::auth("x", 0xFFFFFF00u, m, sizeof m);
  CHECK(c == 423, "khoa sat luc tran so"); c = ota::auth("2712", 0xFFFFFF00u + 61000, m, sizeof m);
  CHECK(c == 200, "millis tran so van mo khoa dung (%d)", c);
  uint8_t img[1] = {0xE9}, bad[1] = {0x7F};
  CHECK(ota::isImage(img, 1) && !ota::isImage(bad, 1) && !ota::isImage(img, 0), "nhan dang file");
  printf(fail ? "\nKET QUA: %d LOI\n" : "\nKET QUA: TAT CA DAT\n", fail);
  return fail != 0;
}
