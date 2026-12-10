// DI-MORA P2 wheel sensor node (Teensy 3.2) -- 2026 RECONSTRUCTION.
//
// The 2018 firmware for this board was lost; only the AMG8833 bench prototype
// survives (daq/legacy-2018/tyre-thermal). This sketch implements the 2018
// design intent (TSR report p.24-28): wheel speed (slip), suspension position
// (roll, dive, set-up), tyre temperature (inner/middle/outer) and brake disc
// temperature (fade, bias), published on CAN1.
//
//   CAN1 frames (see daq/spec/protocol.md):
//     0x200 + corner  WHEEL_FAST   100 Hz  wheel speed, damper pos/vel, status
//     0x210 + corner  WHEEL_TYRE    10 Hz  tyre inner/middle/outer/max
//     0x220 + corner  WHEEL_BRAKE   10 Hz  brake disc temp, sensor temps, status
//   corner = 0 FL, 1 FR, 2 RL, 3 RR from the BOARD_ID jumpers.
#include <Arduino.h>
#include <Wire.h>
#include <FlexCAN_T4.h>
#include <Adafruit_AMG88xx.h>

#include "pins.h"
#include "ir_brake.h"
#include "dimora_signal.h"
#include "di_mora_p2_can1.h"

// ---------------------------------------------------------------- configuration (2026 assumptions)
static const uint8_t TRIGGER_TEETH = 12;          // teeth seen by the Hall sensor per wheel turn
static const float DAMPER_STROKE_MM = 75.0f;      // linear pot electrical stroke
static const float DAMPER_ZERO_COUNTS = 0.0f;     // ADC counts at full droop (calibrate per corner)
static const uint16_t DAMPER_RAW_MIN = 40;        // below/above = open or shorted pot
static const uint16_t DAMPER_RAW_MAX = 4055;
static const float DAMPER_FS_HZ = 1000.0f;        // ADC sample rate
static const float DAMPER_FC_HZ = 25.0f;          // position low-pass cut-off
static const float DAMPER_VEL_FC_HZ = 15.0f;      // velocity low-pass cut-off

static const uint32_t FAST_PERIOD_MS = 10;        // 100 Hz
static const uint32_t SLOW_PERIOD_MS = 100;       // 10 Hz (Grid-EYE frame rate)
static const float TYRE_SATURATION_C = 99.5f;     // AMG8834 (low gain) object range -20..100 C (harness/README.md)

static const char* const CORNER_NAMES[4] = {"FL", "FR", "RL", "RR"};

// ---------------------------------------------------------------- state
FlexCAN_T4<CAN0, RX_SIZE_16, TX_SIZE_32> can;  // Teensy 3.2 has one FlexCAN (pins 3/4)
Adafruit_AMG88xx amg;
BrakeIr brakeIr;
IntervalTimer adcTimer;

static uint8_t corner = 0;
static bool amgOk = false;

static dimora::HallSpeed hall(TRIGGER_TEETH);
static volatile uint32_t hallEdges = 0;

static dimora::Biquad damperLpf;
static dimora::Biquad damperVelLpf;
static volatile float damperPosMm = 0.0f;
static volatile float damperVelMmS = 0.0f;
static volatile uint16_t damperRaw = 0;

static float amgPixels[64];
static dimora::TyreBands tyre = {0, 0, 0, 0, false};
static float brakeDiscC = 0.0f, brakeDieC = 0.0f, amgThermistorC = 0.0f;
static bool brakeOk = false;
static uint8_t fastCounter = 0, brakeCounter = 0;
static uint8_t resetFlag = 0;

// ---------------------------------------------------------------- ISRs
static void onHallEdge() {
  hall.edge(micros());
  hallEdges++;
}

// 1 kHz: damper ADC sample, position low-pass, velocity by differentiation.
static void onAdcTick() {
  static float lastPos = 0.0f;
  static bool first = true;
  const uint16_t raw = analogRead(PIN_DAMPER_POS);
  damperRaw = raw;
  const float mm = ((float)raw - DAMPER_ZERO_COUNTS) * (DAMPER_STROKE_MM / 4095.0f);
  const float pos = damperLpf.step(mm);
  if (first) { lastPos = pos; first = false; }
  const float vel = damperVelLpf.step((pos - lastPos) * DAMPER_FS_HZ);
  lastPos = pos;
  damperPosMm = pos;
  damperVelMmS = vel;
}

// ---------------------------------------------------------------- helpers
static uint8_t readCornerId() {
  pinMode(PIN_BOARD_ID0, INPUT_PULLUP);
  pinMode(PIN_BOARD_ID1, INPUT_PULLUP);
  delay(2);
  const uint8_t id0 = !digitalRead(PIN_BOARD_ID0);
  const uint8_t id1 = !digitalRead(PIN_BOARD_ID1);
  return (uint8_t)((id1 << 1) | id0);
}

static void sendFrame(uint16_t id, const uint8_t* data, uint8_t len) {
  CAN_message_t m;
  m.id = id;
  m.len = len;
  m.flags.extended = 0;
  memcpy(m.buf, data, len);
  can.write(m);
}

static uint8_t statusBits(uint32_t nowUs) {
  uint8_t s = 0;
  if (hall.speed(nowUs) == 0.0f) s |= 0x01;
  const uint16_t raw = damperRaw;
  if (raw < DAMPER_RAW_MIN || raw > DAMPER_RAW_MAX) s |= 0x02;
  if (!amgOk) s |= 0x04;
  if (!brakeOk) s |= 0x08;
  if (brakeIr.type() == BrakeIr::MLX90614) s |= 0x10;
  s |= resetFlag;
  if (tyre.saturated) s |= 0x40;
  return s;
}

// All four corners share one layout; the FL pack functions are used for every
// corner and the frame ID is offset by the corner number.
static void sendFast() {
  noInterrupts();
  const uint32_t nowUs = micros();
  const float w = hall.speed(nowUs);
  interrupts();
  di_mora_p2_can1_wheel_fast_fl_t msg;
  msg.wheel_speed = di_mora_p2_can1_wheel_fast_fl_wheel_speed_encode(w);
  msg.damper_pos = di_mora_p2_can1_wheel_fast_fl_damper_pos_encode(damperPosMm < 0 ? 0 : damperPosMm);
  msg.damper_vel = di_mora_p2_can1_wheel_fast_fl_damper_vel_encode(damperVelMmS);
  msg.status = statusBits(nowUs);
  msg.counter = fastCounter++;
  uint8_t buf[8];
  di_mora_p2_can1_wheel_fast_fl_pack(buf, &msg, sizeof(buf));
  sendFrame(DI_MORA_P2_CAN1_WHEEL_FAST_FL_FRAME_ID + corner, buf, 8);
}

static void sendSlow() {
  uint8_t buf[8];
  di_mora_p2_can1_wheel_tyre_fl_t t;
  t.tyre_inner = di_mora_p2_can1_wheel_tyre_fl_tyre_inner_encode(tyre.inner);
  t.tyre_middle = di_mora_p2_can1_wheel_tyre_fl_tyre_middle_encode(tyre.middle);
  t.tyre_outer = di_mora_p2_can1_wheel_tyre_fl_tyre_outer_encode(tyre.outer);
  t.tyre_max = di_mora_p2_can1_wheel_tyre_fl_tyre_max_encode(tyre.max);
  di_mora_p2_can1_wheel_tyre_fl_pack(buf, &t, sizeof(buf));
  sendFrame(DI_MORA_P2_CAN1_WHEEL_TYRE_FL_FRAME_ID + corner, buf, 8);

  di_mora_p2_can1_wheel_brake_fl_t b;
  b.brake_disc_temp = di_mora_p2_can1_wheel_brake_fl_brake_disc_temp_encode(brakeDiscC);
  b.brake_sensor_temp = di_mora_p2_can1_wheel_brake_fl_brake_sensor_temp_encode(brakeDieC);
  b.tyre_sensor_temp = di_mora_p2_can1_wheel_brake_fl_tyre_sensor_temp_encode(amgThermistorC);
  b.status = statusBits(micros());
  b.counter = brakeCounter++;
  di_mora_p2_can1_wheel_brake_fl_pack(buf, &b, sizeof(buf));
  sendFrame(DI_MORA_P2_CAN1_WHEEL_BRAKE_FL_FRAME_ID + corner, buf, 8);
}

static void readSlowSensors() {
  if (amgOk) {
    amg.readPixels(amgPixels);
    amgThermistorC = amg.readThermistor();
    // Right-hand corners: column 0 looks at the inboard shoulder (mirror-image brackets).
    const bool inboardIsCol0 = (corner == 1 || corner == 3);
    tyre = dimora::tyreBands(amgPixels, inboardIsCol0, 2, 5, 0, 7, TYRE_SATURATION_C);
  }
  brakeOk = brakeIr.read(&brakeDiscC, &brakeDieC);
}

// ---------------------------------------------------------------- setup / loop
void setup() {
  pinMode(PIN_LED_HEARTBEAT, OUTPUT);
  pinMode(PIN_LED_STATUS, OUTPUT);
  pinMode(PIN_CAN_STBY, OUTPUT);
  digitalWrite(PIN_CAN_STBY, LOW);  // transceiver on
  Serial.begin(115200);

  resetFlag = (RCM_SRS0 & RCM_SRS0_POR) ? 0 : 0x20;
  corner = readCornerId();

  analogReadResolution(CFG_ADC_BITS);
  analogReadAveraging(4);
  damperLpf.design(DAMPER_FC_HZ, DAMPER_FS_HZ);
  damperVelLpf.design(DAMPER_VEL_FC_HZ, DAMPER_FS_HZ);

  Wire.setSDA(PIN_I2C_SDA);
  Wire.setSCL(PIN_I2C_SCL);
  Wire.begin();
  Wire.setClock(400000);
  amgOk = amg.begin(CFG_AMG8833_ADDR, &Wire);
  brakeIr.begin(Wire, CFG_BRAKE_IR_ADDR, CFG_BRAKE_IR_ALT_ADDR);

  can.begin();
  can.setBaudRate(CFG_CAN1_BITRATE);

  pinMode(PIN_WHEEL_SPEED, INPUT);  // external pull-up + Schmitt buffer on the board
  attachInterrupt(digitalPinToInterrupt(PIN_WHEEL_SPEED), onHallEdge, FALLING);
  adcTimer.begin(onAdcTick, (unsigned int)(1e6f / DAMPER_FS_HZ));

  Serial.printf("DI-MORA P2 wheel node %s (2026 reconstruction) GridEYE=%d brakeIR=%d\n",
                CORNER_NAMES[corner], amgOk, (int)brakeIr.type());
}

void loop() {
  static elapsedMillis fastTimer, slowTimer, ledTimer;
  can.events();

  if (fastTimer >= FAST_PERIOD_MS) {
    fastTimer -= FAST_PERIOD_MS;
    sendFast();
  }
  if (slowTimer >= SLOW_PERIOD_MS) {
    slowTimer -= SLOW_PERIOD_MS;
    readSlowSensors();  // ~3.5 ms of I2C; the damper ADC keeps running in its timer ISR
    sendSlow();
  }
  if (ledTimer >= 500) {
    ledTimer = 0;
    digitalWrite(PIN_LED_HEARTBEAT, !digitalRead(PIN_LED_HEARTBEAT));
    digitalWrite(PIN_LED_STATUS, (amgOk && brakeIr.type() != BrakeIr::NONE) ? HIGH : LOW);
  }
}
