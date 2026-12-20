#pragma once
#include <Arduino.h>

struct ServoConfig {
  const char* name;
  uint8_t pcaCh;
  uint8_t minAngle;
  uint8_t maxAngle;
  uint8_t homeAngle;
  uint16_t minPulseUs;
  uint16_t maxPulseUs;
  float maxVel;
  float maxAcc;
};

constexpr uint8_t NUM_SERVOS = 6;
enum { CH_BASE = 0, CH_SHOULDER, CH_ELBOW, CH_WPITCH, CH_WROLL, CH_GRIPPER };

constexpr ServoConfig SERVO_DEFAULTS[NUM_SERVOS] = {
  {"base",           0,  10, 180,   90, 2930,  400,  90, 300},
  {"shoulder",       1,   0,  90,   90,  550, 2910,  60, 200},
  {"elbow",          2,   0, 124,   90,  400, 2600,  80, 300},
  {"wrist_pitch",    3,  10, 170,   90,  500, 2400, 120, 600},
  {"wrist_roll",     5,   0, 180,   90,  500, 2400, 150, 800},
  {"gripper",        4,  30, 120,   75,  500, 2400, 150, 800},
};

static ServoConfig SERVOS[NUM_SERVOS] = {
  SERVO_DEFAULTS[0], SERVO_DEFAULTS[1], SERVO_DEFAULTS[2],
  SERVO_DEFAULTS[3], SERVO_DEFAULTS[4], SERVO_DEFAULTS[5],
};

constexpr uint8_t PARK_DEFAULTS[NUM_SERVOS] = {90, 72, 34, 90, 90, 75};
static uint8_t PARK[NUM_SERVOS] = {
  PARK_DEFAULTS[0], PARK_DEFAULTS[1], PARK_DEFAULTS[2],
  PARK_DEFAULTS[3], PARK_DEFAULTS[4], PARK_DEFAULTS[5],
};

constexpr uint8_t  PCA_ADDR     = 0x40;
constexpr uint8_t  I2C_SDA_PIN  = 21;
constexpr uint8_t  I2C_SCL_PIN  = 22;
constexpr uint32_t I2C_FREQ_HZ  = 100000;
constexpr float    PCA_OSC_HZ   = 25000000.0f;

constexpr uint8_t ATTACH_ORDER[NUM_SERVOS] = {CH_GRIPPER, CH_WROLL, CH_WPITCH, CH_ELBOW, CH_SHOULDER, CH_BASE};
constexpr uint16_t ATTACH_DELAY_MS = 400;

constexpr uint32_t SERVO_FREQ_HZ = 50;
constexpr float    RAW_MIN_US = 400.0f;
constexpr float    RAW_MAX_US = 2800.0f;
constexpr float    CAL_PULSE_MAX_US = 3000.0f;
constexpr uint8_t  CAL_REV          = 3;
constexpr uint16_t MOTION_TICK_MS = 20;
constexpr uint16_t STATE_PUSH_MS = 30;

constexpr int   JOG_DEG = 2;
constexpr float JOG_MM  = 5.0f;
constexpr int   JOG_TICK_MS = 40;

constexpr uint8_t SPEED_MIN_PCT = 10;
constexpr float   FLOOR_Z_MM    = 10.0f;
constexpr uint16_t FLOOR_SIM_TICKS = 3000;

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
constexpr float ELBOW_ZERO    = 124.4f, ELBOW_DIR    = 1.0f;
constexpr float WPITCH_ZERO   = 90.0f, WPITCH_DIR   = 1.0f;
constexpr float BASE_ZERO     = 90.0f, BASE_DIR     = -1.0f;
constexpr float WROLL_ZERO    = 90.0f, WROLL_DIR    = 1.0f;
constexpr float GO_PITCH      = -90.0f;
constexpr float GO_PITCH_MIN  = -110.0f, GO_PITCH_MAX = -40.0f;
constexpr uint8_t CMD_LEN     = 64;
