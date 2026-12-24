#include "kinematics.h"
#include "motion.h"
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
float lz(float s, float e, float w) { return kin::lowZ(s, e, w); }
bool ok(float s0, float e0, float w0, float s1, float e1, float w1) {
  float f[NUM_SERVOS] = {90, s0, e0, w0, 90, 75}, t[NUM_SERVOS] = {90, s1, e1, w1, 90, 75};
  for (int i = 0; i < NUM_SERVOS; i++) motion::reset(i, f[i]);
  return kin::floorOk(t, 0.02f);
}
int main() {
  kin::zero[0] = 0; kin::zero[1] = 90; kin::zero[2] = 90;
  printf("(thu thuat toan voi diem 0 chuan vai 0 / khuyu 90 / gap 90, khong phu thuoc cach lap tay)\n");
  printf("1) Do cao thap nhat (co tay / dau ma kep) so voi mat ban\n");
  printf("   home 90/90/90: %.1f mm | 15/15/60: %.1f mm | 60/130/60: %.1f mm\n", lz(90, 90, 90), lz(15, 15, 60), lz(60, 130, 60));
  CHECK(fabsf(lz(90, 90, 90) - 290.6f) < 0.1f, "home lowZ");
  CHECK(fabsf(lz(15, 15, 60) + 142.7f) < 0.5f, "15/15/60 lowZ");
  printf("2) Chan mat ban (gioi han %.0f mm)\n", kin::floorZ);
  CHECK(!ok(90, 90, 90, 15, 15, 60), "phai chan khi dich duoi mat ban");
  CHECK(ok(90, 90, 90, 60, 130, 60), "khong duoc chan tu the hop le");
  kin::floorZ = -48;
  printf("   Duong di vong xuong giua chung: dau %.1f, giua %.1f, cuoi %.1f mm, gioi han -48\n", lz(45, 15, 50), lz(45, 15, 30), lz(45, 15, 10));
  CHECK(lz(45, 15, 50) >= -48 && lz(45, 15, 10) >= -48 && lz(45, 15, 30) < -48, "dung lai bai test");
  CHECK(!ok(45, 15, 50, 45, 15, 10), "phai chan khi giua duong di cham mat ban");
  kin::floorZ = 300;
  printf("   Dang o duoi gioi han (home %.1f < 300): xoay de %s, ha thap %s, nang len %s\n", lz(90, 90, 90),
         ok(90, 90, 90, 90, 90, 90) ? "cho" : "CHAN", ok(90, 90, 90, 80, 100, 90) ? "CHO" : "chan", "-");
  CHECK(ok(90, 90, 90, 90, 90, 90), "khong lam thap hon thi phai cho");
  CHECK(!ok(90, 90, 90, 80, 100, 90), "dang duoi gioi han ma con ha them thi phai chan");
  float lowNow = lz(60, 130, 60);
  CHECK(ok(60, 130, 60, 70, 120, 60) == (lz(70, 120, 60) >= lowNow - 0.01f), "thoat len");
  kin::floorZ = FLOOR_Z_MM;

  printf("3) IK\n");
  ServoConfig keep[NUM_SERVOS];
  memcpy(keep, SERVOS, sizeof(keep));
  for (int i = 1; i <= 3; i++) { SERVOS[i].minAngle = 15; SERVOS[i].maxAngle = 165; }
  printf("   (thu thuat toan tren tam vai/khuyu/gap co dinh 15-165 do, khong phu thuoc cau hinh tay)\n");
  float t[NUM_SERVOS] = {90, 60, 130, 60, 90, 75};
  float ra, za, pa, rb, zb, pb;
  kin::fk(t[1], t[2], t[3], ra, za, pa);
  CHECK(kin::ikStep(t, 0, -5, false), "IK ha");
  kin::fk(t[1], t[2], t[3], rb, zb, pb);
  printf("   tu 60/130/60 ha 5 mm (khong gioi han): %.2f/%.2f/%.2f, that ra dz %.3f mm, dr %.3f mm, nghieng %.3f do\n", t[1], t[2], t[3], zb - za, rb - ra, pb - pa);
  CHECK(lroundf(t[1]) == 56 && lroundf(t[2]) == 137 && lroundf(t[3]) == 57, "khac ket qua Python");
  CHECK(fabsf(zb - za + 5) < 0.02f && fabsf(rb - ra) < 0.02f && fabsf(pb - pa) < 0.02f, "IK phai chinh xac, khong lam tron do");
  float j[NUM_SERVOS] = {90, 60, 130, 60, 90, 75};
  CHECK(kin::ikStep(j, 0, -5, true), "IK ha jog");
  printf("   co gioi han toc do (jog 40 ms): %.2f/%.2f/%.2f\n", j[1], j[2], j[3]);
  CHECK(fabsf(j[1] - 60) <= 2.5f && fabsf(j[2] - 130) <= 3.4f && fabsf(j[3] - 60) <= 4.9f, "jog vuot toc do");
  float h[NUM_SERVOS] = {90, 90, 90, 90, 90, 75};
  CHECK(!kin::ikStep(h, 5, 0, true), "home W phai ngoai tam");
  kin::zero[0] = 180; kin::dir[0] = -1;
  float m[NUM_SERVOS] = {90, 120, 130, 60, 90, 75};
  float r0, z0, p0, r1, z1, p1;
  kin::fk(m[1], m[2], m[3], r0, z0, p0);
  CHECK(kin::ikStep(m, 0, -5, false), "IK voi chieu vai dao");
  kin::fk(m[1], m[2], m[3], r1, z1, p1);
  printf("   vai lap nguoc chieu (zero 180, dir -1): dz = %.1f mm, dr = %.1f mm, nghieng kep %.1f do\n", z1 - z0, r1 - r0, p1 - p0);
  CHECK(fabsf(z1 - z0 + 5) < 0.05f && fabsf(r1 - r0) < 0.05f && fabsf(p1 - p0) < 0.05f, "IK sai khi dao chieu");
  kin::zero[0] = 0; kin::dir[0] = 1;
  memcpy(SERVOS, keep, sizeof(keep));

  printf("4) Toc do chung 50%%: de 0 -> 90\n");
  motion::scale = 0.5f; motion::reset(0, 0);
  float tg[NUM_SERVOS] = {90, 90, 90, 90, 90, 75};
  for (int i = 1; i < NUM_SERVOS; i++) motion::reset(i, tg[i]);
  motion::plan(tg);
  float tt = 0, vmax = 0;
  while (!motion::settled(0, 90) && tt < 10) { motion::step(0, 90, 0.02f); tt += 0.02f; vmax = fmaxf(vmax, motion::ax[0].vel); }
  printf("   toi sau %.2f s (ly thuyet 2.30 s), toc do max %.1f do/s (gioi han 45)\n", tt, vmax);
  CHECK(fabsf(tt - 2.30f) < 0.06f && vmax <= 45.01f, "toc do 50%%");
  motion::scale = 1.0f;

  printf("5) Thu hep gioi han khi khop dang o ngoai: vai dang 150, max moi 120\n");
  SERVOS[1].maxAngle = 120; motion::reset(1, 150);
  float prev = 150, jump = 0; bool over = false; tt = 0;
  while (!motion::settled(1, 120) && tt < 5) { motion::step(1, 120, 0.02f); tt += 0.02f; jump = fmaxf(jump, fabsf(motion::ax[1].pos - prev)); prev = motion::ax[1].pos; if (prev < 120) over = true; }
  printf("   ve 120 sau %.2f s, buoc lon nhat %.2f do/20 ms, vuot qua: %s\n", tt, jump, over ? "co" : "khong");
  CHECK(jump < 1.3f && !over && motion::settled(1, 120), "thu hep gioi han bi giat");
  SERVOS[1] = SERVO_DEFAULTS[1];

  printf("\nKET QUA: %s\n", fail ? "CO LOI" : "TAT CA DAT");
  return fail ? 1 : 0;
}
