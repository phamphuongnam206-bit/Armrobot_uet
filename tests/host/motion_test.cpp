#include "motion.h"
#include <vector>
#include <algorithm>
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
const float DT = MOTION_TICK_MS / 1000.0f;
struct Stats { float vmax = 0, dvmax = 0, dvSnap = 0, tArrive = -1; bool overshoot = false, outOfRange = false; };
Stats run(uint8_t i, std::vector<float> targetAt, float tmax, float finalTarget) {
  Stats st; float t = 0; size_t k = 0; float tgt = targetAt.empty() ? finalTarget : targetAt[0];
  float start = motion::ax[i].pos; int dir = finalTarget > start ? 1 : -1;
  while (t < tmax) {
    if (k < targetAt.size()) { tgt = targetAt[k++]; float T[NUM_SERVOS]; for (int j = 0; j < NUM_SERVOS; j++) T[j] = motion::angle(j); T[i] = tgt; motion::plan(T); }
    float v0 = motion::ax[i].vel; bool moved = motion::step(i, tgt, DT); t += DT;
    float v1 = motion::ax[i].vel, dv = fabsf(v1 - v0) / DT;
    if (motion::settled(i, tgt) && v0 != 0) st.dvSnap = std::max(st.dvSnap, dv); else st.dvmax = std::max(st.dvmax, dv);
    st.vmax = std::max(st.vmax, fabsf(v1));
    if (k >= targetAt.size() && (motion::ax[i].pos - finalTarget) * dir > 0.001f) st.overshoot = true;
    if (motion::ax[i].pos < SERVOS[i].minAngle || motion::ax[i].pos > SERVOS[i].maxAngle) st.outOfRange = true;
    if (!moved && st.tArrive < 0 && k >= targetAt.size()) st.tArrive = t - DT;
    if (motion::settled(i, finalTarget) && k >= targetAt.size() && st.tArrive < 0) st.tArrive = t;
  }
  return st;
}
int main() {
  printf("1) Mot khop: de 0 -> 90 do\n");
  for (int j = 0; j < NUM_SERVOS; j++) motion::reset(j, SERVOS[j].homeAngle);
  motion::reset(0, 0);
  Stats s = run(0, {90}, 3, 90);
  float tTheory = motion::trapTime(90, SERVOS[0].maxVel, SERVOS[0].maxAcc);
  printf("   v max %.1f (gioi han %.0f) | gia toc max %.0f (gioi han %.0f) | toi dich sau %.2f s (ly thuyet %.2f s)\n", s.vmax, SERVOS[0].maxVel, s.dvmax, SERVOS[0].maxAcc, s.tArrive, tTheory);
  CHECK(s.vmax <= SERVOS[0].maxVel + 0.01f, "vuot van toc");
  CHECK(s.dvmax <= SERVOS[0].maxAcc + 0.5f, "vuot gia toc: %.1f", s.dvmax);
  CHECK(s.dvSnap <= 2 * SERVOS[0].maxAcc + 0.5f, "phanh cuoi qua gat: %.1f", s.dvSnap);
  CHECK(!s.overshoot, "vuot qua dich");
  CHECK(motion::settled(0, 90), "khong toi dich");
  CHECK(fabsf(s.tArrive - tTheory) <= 2 * DT + 0.001f, "thoi gian lech");

  printf("2) Nhieu khop cung luc (ve home): co ve dich cung luc khong\n");
  float pose[NUM_SERVOS] = {30, 60, 45, 100, 10, 60}, home[NUM_SERVOS];
  for (int j = 0; j < NUM_SERVOS; j++) { motion::reset(j, pose[j]); home[j] = SERVOS[j].homeAngle; }
  motion::plan(home);
  float arrive[NUM_SERVOS]; for (float &a : arrive) a = -1;
  float dvm[NUM_SERVOS] = {0}, t = 0;
  while (t < 5) {
    for (int j = 0; j < NUM_SERVOS; j++) { float v0 = motion::ax[j].vel; motion::step(j, home[j], DT);
      if (!motion::settled(j, home[j])) dvm[j] = std::max(dvm[j], fabsf(motion::ax[j].vel - v0) / DT);
      if (motion::settled(j, home[j]) && arrive[j] < 0) arrive[j] = t + DT; }
    t += DT;
  }
  float lo = 99, hi = 0;
  for (int j = 0; j < NUM_SERVOS; j++) { printf("   %-12s %3.0f -> %3.0f: toi sau %.2f s, gia toc max %.0f/%.0f\n", SERVOS[j].name, pose[j], home[j], arrive[j], dvm[j], SERVOS[j].maxAcc);
    CHECK(arrive[j] > 0, "%s khong toi", SERVOS[j].name); CHECK(dvm[j] <= SERVOS[j].maxAcc + 0.5f, "%s vuot gia toc", SERVOS[j].name);
    if (pose[j] != home[j]) { lo = std::min(lo, arrive[j]); hi = std::max(hi, arrive[j]); } }
  printf("   chenh lech thoi diem toi dich: %.2f s\n", hi - lo);
  CHECK(hi - lo <= 3 * DT + 0.001f, "cac khop khong ve cung luc");

  printf("3) Doi huong giua chung: dang di 90->150 thi doi sang 60\n");
  for (int j = 0; j < NUM_SERVOS; j++) motion::reset(j, SERVOS[j].homeAngle);
  std::vector<float> seq(15, 150); seq.push_back(60);
  s = run(0, seq, 4, 60);
  printf("   gia toc max %.0f (gioi han %.0f) | toi dich sau %.2f s\n", s.dvmax, SERVOS[0].maxAcc, s.tArrive);
  CHECK(s.dvmax <= SERVOS[0].maxAcc + 0.5f, "doi huong bi giat: %.1f", s.dvmax);
  CHECK(motion::settled(0, 60) && !s.overshoot, "doi huong khong toi dich hoac vuot");

  printf("4) Giu phim A 1 giay (+2 do moi 40 ms) roi tha\n");
  for (int j = 0; j < NUM_SERVOS; j++) motion::reset(j, SERVOS[j].homeAngle);
  std::vector<float> jog; float tg = 90; float maxLag = 0;
  for (int n = 0; n < 50; n++) { if (n % 2 == 0) tg += 2; jog.push_back(tg); }
  { float tt = 0; size_t k = 0; float cur = 90; float dvmx = 0; bool over = false;
    while (tt < 3) { if (k < jog.size()) { cur = jog[k++]; float T[NUM_SERVOS]; for (int j = 0; j < NUM_SERVOS; j++) T[j] = motion::angle(j); T[0] = cur; motion::plan(T); }
      float v0 = motion::ax[0].vel; motion::step(0, cur, DT); tt += DT;
      if (!motion::settled(0, cur)) dvmx = std::max(dvmx, fabsf(motion::ax[0].vel - v0) / DT);
      if (k < jog.size()) maxLag = std::max(maxLag, cur - motion::ax[0].pos);
      if (motion::ax[0].pos > tg + 0.001f) over = true; }
    printf("   dich cuoi %.0f, dung tai %.1f | tre toi da %.1f do | gia toc max %.0f\n", tg, motion::ax[0].pos, maxLag, dvmx);
    CHECK(motion::settled(0, tg), "khong dung dung dich"); CHECK(!over, "tha phim bi troi qua dich");
    CHECK(dvmx <= SERVOS[0].maxAcc + 0.5f, "giu phim bi giat"); CHECK(maxLag <= 8, "tre qua nhieu"); }

  printf("5) Dung phat lai giua chung (dang chay nhanh)\n");
  for (int j = 0; j < NUM_SERVOS; j++) motion::reset(j, SERVOS[j].homeAngle);
  motion::reset(0, 10); float far[NUM_SERVOS]; for (int j = 0; j < NUM_SERVOS; j++) far[j] = motion::angle(j); far[0] = 170; motion::plan(far);
  for (int n = 0; n < 40; n++) motion::step(0, 170, DT);
  float vAt = motion::ax[0].vel; float sp = motion::stopPoint(0, DT); bool reversed = false;
  for (int j = 0; j < NUM_SERVOS; j++) motion::release(j);
  float dvmx = 0;
  for (int n = 0; n < 150; n++) { float v0 = motion::ax[0].vel; motion::step(0, sp, DT); if (motion::ax[0].vel < -0.001f) reversed = true;
    if (!motion::settled(0, sp)) dvmx = std::max(dvmx, fabsf(motion::ax[0].vel - v0) / DT); }
  printf("   dang chay %.0f do/s tai %.0f do -> diem dung %.0f | dao chieu: %s | gia toc max %.0f\n", vAt, sp - vAt * vAt / (2 * SERVOS[0].maxAcc), sp, reversed ? "CO" : "khong", dvmx);
  CHECK(!reversed, "dung bi giat nguoc"); CHECK(motion::settled(0, sp), "khong dung lai"); CHECK(dvmx <= SERVOS[0].maxAcc + 0.5f, "phanh qua gat");

  printf("6) Khong bao gio vuot gioi han khop\n");
  for (int j = 0; j < NUM_SERVOS; j++) motion::reset(j, SERVOS[j].homeAngle);
  float jmax = SERVOS[1].maxAngle, jmin = SERVOS[1].minAngle;
  motion::reset(1, jmax - 15); float T3[NUM_SERVOS]; for (int j = 0; j < NUM_SERVOS; j++) T3[j] = motion::angle(j); T3[1] = jmax; motion::plan(T3);
  bool out = false; for (int n = 0; n < 200; n++) { motion::step(1, jmax, DT); if (motion::ax[1].pos > jmax || motion::ax[1].pos < jmin) out = true; }
  CHECK(!out && motion::settled(1, jmax), "vai vuot gioi han %.1f", jmax);

  printf(fail ? "\nKET QUA: %d LOI\n" : "\nKET QUA: TAT CA DAT\n", fail);
  return fail != 0;
}
