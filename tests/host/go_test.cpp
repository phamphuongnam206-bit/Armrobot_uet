#include "kinematics.h"
#include "motion.h"
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)

void where(const float* a, float& x, float& y, float& z, float& pitch) {
  float r, zz, ph;
  kin::fk(a[CH_SHOULDER], a[CH_ELBOW], a[CH_WPITCH], r, zz, ph);
  float yaw = radians((a[CH_BASE] - BASE_ZERO) / BASE_DIR);
  x = r * cosf(yaw);
  y = r * sinf(yaw);
  z = zz + L0_BASE_HEIGHT;
  pitch = ph;
}

kin::Goal goal(float x, float y, float z) {
  kin::Goal g;
  kin::parseGoal("0 0 0", g);
  g.x = x; g.y = y; g.z = z;
  return g;
}

int main() {
  float from[NUM_SERVOS];
  for (int i = 0; i < NUM_SERVOS; i++) from[i] = SERVOS[i].homeAngle;
  kin::Goal g;

  printf("1) Doc lenh go\n");
  CHECK(kin::parseGoal("150 0 40", g) && g.autoPitch && !g.hasRoll && g.x == 150 && g.z == 40, "go x y z");
  CHECK(kin::parseGoal(" 150  -20 40 -60 ", g) && !g.autoPitch && g.pitch == -60 && !g.hasRoll && g.y == -20,
        "go x y z goc");
  CHECK(kin::parseGoal("150 0 40 a 30", g) && g.autoPitch && g.hasRoll && g.roll == 30, "go x y z a xoay");
  CHECK(kin::parseGoal("150 0 40 -70 -15", g) && !g.autoPitch && g.pitch == -70 && g.roll == -15, "du 5 so");
  CHECK(!kin::parseGoal("150 0", g), "thieu z");
  CHECK(!kin::parseGoal("150 0 40 x", g), "chu la");
  CHECK(!kin::parseGoal("150 0 40abc", g), "so dinh chu");
  CHECK(!kin::parseGoal("1 2 3 4 5 6", g), "qua nhieu so");
  CHECK(!kin::parseGoal("a 0 40", g), "a sai cho");
  CHECK(!kin::parseGoal("", g), "rong");
  printf("   dung cu phap, thieu, thua, chu la: deu dung\n");

  printf("2) Luoi diem vung dat vat (x 95..200, y -100..100, z 35..65 mm), tu chon goc kep gan -90 nhat\n");
  kin::guard = true;
  int n = 0, reach = 0, down = 0, floorHit = 0;
  float worst = 0, worstPitch = 0, pMin = 0, pMax = -180, rMin = 1e9f, rMax = 0;
  for (float x = 95; x <= 200; x += 15)
    for (float y = -100; y <= 100; y += 25)
      for (float z = 35; z <= 65; z += 15) {
        float t[NUM_SERVOS] = {};
        float used = 0;
        n++;
        kin::Goal q = goal(x, y, z);
        q.autoPitch = false;
        if (kin::goSolve(from, q, t, used) == kin::IK_OK) down++;
        q.autoPitch = true;
        if (kin::goSolve(from, q, t, used) != kin::IK_OK) continue;
        reach++;
        float px, py, pz, pp;
        where(t, px, py, pz, pp);
        worst = fmaxf(worst, sqrtf((px - x) * (px - x) + (py - y) * (py - y) + (pz - z) * (pz - z)));
        worstPitch = fmaxf(worstPitch, fabsf(pp - used));
        pMin = fminf(pMin, used); pMax = fmaxf(pMax, used);
        rMin = fminf(rMin, hypotf(x, y)); rMax = fmaxf(rMax, hypotf(x, y));
        if (!kin::poseOk(t[CH_SHOULDER], t[CH_ELBOW], t[CH_WPITCH])) floorHit++;
      }
  printf("   chi xuong thang: %d/%d diem | tu chon goc: %d/%d diem, goc kep %.0f..%.0f, tam voi %.0f..%.0f mm\n", down,
         n, reach, n, pMin, pMax, rMin, rMax);
  printf("   sai lech vi tri lon nhat %.2f mm, goc kep lech %.1f do (chi lech khi sat gioi han khop)\n", worst, worstPitch);
  CHECK(reach > down, "tu chon goc phai voi duoc nhieu diem hon");
  CHECK(worst < 2.5f, "sai lech vi tri %.1f mm", worst);
  CHECK(worstPitch < 1.6f, "goc kep lech %.1f do", worstPitch);
  CHECK(pMin >= GO_PITCH_MIN && pMax <= GO_PITCH_MAX, "goc kep ngoai khoang cho phep");
  CHECK(floorHit == 0, "%d tu the cham ban", floorHit);

  printf("3) Cac truong hop loi\n");
  float t[NUM_SERVOS] = {};
  float used = 0;
  CHECK(kin::goSolve(from, goal(400, 0, 50), t, used) == kin::IK_REACH, "diem xa 400 mm phai bao ngoai tam voi");
  CHECK(kin::goSolve(from, goal(NAN, 0, 50), t, used) == kin::IK_BAD, "x = nan phai bao sai");
  CHECK(kin::goSolve(from, goal(150, 0, INFINITY), t, used) == kin::IK_BAD, "z = vo cung phai bao sai");
  kin::parseGoal("150 0 40 a nan", g);
  CHECK(kin::goSolve(from, g, t, used) == kin::IK_BAD, "xoay = nan phai bao sai");
  kin::parseGoal("150 0 40 nan", g);
  CHECK(kin::goSolve(from, g, t, used) == kin::IK_BAD, "goc kep = nan phai bao sai");
  CHECK(kin::goSolve(from, goal(-150, 0, 40), t, used) == kin::IK_LIMIT, "diem phia sau phai bao vuot gioi han de");
  CHECK(kin::goSolve(from, goal(160, 0, 5), t, used) == kin::IK_FLOOR, "diem sat ban phai bao dau kep cham ban");
  kin::guard = false;
  CHECK(kin::goSolve(from, goal(160, 0, 5), t, used) == kin::IK_OK && !kin::poseOk(t[CH_SHOULDER], t[CH_ELBOW], t[CH_WPITCH]), "tat chan thi diem sat ban phai chay duoc");
  float px, py, pz, pp;
  where(t, px, py, pz, pp);
  CHECK(fabsf(px - 160) < 1 && fabsf(py) < 1 && fabsf(pz - 5) < 1, "tat chan: toi (%.1f, %.1f, %.1f)", px, py, pz);
  CHECK(!kin::ikSolve(from, NAN, 0, t), "ik nan phai bi tu choi");
  printf("   ngoai tam voi, nan, vo cung, phia sau: deu bao loi dung; sat ban: chi loi khi bat chan\n");

  printf("4) Goc kep chi dinh, chieu quay de, xoay co tay\n");
  float lo = 0, hi = 0;
  for (float x = 80; x <= 300; x += 1)
    if (kin::goSolve(from, goal(x, 0, 50), t, used) == kin::IK_OK) { if (!lo) lo = x; hi = x; }
  float r0 = (lo + hi) / 2, sy = r0 * sinf(radians(20)), sx = r0 * cosf(radians(20));
  printf("   thang truoc, z 50: voi duoc x %.0f..%.0f mm, thu o %.0f mm\n", lo, hi, r0);
  CHECK(lo > 0, "khong voi duoc diem nao thang truoc");
  kin::Goal fx = goal(r0, 0, 50);
  CHECK(kin::goSolve(from, fx, t, used) == kin::IK_OK, "diem thang truoc");
  fx.autoPitch = false; fx.pitch = used;
  float again = 0;
  CHECK(kin::goSolve(from, fx, t, again) == kin::IK_OK && again == used, "goc kep chi dinh phai giu nguyen");
  fx.pitch = 30;
  CHECK(kin::goSolve(from, fx, t, again) != kin::IK_OK, "goc kep 30 (ngua len) phai bao loi");
  float left[NUM_SERVOS] = {}, right[NUM_SERVOS] = {}, ahead[NUM_SERVOS] = {};
  CHECK(kin::goSolve(from, goal(sx, sy, 50), left, used) == kin::IK_OK, "diem ben trai");
  CHECK(kin::goSolve(from, goal(sx, -sy, 50), right, used) == kin::IK_OK, "diem ben phai");
  kin::parseGoal("0 0 50 a 30", g);
  g.x = r0;
  CHECK(kin::goSolve(from, g, ahead, used) == kin::IK_OK, "diem thang truoc co xoay");
  printf("   de: trai %.1f, thang %.1f, phai %.1f | xoay co tay 30 do -> lenh %.1f\n", left[CH_BASE], ahead[CH_BASE],
         right[CH_BASE], ahead[CH_WROLL]);
  CHECK(left[CH_BASE] < ahead[CH_BASE] && ahead[CH_BASE] < right[CH_BASE], "chieu quay de sai");
  CHECK(fabsf(ahead[CH_BASE] - BASE_ZERO) < 0.01f, "thang truoc phai la goc %.0f", BASE_ZERO);
  CHECK(fabsf(ahead[CH_WROLL] - (WROLL_ZERO + WROLL_DIR * 30)) < 0.01f, "xoay co tay sai");
  kin::parseGoal("0 0 50 a 500", g);
  g.x = r0;
  CHECK(kin::goSolve(from, g, t, used) == kin::IK_LIMIT, "xoay qua gioi han phai bao loi");
  float keep[NUM_SERVOS] = {};
  CHECK(kin::goSolve(from, goal(r0, 0, 50), keep, used) == kin::IK_OK && keep[CH_WROLL] == from[CH_WROLL] &&
            keep[CH_GRIPPER] == from[CH_GRIPPER], "khong cho xoay thi giu nguyen co tay va kep");

  printf(fail ? "\nKET QUA: %d LOI\n" : "\nKET QUA: TAT CA DAT\n", fail);
  return fail != 0;
}
