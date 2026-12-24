#pragma once
#include <Arduino.h>

struct ServoConfig {
  const char* name;
  uint8_t pcaCh;
  float minAngle;
  float maxAngle;
  float homeAngle;
  uint16_t minPulseUs;
  uint16_t maxPulseUs;
  float maxVel;
  float maxAcc;
};

constexpr uint8_t NUM_SERVOS = 6;
enum { CH_BASE = 0, CH_SHOULDER, CH_ELBOW, CH_WPITCH, CH_WROLL, CH_GRIPPER };

constexpr float usToDeg(float us, float us0, float us180) { return (us - us0) * 180.0f / (us180 - us0); }
constexpr float usPerDeg(float us0, float us180) { return (us180 > us0 ? us180 - us0 : us0 - us180) / 180.0f; }

constexpr ServoConfig byPulse(const char* name, uint8_t ch, float loUs, float hiUs, float homeUs, float us0, float us180,
                              float usPerS, float usPerS2) {
  return {name, ch, usToDeg(us180 > us0 ? loUs : hiUs, us0, us180), usToDeg(us180 > us0 ? hiUs : loUs, us0, us180),
          usToDeg(homeUs, us0, us180), (uint16_t)us0, (uint16_t)us180, usPerS / usPerDeg(us0, us180),
          usPerS2 / usPerDeg(us0, us180)};
}

constexpr ServoConfig SERVO_DEFAULTS[NUM_SERVOS] = {
  byPulse("base",        0, 400, 2789, 1665, 2930,  400, 1265,  4217),
  byPulse("shoulder",    1, 550, 1730, 1730,  550, 2910,  787,  2622),
  byPulse("elbow",       2, 400, 1900, 1498,  400, 2595,  976,  3658),
  byPulse("wrist_pitch", 3, 606, 2294, 1450,  500, 2400, 1267,  6333),
  byPulse("wrist_roll",  4, 400, 2800, 1700,  500, 2900, 2000, 10667),
  byPulse("gripper",     5, 817, 1767, 1292,  500, 2400, 1583,  8444),
};

static ServoConfig SERVOS[NUM_SERVOS] = {
  SERVO_DEFAULTS[0], SERVO_DEFAULTS[1], SERVO_DEFAULTS[2],
  SERVO_DEFAULTS[3], SERVO_DEFAULTS[4], SERVO_DEFAULTS[5],
};

constexpr uint16_t PARK_US[NUM_SERVOS] = {1665, 1500, 820, 1450, 1700, 1292};
constexpr float parkDefault(uint8_t i) {
  return usToDeg(PARK_US[i], SERVO_DEFAULTS[i].minPulseUs, SERVO_DEFAULTS[i].maxPulseUs);
}
static float PARK[NUM_SERVOS] = {
  parkDefault(0), parkDefault(1), parkDefault(2), parkDefault(3), parkDefault(4), parkDefault(5),
};

inline float usAt(uint8_t i, float angle) {
  return SERVOS[i].minPulseUs + ((float)SERVOS[i].maxPulseUs - SERVOS[i].minPulseUs) * angle / 180.0f;
}
inline float degAt(uint8_t i, float us) { return usToDeg(us, SERVOS[i].minPulseUs, SERVOS[i].maxPulseUs); }
inline float usRate(uint8_t i) { return usPerDeg(SERVOS[i].minPulseUs, SERVOS[i].maxPulseUs); }

constexpr uint8_t  PCA_ADDR     = 0x40;
#if defined(CONFIG_IDF_TARGET_ESP32S3)
constexpr uint8_t  I2C_SDA_PIN  = 8;
constexpr uint8_t  I2C_SCL_PIN  = 9;
#else
constexpr uint8_t  I2C_SDA_PIN  = 21;
constexpr uint8_t  I2C_SCL_PIN  = 22;
#endif
constexpr uint32_t I2C_FREQ_HZ  = 100000;
constexpr float    PCA_OSC_HZ   = 25000000.0f;

constexpr uint8_t ATTACH_ORDER[NUM_SERVOS] = {CH_GRIPPER, CH_WROLL, CH_WPITCH, CH_ELBOW, CH_SHOULDER, CH_BASE};
constexpr uint16_t ATTACH_DELAY_MS = 400;

constexpr uint32_t SERVO_FREQ_HZ = 50;
constexpr float    RAW_MIN_US = 400.0f;
constexpr float    RAW_MAX_US = 2800.0f;
constexpr float    CAL_PULSE_MAX_US = 3000.0f;
constexpr uint8_t  CAL_REV          = 4;
constexpr uint16_t MOTION_TICK_MS = 20;
constexpr uint8_t  OUT_TICK_MS    = 5;
constexpr uint8_t  OUT_CATCHUP_MS = 100;
constexpr uint8_t  SMOOTH_MS      = 160;
constexpr uint8_t  SMOOTH_TICKS   = SMOOTH_MS / OUT_TICK_MS;
constexpr uint8_t  PULSE_SLOT_MS  = 22;
constexpr uint16_t BASE_SETTLE_MS = 800;
constexpr uint16_t BASE_HALF_MS   = 160;
constexpr uint16_t BASE_QUARTER_MS = 480;
constexpr uint8_t  BASE_NEAR_DEG  = 6;
constexpr uint8_t  BASE_EDGE_DEG  = 20;
constexpr uint8_t  CALM_DEFAULT   = 1;
constexpr uint16_t STATE_PUSH_MS = 30;

constexpr int   JOG_US = 30;
constexpr float JOG_LEAD_US = 100.0f;
constexpr float JOG_MM  = 5.0f;
constexpr int   JOG_TICK_MS = 40;

constexpr uint8_t SPEED_MIN_PCT = 10;
constexpr float   FLOOR_Z_MM    = 10.0f;
constexpr uint8_t FLOOR_GUARD   = 0;
constexpr uint16_t FLOOR_SIM_TICKS = 12000;

constexpr const char* AP_SSID = "RobotArm";
constexpr const char* AP_PASS = "12345678";
constexpr const char* OTA_PASS = "2712";
constexpr uint8_t  OTA_MAX_TRIES = 5;
constexpr uint32_t OTA_LOCK_MS   = 60000;
constexpr uint32_t OTA_IDLE_MS   = 10000;
constexpr uint16_t LINK_TIMEOUT_MS = 2000;
constexpr uint16_t LINK_PUSH_MS    = 1000;

constexpr float L0_BASE_HEIGHT = 65.6f;
constexpr float L1_UPPER_ARM   = 100.1f;
constexpr float L2_FOREARM     = 124.9f;
constexpr float L3_HAND        = 103.0f;
constexpr float L3_JAW_TIP     = 126.0f;
constexpr float GRIP_OFFSET_Y  = 9.3f;

constexpr float MASS_UPPER_ARM_G = 40.0f;
constexpr float MASS_ELBOW_G     = 55.0f;
constexpr float MASS_FOREARM_G   = 40.0f;
constexpr float MASS_WRIST_G     = 13.0f;
constexpr float MASS_HAND_G      = 60.0f;
constexpr float HAND_COM_MM      = 45.0f;

constexpr float SHOULDER_ZERO = 0.0f,  SHOULDER_DIR = 1.0f;
constexpr float ELBOW_ZERO    = 123.0f, ELBOW_DIR    = 1.0f;
constexpr float WPITCH_ZERO   = 90.0f, WPITCH_DIR   = 1.0f;
constexpr float BASE_ZERO     = 90.0f, BASE_DIR     = -1.0f;
constexpr float WROLL_ZERO    = 90.0f, WROLL_DIR    = 1.0f;
constexpr float GO_PITCH      = -90.0f;
constexpr float GO_PITCH_MIN  = -110.0f, GO_PITCH_MAX = -40.0f;
constexpr uint8_t CMD_LEN     = 64;
