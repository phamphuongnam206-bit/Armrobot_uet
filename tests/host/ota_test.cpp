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
  CHECK(ota::image(img, 1, 9) == ota::IMG_OK && ota::image(bad, 1, 9) == ota::IMG_BAD && ota::image(img, 0, 9) == ota::IMG_BAD,
        "nhan dang file");
  uint8_t s3[24] = {0xE9}, cu[24] = {0xE9};
  s3[12] = 9;
  printf("3) Chip: file S3 nap vao S3 = %d, vao ESP32 thuong = %d; file ESP32 thuong vao S3 = %d (0 dung, 2 sai chip)\n",
         ota::image(s3, 24, 9), ota::image(s3, 24, 0), ota::image(cu, 24, 9));
  CHECK(ota::image(s3, 24, 9) == ota::IMG_OK && ota::image(cu, 24, 0) == ota::IMG_OK, "dung chip");
  CHECK(ota::image(s3, 24, 0) == ota::IMG_CHIP && ota::image(cu, 24, 9) == ota::IMG_CHIP, "sai chip phai tu choi");
  s3[13] = 1;
  CHECK(ota::image(s3, 24, 9) == ota::IMG_CHIP, "chip id 16 bit");
  printf(fail ? "\nKET QUA: %d LOI\n" : "\nKET QUA: TAT CA DAT\n", fail);
  return fail != 0;
}
