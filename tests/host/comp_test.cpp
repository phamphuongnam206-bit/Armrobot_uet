#include "comp.h"
#include <random>
TwoWire Wire;
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)
void resetEsp() { pca::ok = false; pca::periodUs = 20000; pca::fails = 0; Wire.dev.chWrites.clear(); Wire.dev.sleeps = 0; }
void clearComp() { comp::defaults(); for (int i = 0; i < NUM_SERVOS; i++) { comp::off[i] = 0; comp::side[i] = 0; } }
void physical(const float* q, const float* K, float* p) {
  float out[NUM_SERVOS];
  for (int i = 0; i < NUM_SERVOS; i++) { out[i] = comp::out(i, q[i]); p[i] = out[i]; }
  for (int it = 0; it < 30; it++) {
    float g[3]; comp::gravity(p, g);
    for (int k = 0; k < 3; k++) p[k + 1] = out[k + 1] - K[k] * g[k] / kin::dir[k];
  }
}
float PM[5] = {MASS_UPPER_ARM_G, MASS_ELBOW_G, MASS_FOREARM_G, MASS_WRIST_G, MASS_HAND_G}, PH = HAND_COM_MM;
void plantG(const float* q, float* g) {
  float a1 = radians(kin::joint(0, q[1])), a2 = a1 + radians(kin::joint(1, q[2])), a3 = a2 + radians(kin::joint(2, q[3]));
  auto mom = [](float c1, float c2, float c3, float* m) {
    m[2] = PM[4] * PH * c3;
    m[1] = (PM[2] * 0.5f + PM[3] + PM[4]) * L2_FOREARM * c2 + m[2];
    m[0] = (PM[0] * 0.5f + PM[1] + PM[2] + PM[3] + PM[4]) * L1_UPPER_ARM * c1 + m[1];
  };
  float m[3], r[3]; mom(cosf(a1), cosf(a2), cosf(a3), m); mom(1, 1, 1, r);
  for (int k = 0; k < 3; k++) g[k] = m[k] / r[k];
}
void physical2(const float* q, const float* K, float* p) {
  float out[NUM_SERVOS];
  for (int i = 0; i < NUM_SERVOS; i++) { out[i] = comp::out(i, q[i]); p[i] = out[i]; }
  for (int it = 0; it < 30; it++) {
    float g[3]; plantG(p, g);
    for (int k = 0; k < 3; k++) p[k + 1] = out[k + 1] - K[k] * g[k] / kin::dir[k];
  }
}
void incl(const float* q, float* A) {
  A[0] = kin::joint(0, q[1]); A[1] = A[0] + kin::joint(1, q[2]); A[2] = A[1] + kin::joint(2, q[3]);
}
void fit(const float* q, const float* meas, float* S) {
  float A[3], e[3], g[3]; incl(q, A); comp::gravity(q, g);
  for (int k = 0; k < 3; k++) e[k] = meas[k] - A[k];
  float ej[3] = {e[0], e[1] - e[0], e[2] - e[1]};
  for (int k = 0; k < 3; k++) S[k] = (comp::on ? comp::sag[k] : 0.0f) - ej[k] / g[k];
}
int main() {
  kin::zero[0] = 0; kin::zero[1] = 90; kin::zero[2] = 90;
  printf("(thu thuat toan voi diem 0 chuan vai 0 / khuyu 90 / gap 90, khong phu thuoc cach lap tay)\n");
  printf("1) Bu phi tuyen 45/135 (noi suy tung doan)\n");
  clearComp(); comp::setLin(2, 3.0f, -2.0f);
  float pts[] = {0, 22.5f, 45, 67.5f, 89.9f, 90, 112.5f, 135, 157.5f, 180, -5, 190};
  float want[] = {0, 1.5f, 3, 1.5f, 0.0067f, 0, -1, -2, -1, 0, 0, 0};
  for (int k = 0; k < 12; k++) CHECK(fabsf(comp::linAt(2, pts[k]) - want[k]) < 0.01f, "linAt(%.1f)=%.3f can %.3f", pts[k], comp::linAt(2, pts[k]), want[k]);
  float mx = 0; for (float a = 0; a < 180; a += 0.1f) mx = fmaxf(mx, fabsf(comp::linAt(2, a + 0.1f) - comp::linAt(2, a)));
  printf("   45 -> %.2f, 90 -> %.2f, 135 -> %.2f | nhay lon nhat moi 0.1 do: %.4f\n", comp::linAt(2, 45), comp::linAt(2, 90), comp::linAt(2, 135), mx);
  CHECK(mx < 0.01f, "bu phi tuyen phai lien tuc");

  printf("2) He so trong luc theo tu the\n");
  float hz[NUM_SERVOS] = {90, 0, 90, 90, 90, 75}, up[NUM_SERVOS] = {90, 90, 90, 90, 90, 75}, me[NUM_SERVOS] = {90, 30, 60, 90, 90, 75}, g[3];
  comp::gravity(hz, g); printf("   vuon ngang: %.3f %.3f %.3f\n", g[0], g[1], g[2]);
  CHECK(fabsf(g[0] - 1) < 1e-5f && fabsf(g[1] - 1) < 1e-5f && fabsf(g[2] - 1) < 1e-5f, "vuon ngang phai = 1");
  comp::gravity(up, g); printf("   dung thang (home): %.3f %.3f %.3f\n", g[0], g[1], g[2]);
  CHECK(fabsf(g[0]) < 1e-5f && fabsf(g[1]) < 1e-5f && fabsf(g[2]) < 1e-5f, "dung thang phai = 0");
  comp::gravity(me, g); printf("   tu the do 30/60/90: %.3f %.3f %.3f\n", g[0], g[1], g[2]);
  CHECK(g[0] > 0.9f && g[1] > 0.99f && g[2] > 0.99f, "tu the do phai co mo-men lon");
  float back[NUM_SERVOS] = {90, 150, 90, 90, 90, 75}; comp::gravity(back, g);
  CHECK(g[0] < 0 && g[1] < 0 && g[2] < 0, "nga ra sau thi bu phai doi dau");

  printf("3) Tay that bi vong (gia lap): sai so khi tat / bat bu\n");
  float K[3] = {4.0f, 2.5f, 1.5f};
  std::mt19937 rng(7); std::uniform_real_distribution<float> U(0, 1);
  float worstOff = 0, worstOn = 0, worstClamp = 0; int nClamp = 0;
  for (int n = 0; n < 5000; n++) {
    float q[NUM_SERVOS] = {90, 0, 0, 0, 90, 75};
    for (int i = 1; i <= 3; i++) q[i] = SERVOS[i].minAngle + U(rng) * (SERVOS[i].maxAngle - SERVOS[i].minAngle);
    float p[NUM_SERVOS];
    clearComp(); comp::init(q); physical(q, K, p);
    for (int i = 1; i <= 3; i++) worstOff = fmaxf(worstOff, fabsf(p[i] - q[i]));
    for (int k = 0; k < 3; k++) comp::setSag(k, K[k]);
    comp::init(q); physical(q, K, p);
    bool clamped = false;
    for (int i = 1; i <= 3; i++) {
      float o = comp::out(i, q[i]);
      if (o < SERVOS[i].minAngle || o > SERVOS[i].maxAngle) { fail++; printf("  FAIL: xung ra ngoai min/max\n"); }
      if (fabsf(o - (q[i] + comp::off[i])) > 1e-4f) clamped = true;
    }
    for (int i = 1; i <= 3; i++) {
      if (clamped) { worstClamp = fmaxf(worstClamp, fabsf(p[i] - q[i])); nClamp++; }
      else worstOn = fmaxf(worstOn, fabsf(p[i] - q[i]));
    }
  }
  printf("   5000 tu the ngau nhien, vong that vai/khuyu/co tay = %.1f/%.1f/%.1f do khi vuon ngang\n", K[0], K[1], K[2]);
  printf("   lech goc lon nhat: khong bu %.2f do -> co bu %.2f do\n", worstOff, worstOn);
  printf("   sat min/max (bu bi kep de khong vuot gioi han): %d lan, lech toi %.2f do, xung khong bao gio ra ngoai min/max\n", nClamp / 3, worstClamp);
  CHECK(worstOn < 0.35f && worstOn < worstOff / 10, "bu trong luc phai giam lech it nhat 10 lan");

  printf("3b) Khoi luong that khac uoc luong (ban kep nang gap doi, cang tay nhe mot nua, co vat 50 g)\n");
  PM[2] = MASS_FOREARM_G * 0.5f; PM[4] = MASS_HAND_G * 2 + 50; PH = HAND_COM_MM * 1.4f;
  ServoConfig keepShoulder = SERVOS[1], keepElbow = SERVOS[2];
  SERVOS[1].minAngle = 15; SERVOS[1].maxAngle = 165;
  SERVOS[2].minAngle = 15; SERVOS[2].maxAngle = 165;
  printf("   (thu thuat toan tren tam vai/khuyu co dinh 15-165 do, khong phu thuoc cau hinh tay)\n");
  {
    float pp[NUM_SERVOS], AA[3], SS[3];
    clearComp(); comp::setOn(0); comp::init(me); physical2(me, K, pp); incl(pp, AA); fit(me, AA, SS);
    comp::setOn(1); for (int k = 0; k < 3; k++) comp::setSag(k, SS[k]);
    float wOff = 0, wOn = 0;
    for (int n = 0; n < 5000; n++) {
      float q[NUM_SERVOS] = {90, 0, 0, 0, 90, 75};
      for (int i = 1; i <= 3; i++) q[i] = SERVOS[i].minAngle + U(rng) * (SERVOS[i].maxAngle - SERVOS[i].minAngle);
      float p0[NUM_SERVOS], p1[NUM_SERVOS];
      comp::setOn(0); comp::init(q); physical2(q, K, p0);
      comp::setOn(1); comp::init(q); physical2(q, K, p1);
      for (int i = 1; i <= 3; i++) { wOff = fmaxf(wOff, fabsf(p0[i] - q[i])); wOn = fmaxf(wOn, fabsf(p1[i] - q[i])); }
    }
    printf("   do 1 lan o tu the do roi tinh bu: lech lon nhat khong bu %.2f do -> co bu %.2f do\n", wOff, wOn);
    CHECK(wOn < wOff / 3, "lech khoi luong van phai giam lech ro ret");
  }
  PM[2] = MASS_FOREARM_G; PM[4] = MASS_HAND_G; PH = HAND_COM_MM;
  SERVOS[1] = keepShoulder;
  SERVOS[2] = keepElbow;

  printf("4) Tinh bu tu so do dien thoai (tu the do 30/60/90)\n");
  float p[NUM_SERVOS], A[3], S[3];
  clearComp(); comp::setOn(0); comp::init(me); physical(me, K, p); incl(p, A);
  printf("   lan 1 (chua bu): do duoc %.2f / %.2f / %.2f do (lenh 30 / 0 / 0)\n", A[0], A[1], A[2]);
  fit(me, A, S);
  printf("   -> vong tinh duoc %.2f / %.2f / %.2f (that %.1f / %.1f / %.1f)\n", S[0], S[1], S[2], K[0], K[1], K[2]);
  comp::setOn(1); for (int k = 0; k < 3; k++) CHECK(comp::setSag(k, S[k]), "sag %d", k);
  comp::init(me); physical(me, K, p); incl(p, A);
  printf("   lan 2 (da bu): do duoc %.2f / %.2f / %.2f do\n", A[0], A[1], A[2]);
  fit(me, A, S);
  printf("   -> chinh lai %.2f / %.2f / %.2f\n", S[0], S[1], S[2]);
  for (int k = 0; k < 3; k++) CHECK(fabsf(S[k] - K[k]) < 0.1f, "fit lan 2 khop %d: %.3f vs %.3f", k, S[k], K[k]);
  CHECK(fabsf(A[0] - 30) < 0.3f && fabsf(A[1]) < 0.3f && fabsf(A[2]) < 0.3f, "sau khi bu, goc do phai gan goc lenh");

  printf("5) Doi thong so thi bu thay doi tu tu (<= 60 do/s)\n");
  clearComp(); comp::init(hz);
  comp::setSag(0, 10.0f);
  float v0[NUM_SERVOS] = {0}; bool ch[NUM_SERVOS]; float prev = comp::off[1], maxStep = 0; int ticks = 0;
  for (; ticks < 200; ticks++) { comp::update(hz, v0, 0.02f, ch); maxStep = fmaxf(maxStep, fabsf(comp::off[1] - prev)); prev = comp::off[1]; if (!ch[1]) break; }
  printf("   vai: 0 -> %.2f do sau %d nhip (%.2f s), buoc lon nhat %.2f do/20 ms\n", comp::off[1], ticks, ticks * 0.02f, maxStep);
  CHECK(maxStep <= 1.2f + 1e-4f && fabsf(comp::off[1] - 10) < 1e-3f, "doc bu phai gioi han");
  comp::update(hz, v0, 0.02f, ch); bool any = false; for (int i = 0; i < NUM_SERVOS; i++) any |= ch[i];
  CHECK(!any, "khong ghi lai servo khi bu da on dinh");

  printf("6) Khe ho banh rang (doi chieu)\n");
  clearComp(); comp::setGap(0, 2.0f); comp::init(hz);
  float vp[NUM_SERVOS] = {30}, vn[NUM_SERVOS] = {-30};
  for (int k = 0; k < 10; k++) comp::update(hz, vp, 0.02f, ch);
  float afterUp = comp::off[0];
  for (int k = 0; k < 10; k++) comp::update(hz, v0, 0.02f, ch);
  float rest = comp::off[0];
  comp::update(hz, vn, 0.02f, ch); float first = comp::off[0];
  for (int k = 0; k < 10; k++) comp::update(hz, vn, 0.02f, ch);
  printf("   di len: %+.2f | dung yen: %+.2f | vua doi chieu: %+.2f | di xuong: %+.2f\n", afterUp, rest, first, comp::off[0]);
  CHECK(fabsf(afterUp - 1) < 1e-3f && fabsf(rest - 1) < 1e-3f && fabsf(first - (1 - 1.2f)) < 1e-3f && fabsf(comp::off[0] + 1) < 1e-3f, "khe ho");

  printf("7) Tat bo bu\n");
  clearComp(); comp::setSag(0, 5); comp::setLin(3, 2, 2); comp::init(me);
  comp::setOn(0); for (int k = 0; k < 50; k++) comp::update(me, v0, 0.02f, ch);
  float s = 0; for (int i = 0; i < NUM_SERVOS; i++) s += fabsf(comp::off[i]);
  CHECK(s < 1e-4f, "tat bu thi tat ca ve 0 (con %.4f)", s);

  printf("8) Chan gia tri sai\n");
  clearComp();
  CHECK(!comp::setSag(0, NAN) && !comp::setSag(0, INFINITY) && !comp::setSag(0, 25.1f) && !comp::setSag(3, 1) && !comp::setSag(-1, 1), "sag sai");
  CHECK(comp::setSag(2, -25) && comp::setSag(2, 25), "sag bien");
  CHECK(!comp::setLin(1, NAN, 0) && !comp::setLin(1, 0, 15.5f) && comp::setLin(1, -15, 15), "lin");
  CHECK(!comp::setGap(1, -0.1f) && !comp::setGap(1, NAN) && !comp::setGap(1, 6.1f) && comp::setGap(1, 6), "gap");
  CHECK(!comp::setOn(2) && !comp::setOn(NAN) && comp::setOn(0) && !comp::on && comp::setOn(1) && comp::on, "on");

  printf("9) ESP32 reset khi servo dang giu goc (co bu)\n");
  Wire.dev.powerOn(); resetEsp(); pca::begin();
  clearComp(); comp::setSag(0, 4); comp::setSag(1, 2.5f); comp::setSag(2, 1.5f); comp::setLin(1, 2, -1.5f); comp::setLin(3, -3, 1);
  float pose[NUM_SERVOS] = {40, 35, 70, 100, 120, 60}, held[NUM_SERVOS];
  comp::init(pose);
  for (int i = 0; i < NUM_SERVOS; i++) { held[i] = comp::out(i, pose[i]); servoWrite(i, held[i]); }
  resetEsp(); pca::begin();
  float q[NUM_SERVOS]; uint8_t warm = comp::servoStartup(q);
  float worstQ = 0, worstJump = 0;
  for (int i = 0; i < NUM_SERVOS; i++) { worstQ = fmaxf(worstQ, fabsf(q[i] - pose[i])); worstJump = fmaxf(worstJump, fabsf(comp::out(i, q[i]) - held[i])); }
  printf("   nhan %d servo | goc lenh doc lai lech %.2f do | xung dau tien lech %.2f do\n", warm, worstQ, worstJump);
  CHECK(warm == 6 && Wire.dev.chWrites.empty(), "warm reset khong duoc ghi de");
  CHECK(worstQ < 0.6f && worstJump < 0.3f, "doc lai sai");

  printf("10) Bat nguon lan dau (co bu): servo ve mac dinh + bu\n");
  Wire.dev.powerOn(); resetEsp(); pca::begin(); comp::setLin(5, 3, 0);
  warm = comp::servoStartup(q);
  float hq[NUM_SERVOS]; for (int i = 0; i < NUM_SERVOS; i++) hq[i] = PARK[i];
  float hg[3]; comp::gravity(hq, hg);
  bool okp = true;
  for (int i = 0; i < NUM_SERVOS; i++) {
    int c = SERVOS[i].pcaCh; uint16_t t = Wire.dev.reg[6 + 4 * c + 2] | (Wire.dev.reg[6 + 4 * c + 3] << 8);
    long want = lroundf(angleToUs(i, comp::out(i, hq[i])) * 4096.0f / pca::periodUs);
    if (t != want) okp = false;
  }
  CHECK(warm == 0 && okp && Wire.dev.chWrites.size() == 6, "cold boot ghi home + bu");
  printf("   bu tai home: vai %.2f, khuyu %.2f, co tay %.2f, kep %.2f do\n", comp::off[1], comp::off[2], comp::off[3], comp::off[5]);
  CHECK(fabsf(comp::off[5] - comp::linAt(5, PARK[5])) < 1e-3f && fabsf(comp::off[5] - 1.0f) < 0.01f, "kep o 75 do phai bu 1 do");

  printf(fail ? "\nKET QUA: %d LOI\n" : "\nKET QUA: TAT CA DAT\n", fail);
  return fail != 0;
}
