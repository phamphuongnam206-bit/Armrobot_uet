#include "kinematics.h"
#include "motion.h"
#include <random>
#include <chrono>
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
bool lineOk(const float* f, const float* t) {
  float lim = fminf(kin::floorZ, kin::lowZ(f[1], f[2], f[3])) - 0.01f;
  for (int k = 1; k <= 20; k++) { float u = k / 20.0f;
    if (kin::lowZ(f[1] + (t[1] - f[1]) * u, f[2] + (t[2] - f[2]) * u, f[3] + (t[3] - f[3]) * u) < lim) return false; }
  return true;
}
float realMin(const float* f, const float* t) {
  for (int i = 0; i < NUM_SERVOS; i++) motion::reset(i, f[i]);
  motion::plan(t); float m = 1e9;
  for (int k = 0; k < 5000; k++) { bool mv = false; for (int i = 0; i < NUM_SERVOS; i++) mv |= motion::step(i, t[i], 0.02f);
    m = fminf(m, kin::lowNow()); if (!mv) break; }
  return m;
}
int main() {
  printf("1) So sanh cach cu (duong thang) va cach moi (mo phong quy dao that)\n");
  std::mt19937 rng(1); int n = 0, oldMiss = 0, newMiss = 0, newReject = 0, oldReject = 0; float worstOld = 0, worstNew = 0;
  double tot = 0, maxT = 0;
  for (int k = 0; k < 20000; k++) {
    float f[NUM_SERVOS], t[NUM_SERVOS];
    for (int i = 0; i < NUM_SERVOS; i++) { std::uniform_int_distribution<int> d(SERVOS[i].minAngle, SERVOS[i].maxAngle); f[i] = d(rng); t[i] = d(rng); }
    float lim = fminf(kin::floorZ, kin::lowZ(f[1], f[2], f[3])) - 0.01f;
    bool lo = lineOk(f, t);
    for (int i = 0; i < NUM_SERVOS; i++) motion::reset(i, f[i]);
    auto t0 = std::chrono::steady_clock::now();
    bool nw = kin::floorOk(t, 0.02f);
    double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count(); tot += us; maxT = fmax(maxT, us);
    bool same = true; for (int i = 0; i < NUM_SERVOS; i++) same &= motion::ax[i].pos == f[i] && motion::ax[i].vel == 0;
    if (!same) { CHECK(false, "floorOk lam thay doi trang thai chuyen dong"); break; }
    float real = realMin(f, t); n++;
    if (lo && real < lim) { oldMiss++; worstOld = fmaxf(worstOld, lim - real); }
    if (nw && real < lim) { newMiss++; worstNew = fmaxf(worstNew, lim - real); }
    oldReject += !lo; newReject += !nw;
  }
  printf("   %d lenh ngau nhien | cach cu cho qua ma that ra cham: %d lenh (sau toi %.1f mm) | cach moi: %d lenh\n", n, oldMiss, worstOld, newMiss);
  printf("   so lenh bi chan: cu %d, moi %d | thoi gian kiem tra tren may tinh: tb %.0f us, lau nhat %.0f us\n", oldReject, newReject, tot / n, maxT);
  CHECK(newMiss == 0, "cach moi van de lot");

  printf("2) Dang chay nhanh thi doi lenh (quan tinh)\n");
  for (int i = 0; i < NUM_SERVOS; i++) motion::reset(i, 90);
  float a[NUM_SERVOS] = {90, 40, 60, 90, 90, 75};
  motion::plan(a);
  for (int k = 0; k < 25; k++) for (int i = 0; i < NUM_SERVOS; i++) motion::step(i, a[i], 0.02f);
  float v1 = motion::ax[1].vel;
  float b[NUM_SERVOS] = {90, 90, 60, 90, 90, 75};
  kin::floorZ = kin::lowZ(motion::ax[1].pos, motion::ax[2].pos, motion::ax[3].pos) - 3;
  for (int i = 0; i < NUM_SERVOS; i++) {}
  Axis saved[NUM_SERVOS]; memcpy(saved, motion::ax, sizeof saved);
  bool ok = kin::floorOk(b, 0.02f);
  float lim = kin::floorZ, m = 1e9; motion::plan(b);
  for (int k = 0; k < 500; k++) { for (int i = 0; i < NUM_SERVOS; i++) motion::step(i, b[i], 0.02f); m = fminf(m, kin::lowNow()); }
  printf("   vai dang ha %.0f do/s, gioi han dat sat duoi 3 mm, lenh nang vai len: %s (diem thap nhat that %.1f, gioi han %.1f)\n", v1, ok ? "cho" : "chan", m, lim);
  CHECK(ok == (m >= lim - 0.01f), "phai khop quy dao that");
  memcpy(motion::ax, saved, sizeof saved); kin::floorZ = FLOOR_Z_MM;

  printf(fail ? "\nKET QUA: %d LOI\n" : "\nKET QUA: TAT CA DAT\n", fail);
  return fail != 0;
}
