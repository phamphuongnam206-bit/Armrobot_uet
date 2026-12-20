#include <Arduino.h>
#include <WiFi.h>
#include <AsyncTCP.h>
#include <ESPAsyncWebServer.h>
#include <Update.h>
#include <esp_wifi.h>
#include <esp_netif.h>
#include "config.h"
#include "pca9685.h"
#include "motion.h"
#include "kinematics.h"
#include "comp.h"
#include "settings.h"
#include "ota.h"
#include "web_page.h"

AsyncWebServer server(80);
AsyncWebSocket ws("/ws");

int targetAngle[NUM_SERVOS];
float rawUs[NUM_SERVOS] = {0};
int testCh = -1;
bool estopped = false;

struct Frame { uint8_t a[NUM_SERVOS]; uint16_t dtMs; };
constexpr int MAX_FRAMES = 3000;
constexpr uint16_t MIN_FRAME_GAP_MS = 50;
Frame frames[MAX_FRAMES];
int frameCount = 0;
bool recording = false;
uint32_t lastRecMs = 0;
bool playing = false;
int playIdx = 0;
uint32_t playNextAt = 0;
bool pathSaved = false;
bool pathSaveReq = false;
bool parking = false;
bool playByWeb = false;
volatile uint32_t lastWebRx = 0;

volatile bool otaBusy = false;
volatile bool otaDone = false;
volatile uint32_t otaLastMs = 0;
volatile uint32_t restartAt = 0;
int otaCode = 0;
char otaMsg[24] = "";

uint8_t speedPct = 100;
bool speedDirty = false;
uint32_t speedChangedAt = 0;
bool calDirty = false;
bool cfgDirty = false;

bool stateDirty = true;
String lastMsg = "";

struct Cmd { char s[CMD_LEN]; };
QueueHandle_t cmdQueue;

int clampAngle(uint8_t ch, int a) { return constrain(a, (int)SERVOS[ch].minAngle, (int)SERVOS[ch].maxAngle); }

uint32_t cmdId = 0;
uint32_t pendId = 0;

void reply(uint32_t id, const char* st, String msg = "") {
  if (!id) return;
  String j = String("{\"id\":") + id + ",\"st\":\"" + st + "\"";
  if (msg.length()) {
    msg.replace("\\", "/"); msg.replace("\"", "'");
    j += ",\"msg\":\"" + msg + "\"";
  }
  j += "}";
  Serial.println("@" + j);
  if (ws.count()) ws.textAll("{\"res\":" + j + "}");
}

void track(uint32_t id, const String& msg = "") {
  if (pendId && pendId != id) reply(pendId, "err", "Bi thay boi lenh moi");
  pendId = id;
  reply(id, "ack", msg);
}

void cancelPending(const char* why) {
  if (pendId) reply(pendId, "err", why);
  pendId = 0;
}

void notify(String m) {
  static String prev;
  static uint32_t prevAt = 0;
  m.replace("\\", "/"); m.replace("\"", "'");
  if (m == prev && millis() - prevAt < 1000) return;
  prev = m; prevAt = millis();
  lastMsg = m; Serial.println("> " + m); stateDirty = true;
}

void recordFrame() {
  if (!recording) return;
  uint32_t now = millis();

  if (frameCount > 0 && now - lastRecMs < MIN_FRAME_GAP_MS) {
    for (uint8_t i = 0; i < NUM_SERVOS; i++) frames[frameCount - 1].a[i] = targetAngle[i];
    return;
  }
  if (frameCount >= MAX_FRAMES) { recording = false; notify("Day bo nho lo trinh, da dung luu"); return; }
  Frame& f = frames[frameCount++];
  for (uint8_t i = 0; i < NUM_SERVOS; i++) f.a[i] = targetAngle[i];
  f.dtMs = frameCount == 1 ? 0 : (uint16_t)lroundf(min<uint32_t>(now - lastRecMs, 60000) * motion::scale);
  lastRecMs = now;
}

bool setTargets(const int* a) {
  int t[NUM_SERVOS];
  bool changed = false;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    t[i] = clampAngle(i, a[i]);
    if (t[i] != targetAngle[i]) changed = true;
  }
  if (!changed) return true;
  if (!kin::floorOk(t, MOTION_TICK_MS / 1000.0f)) { notify("Chan: dau kep xuong thap hon gioi han mat ban"); return false; }
  memcpy(targetAngle, t, sizeof(t));
  motion::plan(targetAngle);
  stateDirty = true;
  recordFrame();
  return true;
}

void setTarget(uint8_t ch, int a) {
  int t[NUM_SERVOS];
  memcpy(t, targetAngle, sizeof(t));
  t[ch] = a;
  setTargets(t);
}

void writeOut(uint8_t i) {
  if (rawUs[i] > 0.0f) { pca::pulseUs(SERVOS[i].pcaCh, rawUs[i]); return; }
  servoWrite(i, comp::out(i, motion::ax[i].pos));
}

void writeAll() {
  for (uint8_t i = 0; i < NUM_SERVOS; i++) writeOut(i);
}

void holdHere() {
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    targetAngle[i] = clampAngle(i, motion::angle(i));
    motion::reset(i, targetAngle[i]);
  }
}

void releaseRaw(uint8_t i) {
  if (rawUs[i] <= 0.0f) return;
  const ServoConfig& c = SERVOS[i];
  float a = (rawUs[i] - c.minPulseUs) * 180.0f / (c.maxPulseUs - c.minPulseUs);
  rawUs[i] = 0.0f;
  targetAngle[i] = clampAngle(i, lroundf(constrain(a, 0.0f, 180.0f)));
  motion::reset(i, targetAngle[i]);
  if (!estopped) writeOut(i);
  stateDirty = true;
}

void releaseAllRaw() { for (uint8_t i = 0; i < NUM_SERVOS; i++) releaseRaw(i); }

void detachAll() { for (uint8_t i = 0; i < NUM_SERVOS; i++) pca::off(SERVOS[i].pcaCh); }

void stopPlayback() {
  playing = false;
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    targetAngle[i] = motion::stopPoint(i, MOTION_TICK_MS / 1000.0f);
    motion::release(i);
  }
}

bool setPlayTargets(const Frame& f) {
  int t[NUM_SERVOS];
  for (uint8_t i = 0; i < NUM_SERVOS; i++) t[i] = clampAngle(i, f.a[i]);
  if (!kin::floorOk(t, MOTION_TICK_MS / 1000.0f)) { stopPlayback(); notify("Lo trinh cham gioi han mat ban - da dung phat"); return false; }
  memcpy(targetAngle, t, sizeof(t));
  motion::plan(targetAngle);
  stateDirty = true;
  return true;
}

uint32_t playGap(int i) { return (uint32_t)lroundf(frames[i].dtMs / motion::scale); }

void setSpeed(int pct) {
  speedPct = constrain(pct, (int)SPEED_MIN_PCT, 100);
  motion::scale = speedPct / 100.0f;
  motion::plan(targetAngle);
  stateDirty = true;
}

void applyLimits() {
  for (uint8_t i = 0; i < NUM_SERVOS; i++) targetAngle[i] = clampAngle(i, targetAngle[i]);
  motion::plan(targetAngle);
}

void handleCal(const String& line) {
  if (line == "cal_save") {
    if (cal::save()) { calDirty = false; notify("Da luu hieu chinh vao ESP32"); }
    else notify("Loi ghi flash - chua luu duoc");
    stateDirty = true;
    return;
  }
  if (line == "cal_load" || line == "cal_default") {
    bool def = line == "cal_default";
    if (def || !cal::load()) cal::defaults();
    applyLimits();
    if (!estopped) writeAll();
    calDirty = def; cfgDirty = true; stateDirty = true;
    notify(def ? "Da nap so trong code - bam Luu de giu" : "Da doc lai ban hieu chinh da luu");
    return;
  }
  char key[8] = {0};
  float a = 0, b = 0, c = 0;
  int i = -1;
  bool ok = false;
  if (line.startsWith("calg ")) {
    int n = sscanf(line.c_str() + 5, "%7s %f %f %f", key, &a, &b, &c);
    if (!kin::finite({a, b, c})) n = 0;
    String k = key;
    if (k == "osc" && n >= 2) { ok = cal::setOsc(a); if (ok && !estopped) writeAll(); }
    else if (k == "kin" && n == 4) ok = cal::setKin((int)a, b, c);
    else if (k == "floor" && n >= 2) ok = cal::setFloor(a);
    else if (k == "comp" && n >= 2) ok = comp::setOn(a);
    else if (k == "sag" && n >= 3) ok = comp::setSag((int)a, b);
  } else if (line.startsWith("cal ")) {
    int n = sscanf(line.c_str() + 4, "%d %7s %f %f", &i, key, &a, &b);
    if (!kin::finite({a, b})) n = 0;
    String k = key;
    if (n >= 3 && i >= 0 && i < NUM_SERVOS) {
      if (k == "pul" && n == 4) { ok = cal::setPulse(i, a, b); if (ok && !estopped) writeOut(i); }
      else if (k == "lim" && n == 4) { ok = cal::setLimits(i, a, b); if (ok) applyLimits(); }
      else if (k == "home" || k == "park") {
        bool home = k == "home";
        if (a >= SERVOS[i].minAngle && a <= SERVOS[i].maxAngle) {
          float pose[NUM_SERVOS];
          for (uint8_t j = 0; j < NUM_SERVOS; j++) pose[j] = home ? SERVOS[j].homeAngle : PARK[j];
          pose[i] = lroundf(a);
          if (!kin::poseOk(pose[CH_SHOULDER], pose[CH_ELBOW], pose[CH_WPITCH])) {
            notify(home ? "Tu the mac dinh nay lam dau kep thap hon mat ban" : "Tu the park nay lam dau kep thap hon mat ban");
            cfgDirty = true; stateDirty = true;
            return;
          }
        }
        ok = home ? cal::setHome(i, a) : cal::setPark(i, a);
      }
      else if (k == "vel") { ok = cal::setVel(i, a); if (ok) motion::plan(targetAngle); }
      else if (k == "acc") { ok = cal::setAcc(i, a); if (ok) motion::plan(targetAngle); }
      else if (k == "lin" && n == 4) ok = comp::setLin(i, a, b);
      else if (k == "gap") ok = comp::setGap(i, a);
    }
  }
  if (ok) calDirty = true;
  else notify("Gia tri hieu chinh khong hop le: " + line);
  cfgDirty = true; stateDirty = true;
}

void reject(const String& m) {
  notify(m);
  reply(cmdId, "err", m);
}

void handleCommand(String line, bool web = false) {
  line.trim();
  if (line.isEmpty() || line == "hb") return;
  cmdId = 0;
  if (line[0] == '#') {
    char* end = nullptr;
    unsigned long id = strtoul(line.c_str() + 1, &end, 10);
    if (end == line.c_str() + 1 || id == 0) { notify("So hieu lenh khong hop le: " + line); return; }
    cmdId = id;
    line = String(end);
    line.trim();
    bool tracked = line.startsWith("go ") || line.startsWith("grip ") || line == "home" || line == "park" ||
                   line == "estop" || line == "resume";
    if (!tracked) { reject("Lenh nay chua dung duoc so hieu: " + line); return; }
  }
  if (otaBusy && line != "estop") { reject("Dang nap firmware - tam khoa dieu khien"); return; }
  int ch, val; float dr, dz;
  char c0 = line[0];
  float d[6];

  if (line == "estop") {
    estopped = true; recording = false; playing = false; parking = false;
    holdHere();
    detachAll();
    if (testCh >= 0) { pca::off(testCh); testCh = -1; }
    cancelPending("Dung khan cap");
    notify("DUNG KHAN CAP - servo da tha long");
    reply(cmdId, "done");
    return;
  }
  if (line == "resume") {
    if (estopped) {
      writeAll();
      estopped = false;
      notify("Tiep tuc - servo giu goc lenh cuoi");
    }
    reply(cmdId, "done");
    return;
  }
  if (line.startsWith("spd ") && sscanf(line.c_str() + 4, "%d", &val) == 1) {
    setSpeed(val);
    speedDirty = true; speedChangedAt = millis();
    return;
  }
  if (line.startsWith("pc ")) {
    float us = -1.0f;
    if (sscanf(line.c_str() + 3, "%d %f", &ch, &us) != 2 || ch < 0 || ch > 15) {
      notify("Lenh kenh khong hop le: " + line);
      return;
    }
    if (us == 0.0f) {
      pca::off(ch);
      if (testCh == ch) testCh = -1;
      notify("Kenh " + String(ch) + ": tat xung");
      return;
    }
    if (estopped) { notify("Dang dung khan cap - bam Tiep tuc truoc"); return; }
    if (!(us >= RAW_MIN_US && us <= RAW_MAX_US)) { notify("Xung phai trong " + String((int)RAW_MIN_US) + "-" + String((int)RAW_MAX_US) + " us"); return; }
    if (!pca::ok) { notify("Khong thay PCA9685"); return; }
    pca::pulseUs(ch, us);
    testCh = ch;
    return;
  }
  if (line.startsWith("pw ")) {
    float us = -1.0f;
    if (sscanf(line.c_str() + 3, "%d %f", &ch, &us) != 2 || ch < 0 || ch >= NUM_SERVOS) {
      notify("Lenh xung khong hop le: " + line);
      return;
    }
    if (us == 0.0f) { releaseRaw(ch); return; }
    if (estopped) { notify("Dang dung khan cap - bam Tiep tuc truoc"); return; }
    if (playing) { notify("Dang phat lai - dung phat truoc"); return; }
    if (!(us >= RAW_MIN_US && us <= RAW_MAX_US)) { notify("Xung phai trong " + String((int)RAW_MIN_US) + "-" + String((int)RAW_MAX_US) + " us"); return; }
    parking = false;
    rawUs[ch] = us;
    writeOut(ch);
    stateDirty = true;
    return;
  }
  if (line.startsWith("cal")) {
    if (playing) { notify("Dang phat lai - dung phat truoc khi hieu chinh"); return; }
    handleCal(line);
    return;
  }

  bool isMove = c0 == 's' || c0 == 'j' || line.startsWith("ik") || line.startsWith("mv") || line == "home" ||
                line == "park" || line == "play" || line.startsWith("go ") || line.startsWith("grip ");
  if (estopped && isMove) { reject("Dang dung khan cap - bam Tiep tuc truoc"); return; }
  if (playing && isMove && line != "home" && line != "park") { reply(cmdId, "err", "Dang phat lai"); return; }
  if (isMove) { parking = false; releaseAllRaw(); }
  if (isMove && cmdId == 0 && pendId) cancelPending("Bi thay boi dieu khien tay");

  if (line.startsWith("mv") &&
      sscanf(line.c_str() + 2, "%f %f %f %f %f %f", &d[0], &d[1], &d[2], &d[3], &d[4], &d[5]) == 6) {
    if (!kin::finite({d[0], d[1], d[2], d[3], d[4], d[5]})) { notify("Lenh mv co gia tri sai: " + line); return; }

    int t[NUM_SERVOS], plain[NUM_SERVOS];
    memcpy(t, targetAngle, sizeof(t));
    bool ik = d[4] != 0 || d[5] != 0;
    if (ik && !kin::ikStep(t, d[4], d[5], true)) { notify("Ngoai tam voi / vuot gioi han khop"); ik = false; }
    memcpy(plain, targetAngle, sizeof(plain));
    for (int* p : {t, plain}) {
      p[CH_BASE] += lroundf(d[0]); p[CH_WPITCH] += lroundf(d[1]);
      p[CH_WROLL] += lroundf(d[2]); p[CH_GRIPPER] += lroundf(d[3]);
    }
    if (!setTargets(t) && ik) setTargets(plain);
  } else if (line.startsWith("go ")) {
    kin::Goal g;
    int t[NUM_SERVOS];
    float used = GO_PITCH;
    uint8_t e = kin::parseGoal(line.c_str() + 3, g) ? kin::goSolve(targetAngle, g, t, used) : (uint8_t)kin::IK_BAD;
    if (e == kin::IK_BAD) { reject("Lenh go sai: go x y z [goc kep|a] [xoay] (mm, do)"); return; }
    if (e == kin::IK_REACH) { reject("Diem ngoai tam voi"); return; }
    if (e == kin::IK_LIMIT) { reject("Diem can vuot gioi han khop"); return; }
    if (e == kin::IK_FLOOR) { reject("Diem qua thap - dau kep se cham ban"); return; }
    if (!setTargets(t)) { reply(cmdId, "err", "Duong di cham mat ban"); return; }
    track(cmdId, "goc kep " + String((int)used));
  } else if (line.startsWith("grip ")) {
    float pct = NAN;
    if (sscanf(line.c_str() + 5, "%f", &pct) != 1 || !(pct >= 0.0f && pct <= 100.0f)) {
      reject("Lenh grip sai: grip 0-100");
      return;
    }
    int t[NUM_SERVOS];
    memcpy(t, targetAngle, sizeof(t));
    const ServoConfig& g = SERVOS[CH_GRIPPER];
    t[CH_GRIPPER] = lroundf(g.minAngle + (g.maxAngle - g.minAngle) * pct / 100.0f);
    if (!setTargets(t)) { reply(cmdId, "err", "Duong di cham mat ban"); return; }
    track(cmdId);
  } else if (line.startsWith("ik") && sscanf(line.c_str() + 2, "%f %f", &dr, &dz) == 2) {
    int t[NUM_SERVOS];
    memcpy(t, targetAngle, sizeof(t));
    if (kin::ikStep(t, dr, dz, false)) setTargets(t); else notify("Ngoai tam voi / vuot gioi han khop");
  } else if ((c0 == 's' || c0 == 'j') && sscanf(line.c_str() + 1, "%d %d", &ch, &val) == 2) {
    if (ch < 0 || ch >= NUM_SERVOS) { notify("Kenh khong hop le"); return; }
    setTarget(ch, c0 == 's' ? val : targetAngle[ch] + val);
  } else if (line == "home") {
    if (playing) stopPlayback();
    int h[NUM_SERVOS];
    for (uint8_t i = 0; i < NUM_SERVOS; i++) h[i] = SERVOS[i].homeAngle;
    if (setTargets(h)) { notify("Ve tu the mac dinh"); track(cmdId); }
    else reply(cmdId, "err", "Duong di cham mat ban");
  } else if (line == "park") {
    if (playing) stopPlayback();
    int t[NUM_SERVOS];
    for (uint8_t i = 0; i < NUM_SERVOS; i++) t[i] = PARK[i];
    if (setTargets(t)) { parking = true; notify("Dang ve tu the park"); track(cmdId); }
    else reply(cmdId, "err", "Duong di cham mat ban");
  } else if (line == "rec_start") {
    if (playing) return;
    frameCount = 0; recording = true; lastRecMs = 0; pathSaved = false; pathSaveReq = false;
    recordFrame();
    notify("Bat dau luu lo trinh");
  } else if (line == "rec_stop") {
    if (!recording) return;
    recording = false;
    notify("Da luu tam " + String(frameCount) + " diem - bam Luu vao ESP32 de giu khi tat nguon");
  } else if (line == "path_save") {
    if (recording || playing) { notify("Dung luu / dung phat truoc khi luu vao ESP32"); return; }
    if (frameCount == 0) { notify("Chua co lo trinh"); return; }
    pathSaveReq = true;
  } else if (line == "play") {
    if (recording) { notify("Dung luu truoc khi phat"); return; }
    if (frameCount == 0) { notify("Chua co lo trinh"); return; }
    cancelPending("Bat dau phat lai");
    playing = true; playIdx = 0; playByWeb = web;
    if (setPlayTargets(frames[0])) notify("Phat lai lo trinh");
  } else if (line == "play_stop") {
    if (playing) { stopPlayback(); notify("Dung phat lai"); }
  } else if (line == "?") {
    for (uint8_t i = 0; i < NUM_SERVOS; i++)
      Serial.printf("  s%u %-12s PCA CH%-2u [%u..%u] xung %u-%u us, v=%.0f a=%.0f, lenh=%d, xung tho=%.0f, home=%u, park=%u\n",
                    i, SERVOS[i].name, SERVOS[i].pcaCh, SERVOS[i].minAngle, SERVOS[i].maxAngle, SERVOS[i].minPulseUs,
                    SERVOS[i].maxPulseUs, SERVOS[i].maxVel, SERVOS[i].maxAcc, targetAngle[i], rawUs[i],
                    SERVOS[i].homeAngle, PARK[i]);
    Serial.printf("  Lo trinh: %d diem (%s) | toc do %u%% | mat ban %.0f mm | osc %.0f Hz | estop=%d\n", frameCount,
                  pathSaved ? "da luu flash" : "chua luu flash", speedPct, kin::floorZ, pca::oscHz, estopped);
    Serial.printf("  Bo bu: %s | vong khi vuon ngang: vai %.1f, khuyu %.1f, co tay %.1f do\n", comp::on ? "bat" : "tat",
                  comp::sag[0], comp::sag[1], comp::sag[2]);
    for (uint8_t i = 0; i < NUM_SERVOS; i++)
      Serial.printf("  s%u bu 45=%.1f 135=%.1f khe ho=%.1f | dang bu %.2f do | park %u\n", i, comp::lin[i][0],
                    comp::lin[i][1], comp::gap[i], comp::out(i, motion::ax[i].pos) - motion::ax[i].pos, PARK[i]);
    Serial.printf("  WiFi %s: %u thiet bi, %u trang web | firmware %s, %u KB\n", AP_SSID, WiFi.softAPgetStationNum(),
                  (unsigned)ws.count(), __DATE__ " " __TIME__, ESP.getSketchSize() / 1024);
  } else {
    notify("Khong hieu lenh: " + line);
  }
  stateDirty = true;
}

String stateJson() {
  float r, z, phi;
  kin::fk(motion::angle(CH_SHOULDER), motion::angle(CH_ELBOW), motion::angle(CH_WPITCH), r, z, phi);
  String s; s.reserve(360);
  s = "{\"a\":[";
  for (uint8_t i = 0; i < NUM_SERVOS; i++) { if (i) s += ','; s += motion::angle(i); }
  s += "],\"t\":[";
  for (uint8_t i = 0; i < NUM_SERVOS; i++) { if (i) s += ','; s += targetAngle[i]; }
  s += "],\"rec\":";   s += recording ? 1 : 0;
  s += ",\"play\":";   s += playing ? 1 : 0;
  s += ",\"estop\":";  s += estopped ? 1 : 0;
  s += ",\"pca\":";    s += pca::ok ? 1 : 0;
  s += ",\"n\":";      s += frameCount;
  s += ",\"pi\":";     s += playIdx;
  s += ",\"ps\":";     s += pathSaved ? 1 : 0;
  s += ",\"spd\":";    s += speedPct;
  s += ",\"cd\":";     s += calDirty ? 1 : 0;
  s += ",\"co\":[";
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    if (i) s += ',';
    s += String(comp::out(i, motion::ax[i].pos) - motion::ax[i].pos, 1);
  }
  s += ']';
  s += ",\"park\":";   s += parking ? 1 : 0;
  s += ",\"ota\":";    s += otaBusy ? 1 : 0;
  s += ",\"r\":";      s += String(r, 0);
  s += ",\"z\":";      s += String(z + L0_BASE_HEIGHT, 0);
  s += ",\"msg\":\"";  s += lastMsg; s += "\"}";
  return s;
}

String configJson() {
  String s; s.reserve(1400);
  s = "{\"cfg\":{\"servos\":[";
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    const ServoConfig& c = SERVOS[i];
    if (i) s += ',';
    s += "{\"name\":\""; s += c.name;
    s += "\",\"ch\":";  s += c.pcaCh;
    s += ",\"min\":";   s += c.minAngle;
    s += ",\"max\":";   s += c.maxAngle;
    s += ",\"home\":";  s += c.homeAngle;
    s += ",\"park\":";  s += PARK[i];
    s += ",\"pmin\":";  s += c.minPulseUs;
    s += ",\"pmax\":";  s += c.maxPulseUs;
    s += ",\"v\":";     s += c.maxVel;
    s += ",\"acc\":";   s += c.maxAcc; s += '}';
  }
  s += "],\"L\":[";
  s += L0_BASE_HEIGHT; s += ','; s += L1_UPPER_ARM; s += ','; s += L2_FOREARM; s += ','; s += L3_HAND;
  s += "],\"zero\":["; s += kin::zero[0]; s += ','; s += kin::zero[1]; s += ','; s += kin::zero[2];
  s += "],\"dir\":[";  s += kin::dir[0];  s += ','; s += kin::dir[1];  s += ','; s += kin::dir[2];
  s += "],\"jogDeg\":"; s += JOG_DEG;
  s += ",\"jogMm\":";   s += JOG_MM;
  s += ",\"tip\":";     s += L3_JAW_TIP;
  s += ",\"jogTick\":"; s += JOG_TICK_MS;
  s += ",\"tick\":";    s += MOTION_TICK_MS;
  s += ",\"osc\":";     s += String(pca::oscHz, 0);
  s += ",\"pre\":";     s += pca::prescale();
  s += ",\"floor\":";   s += kin::floorZ;
  s += ",\"spdMin\":";  s += SPEED_MIN_PCT;
  s += ",\"build\":\""; s += __DATE__ " " __TIME__;
  s += "\",\"fw\":";   s += ESP.getSketchSize();
  s += ",\"otaMax\":";  s += ESP.getFreeSketchSpace();
  s += ",\"otaTries\":"; s += OTA_MAX_TRIES;
  s += ",\"comp\":{\"on\":"; s += comp::on ? 1 : 0;
  s += ",\"sag\":[";
  for (uint8_t k = 0; k < 3; k++) { if (k) s += ','; s += String(comp::sag[k], 2); }
  s += "],\"lin\":[";
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    if (i) s += ',';
    s += '['; s += String(comp::lin[i][0], 2); s += ','; s += String(comp::lin[i][1], 2); s += ']';
  }
  s += "],\"gap\":[";
  for (uint8_t i = 0; i < NUM_SERVOS; i++) { if (i) s += ','; s += String(comp::gap[i], 2); }
  s += "],\"m\":[";
  s += MASS_UPPER_ARM_G; s += ','; s += MASS_ELBOW_G; s += ','; s += MASS_FOREARM_G; s += ',';
  s += MASS_WRIST_G; s += ','; s += MASS_HAND_G;
  s += "],\"hc\":"; s += HAND_COM_MM;
  s += "}}}";
  return s;
}

void onWsEvent(AsyncWebSocket*, AsyncWebSocketClient* client, AwsEventType type,
               void* arg, uint8_t* data, size_t len) {
  if (type == WS_EVT_CONNECT) {
    client->setCloseClientOnQueueFull(false);
    client->text(configJson());
    client->text("{\"you\":\"" + client->remoteIP().toString() + "\"}");
    stateDirty = true;
  } else if (type == WS_EVT_DATA) {
    lastWebRx = millis();
    AwsFrameInfo* info = (AwsFrameInfo*)arg;
    if (info->final && info->index == 0 && info->len == len && info->opcode == WS_TEXT) {
      Cmd c{};
      memcpy(c.s, data, min(len, sizeof(c.s) - 1));
      xQueueSend(cmdQueue, &c, 0);
    }
  }
}

void updateMotion() {
  static uint32_t last = 0;
  uint32_t now = millis();
  if (now - last < MOTION_TICK_MS) return;
  float dt = fminf((now - last) / 1000.0f, 0.1f);
  last = now;
  if (estopped) return;
  bool moved[NUM_SERVOS], shifted[NUM_SERVOS];
  float q[NUM_SERVOS], v[NUM_SERVOS];
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    moved[i] = motion::step(i, targetAngle[i], dt);
    q[i] = motion::ax[i].pos;
    v[i] = motion::ax[i].vel;
  }
  comp::update(q, v, dt, shifted);
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    if (!moved[i] && !shifted[i]) continue;
    writeOut(i);
    stateDirty = true;
  }
}

bool allReached() {
  for (uint8_t i = 0; i < NUM_SERVOS; i++) if (!motion::settled(i, targetAngle[i])) return false;
  return true;
}

void updatePlayback() {
  if (!playing) return;
  if (playIdx == 0) {
    if (!allReached()) return;
    playIdx = 1;
    if (playIdx < frameCount) playNextAt = millis() + playGap(playIdx);
    stateDirty = true;
    return;
  }
  if (playIdx < frameCount) {
    if ((int32_t)(millis() - playNextAt) < 0) return;
    if (!setPlayTargets(frames[playIdx])) return;
    playIdx++;
    if (playIdx < frameCount) playNextAt += playGap(playIdx);
    return;
  }
  if (allReached()) { playing = false; notify("Phat xong"); }
}

void savePending() {
  if (speedDirty && millis() - speedChangedAt >= 1000) {
    speedDirty = false;
    cal::saveSpeed(speedPct);
  }
  if (pathSaveReq && !recording && !playing && allReached()) {
    pathSaveReq = false;
    pathSaved = store::savePath(frames, frameCount, sizeof(Frame));
    notify(pathSaved ? "Da luu lo trinh vao ESP32 (" + String(frameCount) + " diem)" : String("Loi luu lo trinh vao flash"));
    stateDirty = true;
  }
}

void reportI2C() {
  uint8_t found[16];
  uint8_t n = pca::scan(found, sizeof(found));
  Serial.printf("!!! KHONG THAY PCA9685 o dia chi 0x%02X\n", PCA_ADDR);
  if (n == 0) {
    Serial.println(F("    Bus I2C khong co thiet bi nao: kiem tra SDA=21, SCL=22, VCC=3.3V, GND chung"));
    return;
  }
  Serial.print(F("    Thiet bi I2C tim thay:"));
  for (uint8_t i = 0; i < n; i++) Serial.printf(" 0x%02X", found[i]);
  Serial.println(F("\n    -> kiem tra cau han A0-A5 tren PCA9685 hoac sua PCA_ADDR trong config.h"));
}

void watchPca() {
  static bool wasOk = pca::ok;
  static uint32_t lastProbe = 0;
  if (!pca::ok && millis() - lastProbe >= 1000) {
    lastProbe = millis();
    if (pca::begin() && !estopped) writeAll();
  }
  if (pca::ok != wasOk) {
    wasOk = pca::ok;
    notify(pca::ok ? "Da ket noi PCA9685" : "Mat ket noi PCA9685 - kiem tra day I2C");
  }
}

void watchLink() {
  uint32_t last = lastWebRx;
  if (playing && playByWeb && (int32_t)(millis() - last) > (int32_t)LINK_TIMEOUT_MS) {
    stopPlayback();
    notify("Mat ket noi voi trang web - da dung phat lai");
  }
}

String linkJson() {
  wifi_sta_list_t wl;
  esp_netif_sta_list_t nl;
  bool have = esp_wifi_ap_get_sta_list(&wl) == ESP_OK && esp_netif_get_sta_list(&wl, &nl) == ESP_OK;
  String s; s.reserve(200);
  s = "{\"wifi\":{\"ssid\":\"";
  s += AP_SSID;
  s += "\",\"n\":"; s += have ? wl.num : WiFi.softAPgetStationNum();
  s += ",\"sta\":[";
  for (int k = 0; have && k < nl.num; k++) {
    if (k) s += ',';
    s += "[\""; s += IPAddress(nl.sta[k].ip.addr).toString(); s += "\","; s += wl.sta[k].rssi; s += ']';
  }
  s += "],\"web\":"; s += ws.count();
  s += ",\"up\":";   s += millis() / 1000;
  s += "}}";
  return s;
}

int otaCheck(AsyncWebServerRequest* r) {
  const AsyncWebParameter* p = r->getParam("pw");
  int code = ota::auth(p ? p->value().c_str() : nullptr, millis(), otaMsg, sizeof(otaMsg));
  if (code != 200) return code;
  uint32_t last = otaLastMs;
  const char* why = nullptr;
  if (otaBusy && (int32_t)(millis() - last) < (int32_t)OTA_IDLE_MS) why = "busy";
  else if (estopped) why = "estop";
  else if (playing || recording || !allReached()) why = "moving";
  if (!why) return 200;
  snprintf(otaMsg, sizeof(otaMsg), "%s", why);
  return 409;
}

void otaChunk(AsyncWebServerRequest* r, const String&, size_t index, uint8_t* data, size_t len, bool final) {
  if (index == 0) {
    otaDone = false;
    otaCode = otaCheck(r);
    if (otaCode == 200) {
      if (!ota::isImage(data, len)) {
        otaCode = 400; snprintf(otaMsg, sizeof(otaMsg), "bad");
      } else {
        if (Update.isRunning()) Update.abort();
        if (Update.begin(UPDATE_SIZE_UNKNOWN, U_FLASH)) { otaLastMs = millis(); otaBusy = true; }
        else { otaCode = 500; snprintf(otaMsg, sizeof(otaMsg), "begin"); }
      }
    }
  }
  if (otaCode != 200 || !otaBusy) return;
  otaLastMs = millis();
  if (len && Update.write(data, len) != len) {
    Update.abort();
    otaBusy = false; otaCode = 500; snprintf(otaMsg, sizeof(otaMsg), "write");
    return;
  }
  if (final) {
    if (Update.end(true)) otaDone = true;
    else { otaCode = 400; snprintf(otaMsg, sizeof(otaMsg), "end"); }
    otaBusy = false;
  }
}

void watchOta() {
  static bool was = false;
  bool busy = otaBusy;
  uint32_t last = otaLastMs;
  if (busy && (int32_t)(millis() - last) > (int32_t)OTA_IDLE_MS) {
    Update.abort();
    otaBusy = busy = false;
    notify("Nap firmware bi gian doan - ESP32 van chay ban cu");
  }
  if (busy != was) {
    was = busy;
    if (busy) notify("Dang nap firmware - dung tat nguon");
    else if (otaDone) notify("Nap xong - ESP32 dang khoi dong lai");
    stateDirty = true;
  }
  uint32_t t = restartAt;
  if (t && (int32_t)(millis() - t) >= 0) {
    if (speedDirty) cal::saveSpeed(speedPct);
    ws.closeAll();
    delay(100);
    ESP.restart();
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println(F("\n===== ROBOT ARM - FIRMWARE V1 ====="));
  Serial.printf("Chip: %s | So nhan CPU: %d\n", ESP.getChipModel(), ESP.getChipCores());

  cmdQueue = xQueueCreate(32, sizeof(Cmd));

  cal::begin();
  Serial.println(cal::load() ? F("Hieu chinh: doc tu flash") : F("Hieu chinh: dung so trong config.h"));
  speedPct = constrain((int)cal::loadSpeed(), (int)SPEED_MIN_PCT, 100);
  motion::scale = speedPct / 100.0f;
  store::begin();
  frameCount = store::loadPath(frames, MAX_FRAMES, sizeof(Frame));
  pathSaved = frameCount > 0;
  Serial.printf("Toc do %u%% | Lo trinh trong flash: %d diem%s\n", speedPct, frameCount,
                store::fsOk ? "" : " (LOI LittleFS)");

  Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN, I2C_FREQ_HZ);
  if (pca::begin())
    Serial.printf("PCA9685 OK (0x%02X, SDA=%u, SCL=%u)\n", PCA_ADDR, I2C_SDA_PIN, I2C_SCL_PIN);
  else
    reportI2C();
  float cur[NUM_SERVOS];
  uint8_t warm = comp::servoStartup(cur);
  for (uint8_t i = 0; i < NUM_SERVOS; i++) {
    motion::reset(i, cur[i]);
    targetAngle[i] = clampAngle(i, lroundf(cur[i]));
    if (fabsf(targetAngle[i] - cur[i]) > 1.0f)
      Serial.printf("%s dang o %.0f do, ngoai gioi han -> cham ve %d do\n", SERVOS[i].name, cur[i], targetAngle[i]);
  }
  motion::plan(targetAngle);
  if (warm) Serial.printf("%u servo dang giu goc cu -> giu nguyen tai cho\n", warm);
  else Serial.println(F("Servo da ve tu the park."));

  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_SSID, AP_PASS);
  Serial.printf("WiFi: %s / %s\nMo Chrome/Edge: http://%s\n", AP_SSID, AP_PASS,
                WiFi.softAPIP().toString().c_str());

  ws.onEvent(onWsEvent);
  server.addHandler(&ws);
  server.on("/", HTTP_GET, [](AsyncWebServerRequest* r) {
    r->send(200, "text/html", (const uint8_t*)INDEX_HTML, strlen_P(INDEX_HTML));
  });
  server.on("/ota", HTTP_GET, [](AsyncWebServerRequest* r) {
    int code = otaCheck(r);
    r->send(code, "text/plain", otaMsg);
  });
  server.on("/update", HTTP_POST, [](AsyncWebServerRequest* r) {
    if (otaDone) {
      r->send(200, "text/plain", "ok");
      uint32_t t = millis() + 1000;
      restartAt = t ? t : 1;
    } else {
      r->send(otaCode >= 400 ? otaCode : 400, "text/plain", otaCode >= 400 ? otaMsg : "nofile");
    }
  }, otaChunk);
  server.begin();
  Serial.println(F("San sang."));
}

void loop() {
  static String buf;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { handleCommand(buf, false); buf = ""; }
    else if (buf.length() < CMD_LEN) buf += c;
  }

  Cmd c;
  while (xQueueReceive(cmdQueue, &c, 0) == pdTRUE) handleCommand(String(c.s), true);

  watchPca();
  watchLink();
  watchOta();
  updatePlayback();
  updateMotion();
  if (pendId && !estopped && allReached()) { reply(pendId, "done"); pendId = 0; }
  savePending();

  static uint32_t lastPush = 0, lastClean = 0, lastLink = 0;
  if (parking && allReached()) { parking = false; notify("Da ve tu the park - co the tat nguon"); }
  if (millis() - lastLink >= LINK_PUSH_MS && ws.count() && ws.availableForWriteAll()) {
    lastLink = millis();
    ws.textAll(linkJson());
  }
  if (cfgDirty && ws.availableForWriteAll()) {
    cfgDirty = false;
    ws.textAll(configJson());
  }
  if (stateDirty && millis() - lastPush >= STATE_PUSH_MS && ws.availableForWriteAll()) {
    lastPush = millis(); stateDirty = false;
    ws.textAll(stateJson());
    lastMsg = "";
  }
  if (millis() - lastClean >= 1000) {
    lastClean = millis();    ws.cleanupClients();
  }
}
