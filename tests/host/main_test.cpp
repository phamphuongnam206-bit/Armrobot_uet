#include "main.cpp"
#include <random>
FakeSerial Serial; FakeEsp ESP; FakeWiFi WiFi; FakeUpdate Update; FakeNvs nvs; FakeFs LittleFS; TwoWire Wire;
int fail = 0;
#define CHECK(c, ...) do { if (!(c)) { fail++; printf("  FAIL: " __VA_ARGS__); printf("\n"); } } while (0)

struct Shot { double t; uint16_t ticks; bool live; };
std::vector<Shot> shots[16];
double frameUs = 19300, nextFrame = 5000;
uint64_t busUs = 0;
std::mt19937 rng(5);
double U() { return std::uniform_real_distribution<double>(0, 1)(rng); }

namespace sim {
uint64_t us = 0;
void run(uint64_t dt) {
  us += dt;
  for (; nextFrame <= us; nextFrame += frameUs)
    for (int c = 0; c < 16; c++) {
      const uint8_t* r = Wire.dev.reg + 6 + 4 * c;
      bool awake = !(Wire.dev.reg[0] & 0x10);
      shots[c].push_back({nextFrame / 1000, (uint16_t)((r[2] | r[3] << 8) & 0x0FFF), awake && !(r[3] & 0x10)});
    }
}
}

double degOf(int i, uint16_t ticks) {
  const ServoConfig& c = SERVOS[i];
  return (ticks * pca::periodUs / 4096 - c.minPulseUs) * 180.0 / (c.maxPulseUs - c.minPulseUs);
}
int chan(int i) { return SERVOS[i].pcaCh; }
uint16_t regOf(int i) { const uint8_t* r = Wire.dev.reg + 6 + 4 * chan(i); return r[2] | r[3] << 8; }
bool liveNow(int i) { return !(regOf(i) & 0x1000); }
double degNow(int i) { return degOf(i, regOf(i) & 0x0FFF); }
void clearShots() { for (auto& s : shots) s.clear(); }
void spin(double ms, double stall = 0) {
  uint64_t end = sim::us + (uint64_t)(ms * 1000);
  while (sim::us < end) {
    loop();
    sim::run((uint64_t)(300 + U() * 800 + (U() < 0.04 ? 3000 : 0) + (U() < stall ? 60000 : 0)));
  }
}
void usb(const char* s) { for (const char* p = s; *p; p++) Serial.in.push_back(*p); Serial.in.push_back('\n'); loop(); }
void web(const char* s) {
  AsyncWebSocketClient c; AwsFrameInfo info{1, 0, strlen(s), WS_TEXT}; std::string d = s;
  ws.fn(&ws, &c, WS_EVT_DATA, &info, (uint8_t*)&d[0], d.size()); loop();
}
double waitStill(double max = 8000) {
  uint64_t t0 = sim::us;
  while (!allReached() && (sim::us - t0) / 1000.0 < max) spin(2);
  return (sim::us - t0) / 1000.0;
}
void reboot() {
  pca::ok = false; pca::fails = 0; baseGate = idle::Gate(); rawRest = false; estopped = false; playing = recording = parking = false;
  for (int i = 0; i < NUM_SERVOS; i++) { rawUs[i] = 0; comp::off[i] = 0; comp::side[i] = 0; }
  restartAt = 0; otaBusy = otaDone = false; ESP.restarted = false; cal::defaults(); calDirty = cfgDirty = pathSaved = false;
  frameCount = 0; Serial.out.clear(); setup();
}
int request(const char* path, const char* pw) {
  AsyncWebServerRequest r; r.hasPw = pw; if (pw) r.pw.v = String(pw); server.req[path](&r); return r.code;
}
struct Json {
  const char* p;
  void ws() { while (*p == ' ') p++; }
  bool lit(char c) { ws(); if (*p != c) return false; p++; return true; }
  bool str() { if (!lit('"')) return false; while (*p && *p != '"') { if ((unsigned char)*p < 32 || *p == '\\') return false; p++; } return lit('"'); }
  bool val() {
    ws();
    if (*p == '{') { p++; if (lit('}')) return true; do { if (!str() || !lit(':') || !val()) return false; } while (lit(',')); return lit('}'); }
    if (*p == '[') { p++; if (lit(']')) return true; do { if (!val()) return false; } while (lit(',')); return lit(']'); }
    if (*p == '"') return str();
    char* e; strtod(p, &e); if (e == p) return false; p = e; return true;
  }
  static bool ok(const std::string& s) { Json j{s.c_str()}; bool v = j.val(); j.ws(); return v && !*j.p; }
};
struct Steps { double lo = 1e9, hi = 0, mean = 0; int n = 0, frozen = 0; };
Steps cruise(int i, double a, double b) {
  Steps s; const auto& v = shots[chan(i)];
  for (size_t k = 1; k < v.size(); k++) {
    double x = degOf(i, v[k - 1].ticks), y = degOf(i, v[k].ticks);
    if (std::min(x, y) < a || std::max(x, y) > b) continue;
    double d = fabs(y - x); s.lo = std::min(s.lo, d); s.hi = std::max(s.hi, d); s.mean += d; s.n++; s.frozen += d < 0.2;
  }
  if (s.n) s.mean /= s.n;
  return s;
}

int main(int argc, char** argv) {
  setvbuf(stdout, nullptr, _IOLBF, 0);
  if (argc > 1) rng.seed(atoi(argv[1]));
  Wire.onBus = [](size_t bytes) { busUs += bytes * 90; sim::run(bytes * 90); };
  printf("1) Bat nguon lan dau\n");
  Wire.dev.powerOn(); setup();
  CHECK(pca::ok && server.started, "setup phai thay PCA va mo web");
  for (int i = 0; i < NUM_SERVOS; i++) CHECK(liveNow(i) && fabs(degNow(i) - PARK[i]) < 0.3, "khop %d phai o park, dang %.1f", i, degNow(i));
  CHECK(liveNow(0), "vua bat nguon thi de phai co luc");
  spin(700); CHECK(liveNow(0), "chua du %d ms thi de phai con luc", BASE_SETTLE_MS);
  spin(700);
  CHECK(!liveNow(0) && fabs(degNow(0) - PARK[0]) < 0.3, "de dung yen o giua phai nha luc, van nho goc (%.1f)", degNow(0));
  for (int i = 1; i < NUM_SERVOS; i++) CHECK(liveNow(i), "khop %d phai luon giu luc", i);

  printf("2) Quay de 90 -> 40 -> 150: buoc moi khung xung deu, toi dung dich, dung yen thi nha dan\n");
  for (double f : {18600.0, 19300.0, 19990.0, 20600.0}) {
    frameUs = f;
    usb("s0 40"); waitStill(); clearShots();
    usb("s0 150");
    double t = waitStill(), ts = sim::us / 1000.0;
    int fast = 0, fastOn = 0; for (const Shot& h : shots[0]) { double d = degOf(0, h.ticks); if (d > 42 && d < 143) { fast++; fastOn += h.live; } }
    CHECK(fast > 40 && fast == fastOn, "muc 1: dang xoay nhanh phai du luc (%d/%d)", fastOn, fast);
    Steps s = cruise(0, 65, 125);
    printf("   khung %.1f ms: buoc %.2f..%.2f do (tb %.2f), dung hinh %d/%d | toi dich sau %.2f s\n", f / 1000, s.lo, s.hi, s.mean, s.frozen, s.n, t / 1000);
    CHECK(s.n > 20 && !s.frozen && s.hi < s.mean * 1.7 && s.lo > s.mean * 0.3, "buoc xung khong deu");
    CHECK(fabs(degNow(0) - 150) < 0.3, "khong toi dich: %.2f", degNow(0));
    clearShots(); spin(900);
    int half = 0, n1 = 0, quarter = 0, n2 = 0, late = 0;
    for (const Shot& h : shots[0]) {
      double e = h.t - ts;
      if (e < BASE_HALF_MS) { n1++; half += h.live; }
      else if (e < BASE_HALF_MS + BASE_QUARTER_MS) { n2++; quarter += h.live; }
      else if (e > BASE_HALF_MS + BASE_QUARTER_MS + 25) late += h.live;
      CHECK(fabs(degOf(0, h.ticks) - 150) < 0.3, "luc nha dan xung bi doi goc");
    }
    CHECK(half >= 2 && half <= 6 && quarter >= 4 && quarter <= 9 && !late, "nha dan sai: %d/%d roi %d/%d, sau do con %d", half, n1, quarter, n2, late);
  }
  frameUs = 19300;

  printf("3) Khop khac chay thi de van nha luc; de chay thi co luc lai ngay\n");
  clearShots(); usb("s1 50"); spin(300);
  int on = 0; for (const Shot& h : shots[0]) on += h.live;
  CHECK(!on, "vai chay khong duoc lam de rung lai (%d khung co luc)", on);
  waitStill(); clearShots(); usb("s0 120"); double t1 = sim::us / 1000.0; spin(300);
  int dead = 0, all = 0; for (const Shot& h : shots[0]) if (h.t > t1 + 25) { all++; dead += !h.live; }
  CHECK(all > 10 && !dead, "de dang chay phai co luc lien tuc (%d/%d khung mat luc)", dead, all);
  double prev = 1e9; bool mono = true; for (const Shot& h : shots[0]) { double d = degOf(0, h.ticks); mono &= d <= prev + 0.01; prev = d; }
  CHECK(mono, "de phai chay mot chieu, khong giat lai"); waitStill();

  printf("4) Gan min / max thi khong nha luc\n");
  for (int a : {175, 15}) {
    char b[16]; snprintf(b, sizeof b, "s0 %d", a); usb(b); waitStill(); clearShots(); spin(2000);
    int off = 0; for (const Shot& h : shots[0]) off += !h.live;
    CHECK(!off && baseGate.every == 1, "de o %d do phai duoc giu", a);
  }

  printf("5) Dung khan cap giua luc chay roi tiep tuc\n");
  usb("s0 90"); waitStill(); spin(1000); usb("s0 150"); spin(450);
  double at = degNow(0); CHECK(at > 95 && at < 145, "phai dang chay giua chung (%.1f)", at);
  usb("estop");
  for (int i = 0; i < NUM_SERVOS; i++) CHECK(!liveNow(i), "dung khan cap phai tha khop %d", i);
  clearShots(); spin(1500); for (int i = 0; i < NUM_SERVOS; i++) for (const Shot& h : shots[chan(i)]) CHECK(!h.live, "dang dung khan cap ma khop %d co xung", i);
  usb("resume");
  printf("   dung o %.1f, tiep tuc o %.1f\n", at, degNow(0));
  CHECK(liveNow(0) && fabs(degNow(0) - at) < 1.2, "tiep tuc phai giu cho cu: %.1f -> %.1f", at, degNow(0));
  spin(600); CHECK(liveNow(0), "tiep tuc xong phai giu luc it nhat %d ms", BASE_SETTLE_MS);
  usb("s0 90"); waitStill(); usb("estop"); spin(50); usb("resume"); spin(1500);
  CHECK(!liveNow(0) && fabs(degNow(0) - 90) < 0.3, "sau tiep tuc, dung yen thi lai nha");

  printf("6) Xung tho (jog.py)\n");
  usb("pw 0 1500"); CHECK(liveNow(0), "xung tho phai co luc");
  clearShots(); spin(1500); int off = 0; for (const Shot& h : shots[0]) off += !h.live;
  CHECK(!off, "xung tho khong tu nha khi chua bao nghi");
  uint16_t raw = regOf(0) & 0x0FFF; CHECK(abs(raw - (int)lroundf(1500 * 4096 / pca::periodUs)) <= 1, "xung tho sai");
  clearShots(); usb("pn 0"); spin(900);
  int lit = 0; for (const Shot& h : shots[0]) lit += h.live;
  printf("   bao nghi: con %d khung co xung roi tat, thanh ghi van giu %u tick\n", lit, regOf(0) & 0x0FFF);
  CHECK(lit >= 6 && lit <= 15 && !liveNow(0) && (regOf(0) & 0x0FFF) == raw, "bao nghi phai nha dan va nho xung");
  usb("pw 0 1530"); CHECK(liveNow(0), "co xung moi thi phai co luc lai ngay");
  usb("pw 0 0"); spin(50); CHECK(rawUs[0] == 0 && fabs(degNow(0) - targetAngle[0]) < 0.3, "thoat xung tho");
  usb("pn 0"); CHECK(!rawRest, "khong o xung tho thi bo qua lenh nghi");
  waitStill();

  printf("7) Chon muc chong rung\n");
  web("calg calm 0"); CHECK(idle::mode == 0 && calDirty, "muc 0");
  usb("s0 90"); waitStill(); clearShots(); spin(2000); off = 0; for (const Shot& h : shots[0]) off += !h.live;
  CHECK(!off, "muc 0 thi luon giu luc");
  web("calg calm 2"); usb("s0 40"); waitStill(); spin(1000); clearShots(); usb("s0 150"); spin(900);
  on = 0; for (const Shot& h : shots[0]) on += h.live;
  printf("   muc 2, dang xoay: %d/%zu khung co xung\n", on, shots[0].size());
  CHECK(on > shots[0].size() * 0.35 && on < shots[0].size() * 0.65, "muc 2 phai cap khoang mot nua so khung");
  waitStill(); CHECK(fabs(degNow(0) - 150) < 0.3, "muc 2 phai toi dich"); spin(1000); CHECK(!liveNow(0), "muc 2 dung yen thi nha");
  web("calg calm 3"); web("calg calm nan"); web("calg calm -1"); web("calg calm 1.5"); CHECK(idle::mode == 2, "gia tri sai phai bi tu choi");
  web("cal_save"); reboot(); CHECK(idle::mode == 2 && fabs(degNow(0) - 150) < 0.5, "muc phai luu qua lan khoi dong sau, de giu nguyen cho (%.1f)", degNow(0));
  web("cal_default"); CHECK(idle::mode == 1, "so goc la muc 1"); web("cal_save");

  printf("8) ESP32 khoi dong lai khi de dang nha luc\n");
  usb("s0 130"); waitStill(); spin(1500); CHECK(!liveNow(0), "de phai dang nha");
  clearShots(); reboot(); spin(1500);
  for (int i = 0; i < NUM_SERVOS; i++) { double lo = 1e9, hi = -1e9; for (const Shot& h : shots[chan(i)]) { double d = degOf(i, h.ticks); lo = std::min(lo, d); hi = std::max(hi, d); }
    CHECK(hi - lo < 0.5, "khoi dong lai lam khop %d nhay %.1f do", i, hi - lo); }
  CHECK(fabsf(targetAngle[0] - 130) < 0.3f, "dich sau khoi dong %.2f", targetAngle[0]);
  std::string again = Serial.out; CHECK(again.find("6 servo dang giu goc cu") != std::string::npos, "phai nhan ra 6 servo dang giu");

  printf("9) Luu va phat lai lo trinh\n");
  usb("spd 100"); usb("home"); waitStill(); usb("rec_start"); spin(300); usb("s0 60"); spin(500); usb("s1 70"); spin(500); usb("s0 120"); spin(400); usb("rec_stop");
  int n = frameCount; waitStill(); usb("home"); waitStill(); usb("play"); spin(100); CHECK(playing, "phai dang phat");
  for (int k = 0; k < 2000 && playing; k++) spin(5);
  CHECK(!playing && n >= 3 && fabsf(targetAngle[0] - 120) < 0.06f && fabsf(targetAngle[1] - 70) < 0.06f && fabs(degNow(0) - 120) < 0.3, "phat lai phai ket thuc dung cho (de %.1f)", degNow(0));
  usb("play"); spin(1200); int near = motion::angle(0); usb("play_stop"); waitStill();
  CHECK(!playing && fabsf(targetAngle[0] - near) <= 25, "dung phat lai phai dung gan do: %d -> %.1f", near, targetAngle[0]);

  printf("10) Vong lap bi nghen (WiFi) van toi dich, khong vuot\n");
  for (int k = 0; k < 40; k++) {
    int a = 20 + (int)(U() * 150); int from = targetAngle[0]; char b[16]; snprintf(b, sizeof b, "s0 %d", a);
    clearShots(); usb(b); for (int g = 0; g < 2000 && !allReached(); g++) spin(5, 0.05);
    bool over = false; for (const Shot& h : shots[0]) { double d = degOf(0, h.ticks); over |= d < std::min(a, from) - 0.4 || d > std::max(a, from) + 0.4; }
    CHECK(!over && fabs(degNow(0) - a) < 0.3, "nghen: %d -> %d ra %.1f%s", from, a, degNow(0), over ? " (vuot)" : "");
  }

  printf("11) Ca 6 khop chay cung luc: duong truyen I2C co kip khong\n");
  usb("home"); waitStill(); busUs = 0; uint64_t t0 = sim::us; usb("mu 500 600 600 400 0 0"); usb("s1 40"); usb("s2 30"); spin(600);
  double load = 100.0 * busUs / (sim::us - t0); printf("   I2C ban %.0f%% thoi gian\n", load);
  CHECK(load < 75, "I2C qua tai"); waitStill();
  busUs = 0; t0 = sim::us; spin(2000); load = 100.0 * busUs / (sim::us - t0); CHECK(load < 0.8, "dung yen ma van ghi I2C %.1f%%", load);
  spin(1000); busUs = 0; spin(2000); CHECK(!busUs, "nha luc xong thi khong duoc ghi I2C nua");

  printf("12) Trang web va nap WiFi\n");
  ws.clients = 1; AsyncWebSocketClient c; ws.fn(&ws, &c, WS_EVT_CONNECT, nullptr, nullptr, 0); usb("s0 140"); waitStill(); ws.sent.clear(); usb("s0 60"); spin(2600);
  CHECK(c.got.size() == 2 && Json::ok(c.got[0]) && c.got[0].find("\"calm\":1") != std::string::npos && c.got[0].find("\"i2c\":[8,9]") != std::string::npos, "cau hinh gui trang web sai:\n%s", c.got[0].c_str());
  bool okJson = true, seen0 = false; std::string badJson; for (const std::string& s : ws.sent) { if (!Json::ok(s)) { okJson = false; badJson = s; } seen0 |= s.find("\"be\":0") != std::string::npos; }
  CHECK(okJson && ws.sent.size() > 20, "trang thai gui trang web sai (%zu tin) %s", ws.sent.size(), badJson.c_str()); CHECK(seen0, "trang web phai biet de dang nha luc");
  CHECK(request("/build", nullptr) == 200 && request("/", nullptr) == 200, "trang chu / build");
  usb("s0 90"); CHECK(request("/ota", "2712") == 409, "tay dang chay thi khong cho nap"); waitStill();
  CHECK(request("/ota", "2712") == 200 && request("/ota", "sai") == 403, "kiem tra mat khau");
  std::vector<uint8_t> bin(4096, 0); bin[0] = 0xE9; bin[12] = 9;
  AsyncWebServerRequest r; r.hasPw = true; r.pw.v = String("2712");
  server.up["/update"](&r, String("f.bin"), 0, bin.data(), 2048, false); loop(); CHECK(otaBusy, "phai dang nap");
  usb("s0 10"); CHECK(targetAngle[0] == 90, "dang nap thi khoa dieu khien");
  server.up["/update"](&r, String("f.bin"), 2048, bin.data(), 2048, true); server.req["/update"](&r);
  CHECK(r.code == 200 && Update.done && Update.got == 4096, "nap phai xong (ma %d)", r.code);
  spin(1500); CHECK(ESP.restarted, "nap xong phai khoi dong lai"); reboot(); spin(1500);

  printf("13) Rut day I2C khi de dang chay roi cam lai\n");
  usb("s0 90"); waitStill(); usb("s0 150"); spin(200); Wire.dev.present = false; spin(1500); CHECK(!pca::ok, "phai bao mat PCA");
  Wire.dev.present = true; spin(2500); CHECK(pca::ok && fabs(degNow(0) - 150) < 0.3, "cam lai phai ve dung dich (%.1f)", degNow(0));

  printf("14) Lenh linh tinh khong lam treo\n");
  const char* junk[] = {"", "?", "hb", "pn", "pn 9", "pw", "pw 0", "pw 9 1500", "pc", "pc 16 1500", "calg", "calg calm", "cal 0", "s", "s9 90", "s0", "u", "u0", "u9 1500", "u0 nan", "u0 abc", "mu", "mu 1", "mu nan 0 0 0 0 0", "mv 1 1 1 1 0 0", "calu", "calu 0", "calu 9 lim 500 900", "calu 0 pul nan 5", "ik", "go 200 0 60", "#1 grip 50", "#x", "spd 0", "spd 999", "home", "park"};
  for (const char* j : junk) { usb(j); web(j); spin(20); }
  usb("spd 100"); waitStill(); spin(1500); CHECK(!estopped && pca::ok && allReached(), "sau lenh linh tinh van chay binh thuong");

  printf("15) Lenh theo xung: u<kenh> <us>, dung tung us mot\n");
  usb("cal_default"); usb("home"); waitStill();
  auto say = [](const char* f, double a, double b = 0, double c = 0) { char t[64]; snprintf(t, sizeof t, f, a, b, c); usb(t); };
  auto goal = [](int i) { return usInt(i, targetAngle[i]); };
  for (int i : {0, 4, 5}) {
    int off = 0; for (long u = loUs(i); u <= hiUs(i); u++) { say("u%.0f %.0f", i, u); off += goal(i) != u; }
    CHECK(!off, "khop %d lech %d gia tri", i, off);
  }
  CHECK(loUs(4) == 400 && hiUs(4) == 2800, "xoay co tay phai di du 400-2800, dang %ld-%ld", loUs(4), hiUs(4));
  usb("home"); waitStill();
  for (int k = 0; k < 60; k++) {
    int i = (int)(U() * NUM_SERVOS); long u = loUs(i) + (long)(U() * (hiUs(i) - loUs(i))); long was = goal(i);
    say("u%.0f %.0f", i, u); waitStill();
    bool blocked = goal(i) == was;
    CHECK(goal(i) == u || blocked, "u%d %ld ra %ld", i, u, goal(i));
    CHECK(fabs((regOf(i) & 0x0FFF) - goal(i) * 4096.0 / pca::periodUs) < 0.51, "khop %d: PCA ghi %u tick, can cho %ld us", i, regOf(i) & 0x0FFF, goal(i));
  }
  say("u4 %.0f", 100); CHECK(goal(4) == 400, "duoi min thi kep ve 400, dang %ld", goal(4));
  say("u4 %.0f", 9999); CHECK(goal(4) == 2800, "tren max thi kep ve 2800, dang %ld", goal(4));
  usb("u4 1700.4"); CHECK(goal(4) == 1700, "so le");
  float t4 = targetAngle[4]; usb("u4 nan"); usb("u4 inf"); usb("u4"); usb("u7 1500"); CHECK(targetAngle[4] == t4, "gia tri sai phai bi bo qua");
  usb("home"); waitStill(); usb("estop"); usb("u4 2000"); CHECK(goal(4) == 1700, "dung khan cap phai chan lenh u"); usb("resume");
  usb("home"); waitStill();

  printf("15b) Mat ban: mac dinh khong chan lenh nao, bat len thi chan het\n");
  auto below = [] { return !kin::poseOk(targetAngle[1], targetAngle[2], targetAngle[3]); };
  auto said = [](const char* t) { return Serial.out.find(t) != std::string::npos; };
  const char* CHAN = "Chan: dau kep xuong thap hon gioi han mat ban";
  CHECK(!kin::guard, "mac dinh phai khong chan");
  Serial.out.clear(); usb("rec_start"); spin(200); usb("u2 820"); spin(300); usb("u1 550"); waitStill(); usb("rec_stop");
  CHECK(goal(1) == 550 && goal(2) == 820 && below() && !said(CHAN), "keo tay xuong duoi mat ban phai duoc phep (vai %ld, khuyu %ld)", goal(1), goal(2));
  printf("   vai 550, khuyu 820 us: dau kep tinh ra %.0f mm so voi mat ban, khong bi chan\n", kin::lowNow());
  usb("home"); waitStill(); usb("u2 820"); usb("u1 700"); waitStill(); float d1 = kin::lowNow(); usb("mu 0 0 0 0 0 -5"); waitStill(); CHECK(kin::lowNow() < d1 - 1, "phim ha xuong duoi mat ban phai duoc phep (%.1f -> %.1f)", d1, kin::lowNow());
  usb("home"); waitStill(); usb("play"); for (int k = 0; k < 4000 && playing; k++) spin(5); CHECK(goal(1) == 550 && said("Phat xong"), "phat lai lo trinh do tu tay luu phai chay het");
  usb("home"); waitStill(); usb("calu 2 park 420"); usb("calu 1 park 560"); CHECK(usInt(1, PARK[1]) == 560 && usInt(2, PARK[2]) == 420, "park do tu dat phai duoc nhan");
  Serial.out.clear(); usb("#21 park"); waitStill(); spin(300); CHECK(goal(1) == 560 && goal(2) == 420 && said("\"id\":21,\"st\":\"done\"") && !said("\"st\":\"err\"") && !said(CHAN), "chuong trinh goi park thap cung khong chan");
  usb("home"); waitStill(); Serial.out.clear(); usb("#22 go 160 0 5"); waitStill(); spin(300); CHECK(below() && said("\"id\":22,\"st\":\"done\"") && !said("Diem qua thap") && !said(CHAN), "go sat ban phai chay duoc");
  printf("   #21 park va #22 go 160 0 5: chay toi noi, dau kep %.0f mm so voi mat ban\n", kin::lowNow());
  usb("home"); waitStill();
  Serial.out.clear(); usb("park"); waitStill(); CHECK(goal(1) == 560 && goal(2) == 420 && !said(CHAN), "tu bam park thi khong chan");
  usb("cal_default"); usb("home"); waitStill();
  usb("calg guard 2"); usb("calg guard nan"); CHECK(!kin::guard, "gia tri sai phai bi tu choi");
  usb("calg guard 1"); Serial.out.clear(); usb("u2 820"); usb("u1 550"); CHECK(kin::guard && goal(1) == 1730 && said(CHAN), "bat chan thi phai chan lai");
  Serial.out.clear(); usb("#23 go 160 0 5"); CHECK(goal(1) == 1730 && said("Diem qua thap") && said("\"id\":23,\"st\":\"err\""), "bat chan thi go sat ban phai bi tu choi");
  waitStill(); usb("home"); waitStill(); Serial.out.clear(); usb("play"); for (int k = 0; k < 4000 && playing; k++) spin(5); CHECK(said("Lo trinh cham gioi han mat ban"), "bat chan thi lo trinh cham ban phai dung");
  usb("cal_save"); reboot(); CHECK(kin::guard, "bat chan phai duoc luu"); usb("calg guard 0"); usb("cal_save"); reboot(); CHECK(!kin::guard, "tat chan phai duoc luu");
  usb("home"); waitStill();

  printf("16) Phim (mu): nhan 1 lan di dung 1 buoc, giu thi khong chay qua xa, nha ra dung ngay\n");
  usb("mu -30 0 0 0 0 0"); CHECK(goal(0) == 1635, "de phai toi 1635, dang %ld", goal(0));
  usb("mu 0 7 0 0 0 0"); CHECK(goal(3) == 1457, "gap co tay phai toi 1457, dang %ld", goal(3));
  usb("mu 0 0 1 0 0 0"); CHECK(goal(4) == 1701, "xoay co tay phai toi 1701, dang %ld", goal(4));
  usb("mu 0 0 0 -30 0 0"); CHECK(goal(5) == 1262, "kep phai toi 1262, dang %ld", goal(5));
  waitStill();
  for (int pct : {100, 50, 10})
    for (int step : {1, 30, 200}) {
      say("spd %.0f", pct); usb("home"); waitStill(60000);
      double lead = 0, back = 0; long prev4 = goal(4); int beat = (int)(JOG_TICK_MS * 100 / pct);
      for (int k = 0; k < 25; k++) {
        say("mu 0 0 %.0f 0 0 0", step); spin(beat);
        lead = std::max(lead, goal(4) - (double)usAt(4, motion::ax[4].pos)); back = std::max(back, (double)(prev4 - goal(4))); prev4 = goal(4);
      }
      long end = goal(4); double at = usAt(4, motion::ax[4].pos); waitStill(60000);
      printf("   toc do %d%%, buoc %d us, giu 25 nhip: toi %ld us, xa nhat truoc tay %.0f us, nha ra di them %.0f us\n", pct, step, end, lead, end - at);
      CHECK(lead <= std::max(step, 100) + 1 && back == 0 && goal(4) == end && end > 1700, "giu phim sai");
      CHECK(end <= 1700 + 25 * step, "di nhieu hon so buoc da nhan");
    }
  usb("spd 100"); usb("home"); waitStill();
  for (int k = 0; k < 4; k++) {
    const int j[4] = {0, 3, 4, 5}; int i = j[k]; long from = goal(i); double lead = 0;
    for (int n = 0; n < 15; n++) { char t[64]; float d[4] = {0, 0, 0, 0}; d[k] = 30; snprintf(t, sizeof t, "mu %g %g %g %g 0 0", d[0], d[1], d[2], d[3]); usb(t); spin(JOG_TICK_MS); lead = std::max(lead, fabs(goal(i) - (double)usAt(i, motion::ax[i].pos))); }
    long end = goal(i); double more = fabs(end - (double)usAt(i, motion::ax[i].pos)); waitStill();
    printf("   khop %d giu 15 nhip x 30 us: %ld -> %ld us, nha ra di them %.0f us\n", i, from, end, more);
    CHECK(end > from && end <= std::min(from + 450, hiUs(i)) && lead <= 101 && goal(i) == end, "khop %d giu phim sai (%ld -> %ld, truoc tay %.0f)", i, from, end, lead);
  }
  usb("spd 100"); say("u4 %.0f", 2790); waitStill(); usb("mu 0 0 30 0 0 0"); usb("mu 0 0 30 0 0 0"); CHECK(goal(4) == 2800, "cham max thi dung o max");
  usb("mu 0 0 -30 0 0 0"); CHECK(goal(4) == 2770, "dao chieu o max phai an ngay, dang %ld", goal(4)); waitStill();
  usb("home"); waitStill(); usb("s2 60"); usb("s1 70"); waitStill();
  float r0, z0, p0, r1, z1, p1; kin::fk(targetAngle[1], targetAngle[2], targetAngle[3], r0, z0, p0);
  usb("mu 0 0 0 0 0 -5"); kin::fk(targetAngle[1], targetAngle[2], targetAngle[3], r1, z1, p1); waitStill();
  printf("   phim E (ha 5 mm, co gioi han toc do): dz %.2f, dr %.2f mm, nghieng %.2f do\n", z1 - z0, r1 - r0, p1 - p0);
  CHECK(z1 < z0 - 1 && z1 >= z0 - 5.05f && fabsf(r1 - r0) < 0.05f && fabsf(p1 - p0) < 0.05f, "IK bang phim phai di thang");

  printf("17) Hieu chinh theo xung (calu)\n");
  usb("home"); waitStill(); spin(1500);
  auto snap = [&](int i) { const ServoConfig& c = SERVOS[i]; std::vector<long> v = {loUs(i), hiUs(i), usInt(i, c.homeAngle), usInt(i, PARK[i]), lroundf(c.maxVel * usRate(i)), lroundf(c.maxAcc * usRate(i)), goal(i), usInt(i, motion::out(i)), (long)regOf(i)}; if (i >= 1 && i <= 3) v.push_back(lroundf(usAt(i, kin::zero[i - 1]))); return v; };
  const int maps[][2] = {{500, 2500}, {2600, 500}, {700, 2300}, {400, 2800}};
  for (int i = 0; i < NUM_SERVOS; i++) {
    std::vector<long> before = snap(i); float d0 = i >= 1 && i <= 3 ? kin::dir[i - 1] * (SERVOS[i].maxPulseUs > SERVOS[i].minPulseUs ? 1 : -1) : 0;
    for (auto& m : maps) {
      say("calu %.0f pul %.0f %.0f", i, m[0], m[1]); spin(30);
      CHECK(SERVOS[i].minPulseUs == m[0] && SERVOS[i].maxPulseUs == m[1], "khop %d khong nhan dai moi", i);
      std::vector<long> now = snap(i); CHECK(now == before, "khop %d doi dai do lam xung thay doi", i);
      if (now != before) for (size_t k = 0; k < now.size(); k++) printf("     [%zu] %ld -> %ld\n", k, before[k], now[k]);
      CHECK(allReached() && SERVOS[i].minAngle < SERVOS[i].maxAngle, "khop %d chay khi doi dai", i);
      if (d0) CHECK(kin::dir[i - 1] * (m[1] > m[0] ? 1 : -1) == d0, "khop %d sai chieu khau", i);
    }
  }
  usb("cal_default"); usb("home"); waitStill();
  usb("calu 0 lim 700 2600"); CHECK(loUs(0) == 700 && hiUs(0) == 2600, "gioi han de %ld-%ld", loUs(0), hiUs(0));
  usb("u0 400"); CHECK(goal(0) == 700, "phai kep theo gioi han moi"); waitStill();
  usb("calu 0 home 1500"); usb("calu 0 park 1600"); usb("calu 0 vel 900"); usb("calu 0 acc 3000"); usb("calu 5 lim 900 1500");
  usb("calu 3 pul 450 2450"); usb("calu 2 home 1450");
  CHECK(usInt(0, SERVOS[0].homeAngle) == 1500 && usInt(0, PARK[0]) == 1600 && lroundf(SERVOS[0].maxVel * usRate(0)) == 900 && lroundf(SERVOS[0].maxAcc * usRate(0)) == 3000, "home/park/toc do/gia toc");
  const char* bad[] = {"calu 0 lim 399 2000", "calu 0 lim 700 2801", "calu 0 lim 700 740", "calu 0 lim 2000 700", "calu 0 home 699", "calu 0 home 2601", "calu 0 park 100", "calu 0 vel 1", "calu 0 vel 99999", "calu 0 acc 1", "calu 0 pul 1000 1100", "calu 0 pul 100 2000", "calu 0 pul 500 3100", "calu 6 vel 500", "calu -1 vel 500", "calu 0 lim 700", "calu 0 xyz 5"};
  std::vector<long> s0 = snap(0);
  for (const char* b : bad) { Serial.out.clear(); spin(1100); usb(b); CHECK(Serial.out.find("khong hop le") != std::string::npos && snap(0) == s0, "phai tu choi \"%s\"", b); }
  usb("calg guard 1"); Serial.out.clear(); usb("calu 2 park 400"); usb("calu 1 park 550"); CHECK(said("Tu the park nay lam dau kep thap hon mat ban"), "bat chan thi park cham ban phai bi chan"); usb("calg guard 0");
  std::vector<std::vector<long>> was; for (int i = 0; i < NUM_SERVOS; i++) was.push_back(snap(i));
  usb("cal_save"); usb("cal_default"); CHECK(loUs(0) == 400 && usInt(0, PARK[0]) == 1665, "so goc"); reboot();
  for (int i = 0; i < NUM_SERVOS; i++) { std::vector<long> v = snap(i); for (size_t k = 0; k < v.size(); k++) if (k < 6 || k == 9) CHECK(v[k] == was[i][k], "khop %d muc %zu sau khi khoi dong lai: %ld -> %ld", i, k, was[i][k], v[k]); }
  CHECK(Serial.out.find("Hieu chinh: doc tu flash") != std::string::npos, "phai doc hieu chinh da luu");

  printf("18) Doc hieu chinh va lo trinh kieu cu (luu theo do)\n");
  usb("cal_default"); usb("home"); waitStill();
  cal::DegBlob o; o.magic = cal::DEG_MAGIC;
  const cal::DegCal rows[NUM_SERVOS] = {{2900, 420, 20, 170, 80, 70, 250}, {550, 2910, 0, 90, 85, 50, 150}, {400, 2595, 5, 120, 88, 60, 200}, {500, 2400, 10, 170, 95, 100, 500}, {500, 2900, 0, 172, 90, 120, 700}, {500, 2400, 30, 120, 70, 130, 600}};
  for (int i = 0; i < NUM_SERVOS; i++) o.s[i] = rows[i];
  o.osc = 25.2e6f; o.floorZ = 15; const float z[3] = {1, 122, 91}; for (int k = 0; k < 3; k++) { o.zero[k] = z[k]; o.dir[k] = 1; }
  cal::DegPark dp = {cal::DEG_PARK_MAGIC, {88, 75, 36, 92, 91, 70}};
  cal::prefs.putBytes("cal", &o, sizeof o); cal::prefs.putBytes("park", &dp, sizeof dp);
  const DegFrame df[3] = {{{90, 75, 40, 90, 90, 75}, 0}, {{70, 75, 40, 90, 100, 75}, 400}, {{100, 75, 40, 95, 90, 60}, 700}};
  uint32_t h[2] = {store::DEG_PATH_MAGIC, 3}; { File f = LittleFS.open(store::PATH_FILE, "w"); f.write((const uint8_t*)h, 8); f.write((const uint8_t*)df, sizeof df); }
  auto same = [&](const char* when) {
    for (int i = 0; i < NUM_SERVOS; i++) {
      const cal::DegCal& d = rows[i]; const ServoConfig& c = SERVOS[i];
      CHECK(c.minPulseUs == d.us0 && c.maxPulseUs == d.us180 && fabsf(c.minAngle - d.lo) < 0.05f && fabsf(c.maxAngle - d.hi) < 0.05f && fabsf(c.homeAngle - d.home) < 0.05f && fabsf(PARK[i] - dp.a[i]) < 0.05f && fabsf(c.maxVel - d.vel) < 0.01f && fabsf(c.maxAcc - d.acc) < 0.1f, "%s: khop %d sai (%.2f..%.2f home %.2f park %.2f v %.2f a %.1f)", when, i, c.minAngle, c.maxAngle, c.homeAngle, PARK[i], c.maxVel, c.maxAcc);
    }
    CHECK(fabsf(kin::zero[1] - 122) < 0.01f && kin::floorZ == 15 && fabsf(pca::oscHz - 25.2e6f) < 10, "%s: dong hoc / mat ban / thach anh", when);
    CHECK(frameCount == 3 && pathSaved, "%s: lo trinh %d diem", when, frameCount);
    for (int k = 0; k < 3 && k < frameCount; k++) for (int i = 0; i < NUM_SERVOS; i++)
      CHECK(frames[k].us[i] == lroundf(usAt(i, df[k].a[i])) && frames[k].dtMs == df[k].dtMs, "%s: diem %d khop %d = %u us", when, k, i, frames[k].us[i]);
  };
  reboot(); same("doc ban cu");
  usb("cal_save"); usb("path_save"); spin(50); waitStill(); spin(50);
  CHECK(nvs.kv["cal"].size() == sizeof(cal::Blob), "luu lai phai theo kieu moi");
  reboot(); same("luu lai roi doc");
  usb("play"); for (int k = 0; k < 4000 && playing; k++) spin(5);
  CHECK(!playing && goal(0) == lroundf(usAt(0, 100)) && goal(5) == lroundf(usAt(5, 60)), "phat lai lo trinh cu phai toi diem cuoi (de %ld, kep %ld)", goal(0), goal(5));
  nvs.kv["cal"].resize(40); reboot(); CHECK(loUs(0) == 400 && usInt(1, PARK[1]) == 1500 && usInt(2, PARK[2]) == 820, "du lieu hong thi dung so trong code");

  printf("19) Lenh cal cu (jog.py) van tinh theo do\n");
  usb("cal 4 pul 400 2800"); usb("cal 4 lim 10 170"); CHECK(fabsf(SERVOS[4].minAngle - 10) < 1e-3f && fabsf(SERVOS[4].maxAngle - 170) < 1e-3f, "cal lim");
  usb("cal 4 pul 500 2900"); CHECK(fabsf(SERVOS[4].minAngle - 10) < 1e-3f && loUs(4) == lroundf(500 + 2400 * 10 / 180.0f), "cal pul phai giu gioi han theo do");
  Serial.out.clear(); usb("?");
  CHECK(Serial.out.find("us=1700 [") != std::string::npos || Serial.out.find(", us=") != std::string::npos, "lenh ? phai in xung");
  usb("cal_default"); Serial.out.clear(); usb("?"); CHECK(Serial.out.find("PCA CH4  [-8..172] xung 500-2900 us") != std::string::npos || Serial.out.find("PCA CH4  [-7..172] xung 500-2900 us") != std::string::npos, "dong ? cua xoay co tay:\n%s", Serial.out.c_str());

  printf("\nKET QUA: %s\n", fail ? (std::to_string(fail) + " LOI").c_str() : "TAT CA DAT");
  return fail ? 1 : 0;
}
