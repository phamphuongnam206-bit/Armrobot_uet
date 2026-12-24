#include "kinematics.h"
#include "motion.h"
#include <algorithm>
#include <random>
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
const float DT = OUT_TICK_MS / 1000.0f;
void park(const float* f) { for (int i = 0; i < NUM_SERVOS; i++) motion::reset(i, f[i]); }
bool tick(const float* t) { bool m = false; for (int i = 0; i < NUM_SERVOS; i++) m |= motion::advance(i, t[i], DT); return m; }
float lowOut() { return kin::lowZ(motion::out(CH_SHOULDER), motion::out(CH_ELBOW), motion::out(CH_WPITCH)); }

int main() {
  printf("1) De 30 -> 150: gia toc doi tu tu, dung dich, khong vuot\n");
  float f0[NUM_SERVOS] = {30, 60, 45, 90, 90, 75}; float t0[NUM_SERVOS] = {150, 60, 45, 90, 90, 75};
  park(f0); motion::plan(t0);
  float p = 30, v = 0, a = 0, vmax = 0, amax = 0, jmax = 0, jOld = 0, vOld = 0, aOld = 0; int n = 0; bool mono = true;
  while (tick(t0)) {
    float q = motion::out(0), v1 = (q - p) / DT, a1 = (v1 - v) / DT, vo = motion::ax[0].vel, ao = (vo - vOld) / DT;
    mono &= q >= p - 1e-4f; vmax = fmaxf(vmax, v1); amax = fmaxf(amax, fabsf(a1)); jmax = fmaxf(jmax, fabsf(a1 - a) / DT); jOld = fmaxf(jOld, fabsf(ao - aOld) / DT);
    p = q; v = v1; a = a1; vOld = vo; aOld = ao; n++;
    CHECK(q <= 150.0f + 1e-4f, "vuot dich %.3f", q);
  }
  printf("   %.2f s | toc do max %.1f | gia toc max %.0f | do giat max %.0f do/s3 (truoc khi lam muot %.0f)\n", n * DT, vmax, amax, jmax, jOld);
  CHECK(motion::out(0) == 150.0f && motion::settled(0, 150), "phai dung dung 150");
  CHECK(mono && vmax <= SERVOS[0].maxVel + 0.1f && amax <= SERVOS[0].maxAcc * 1.05f, "vuot gioi han toc do / gia toc");
  CHECK(jmax < jOld / 8, "phai muot hon it nhat 8 lan");

  printf("2) Chua ra het duong lam muot thi chua duoc bao da toi\n");
  park(f0); motion::plan(t0); int early = 0, after = 0;
  while (true) { bool raw = motion::ax[0].pos == 150 && motion::ax[0].vel == 0; if (raw && !motion::settled(0, 150)) early++; if (!tick(t0)) break; }
  printf("   duong hinh thang xong truoc duong muot %d nhip (%d ms)\n", early, early * OUT_TICK_MS);
  CHECK(early >= SMOOTH_TICKS - 2 && early <= SMOOTH_TICKS, "so nhip cho sai: %d", early); (void)after;

  printf("3) Doi huong giua chung va giu phim: khong co buoc nhay\n");
  std::mt19937 rng(3); std::uniform_real_distribution<float> U(0, 1); float worst = 0;
  park(f0); float t[NUM_SERVOS]; memcpy(t, t0, sizeof t); p = motion::out(0);
  for (int k = 0; k < 20000; k++) {
    if (U(rng) < 0.02f) { t[0] = SERVOS[0].minAngle + (int)(U(rng) * (SERVOS[0].maxAngle - SERVOS[0].minAngle)); motion::plan(t); }
    tick(t); float q = motion::out(0); worst = fmaxf(worst, fabsf(q - p)); p = q;
    if (q < SERVOS[0].minAngle || q > SERVOS[0].maxAngle) { CHECK(false, "ra ngoai gioi han %.2f", q); break; }
  }
  printf("   buoc lon nhat moi %d ms: %.3f do (gioi han toc do cho phep %.3f)\n", OUT_TICK_MS, worst, SERVOS[0].maxVel * DT);
  CHECK(worst <= SERVOS[0].maxVel * DT * 1.01f, "co buoc nhay");
  t[0] = 90; motion::plan(t); while (tick(t)) {} CHECK(motion::settled(0, 90) && motion::out(0) == 90.0f, "phai ve dung 90");

  printf("4) Dat lai vi tri thi bo het phan lam muot cu\n");
  motion::plan(t0); for (int k = 0; k < 60; k++) tick(t0);
  float mid = motion::out(0); int hold = motion::angle(0); motion::reset(0, hold);
  CHECK(motion::settled(0, hold) && motion::out(0) == hold && fabsf(mid - hold) <= 0.5f, "dat lai sai: %.2f -> %d", mid, hold);
  t0[0] = hold; CHECK(!tick(t0), "dat lai roi thi khong duoc troi tiep");

  printf("5) Huong chuyen dong cua duong muot (cho bo bu khe ho)\n");
  park(f0); float up[NUM_SERVOS] = {90, 60, 45, 90, 90, 75}; motion::plan(up); int wrong = 0; p = motion::out(0);
  while (tick(up)) { wrong += motion::trend(0) < 0; } CHECK(!wrong && motion::trend(0) == 0, "dang di len ma bao di xuong");
  up[0] = 40; motion::plan(up); p = motion::out(0); int bad = 0;
  while (tick(up)) { float q = motion::out(0), d = q - p; bad += d * motion::trend(0) < -1e-6f; p = q; } CHECK(!bad, "chieu bao nguoc voi chieu chay that %d lan", bad);

  printf("6) Duong muot that so voi duong hinh thang dung de chan mat ban\n");
  int moves = 0; float deep = 0; double sum = 0; int over = 0;
  for (int k = 0; k < 4000; k++) {
    float f[NUM_SERVOS], to[NUM_SERVOS];
    for (int i = 0; i < NUM_SERVOS; i++) f[i] = SERVOS[i].minAngle + (int)(U(rng) * (SERVOS[i].maxAngle - SERVOS[i].minAngle));
    if (kin::lowZ(f[1], f[2], f[3]) < kin::floorZ) continue;
    park(f);
    for (int leg = 0; leg < 3; leg++) {
      for (int i = 0; i < NUM_SERVOS; i++) to[i] = SERVOS[i].minAngle + (int)(U(rng) * (SERVOS[i].maxAngle - SERVOS[i].minAngle));
      if (!kin::floorOk(to, DT)) continue;
      motion::plan(to); moves++;
      int cut = leg < 2 ? (int)(U(rng) * 250) : 100000; float lo = 1e9f;
      for (int q = 0; q < cut && tick(to); q++) lo = fminf(lo, lowOut());
      float d = kin::floorZ - lo; if (d > 0) { over++; sum += d; deep = fmaxf(deep, d); }
      if (leg < 2 && cut < 100000) continue;
    }
  }
  printf("   %d lan chay (co ca doi lenh giua chung) | %d lan lun qua gioi han, sau nhat %.2f mm (gioi han dat tren mat ban %.0f mm)\n", moves, over, deep, kin::floorZ);
  CHECK(moves > 1500 && deep < 1.0f, "duong muot lun qua sau: %.2f mm", deep);

  printf("\nKET QUA: %s\n", fail ? "LOI" : "TAT CA DAT");
  return fail != 0;
}
