// DI-MORA P2 Electronic Throttle Control (Teensy 3.2) -- 2026 RECONSTRUCTION.
//
// The 2018 ETC firmware was lost. This sketch implements the 2018 design intent (FSUK 2018
// ETC notice of intent / TSR report: driver throttle maps, clutch-less shift blips and cuts,
// software plausibility beside a hard-wired BSPD) on the 2026 board revision
// (hardware/etc-bspd/rev-2026). All safety logic lives in lib/etc_core (host-tested);
// this file is only the hardware glue.
//
//   1 kHz  read ADCs -> filter -> EtcController::step -> PWM / enable / SDC relay
//   CAN1 RX  0x0A2 GEAR_TORQUE_REQ (GCU), 0x0B8 ETC_CMD (dash/MCB/laptop), 0x0A1 GEAR_STATUS
//   CAN1 TX  0x0B0 ETC_STATUS 50 Hz, 0x0B1 ETC_SENSORS 50 Hz, 0x0B2 ETC_DIAG 10 Hz
//
// Fail-safe chain: MCU dead/reset -> pull-downs disable the H-bridge (spring closes the
// throttle) and drop K2 (shutdown circuit opens). The BSPD gates the H-bridge in hardware.
#include <Arduino.h>
#include <EEPROM.h>
#include <FlexCAN_T4.h>

#include "pins.h"
#include "dimora_signal.h"
#include "di_mora_p2_can1.h"
#include "etc_can.h"
#include "etc_core.h"

static const char* const FW_VERSION = "etc-2026.1";
static const bool MOTOR_INVERT = false;   // set if + duty closes the plate on the car (harness polarity)
static const int EEPROM_CAL_ADDR = 0;

FlexCAN_T4<CAN0, RX_SIZE_32, TX_SIZE_16> can;   // Teensy 3.2: one FlexCAN, pins 3/4
IntervalTimer controlTimer;
etc::EtcController ctl;

static volatile bool tick = false;
static dimora::Biquad fApps1, fApps2, fTps1, fTps2, fBse, fSa, fSb, fBat, fIs;
static etc::Inputs in;
static uint8_t cntStatus = 0, cntSensors = 0, cntDiag = 0;
static uint32_t lastStatus = 0, lastSensors = 0, lastDiag = 0, lastPrint = 0;
static uint32_t gcuSeenMs = 0;
static uint8_t gcuGear = 15;
static bool watchdogReset = false;

// ---------------------------------------------------------------- watchdog (MK20 WDOG, 1 kHz LPO)
static void watchdogBegin(uint32_t timeout_ms) {
  noInterrupts();
  WDOG_UNLOCK = WDOG_UNLOCK_SEQ1;
  WDOG_UNLOCK = WDOG_UNLOCK_SEQ2;
  __asm__ volatile("nop");
  __asm__ volatile("nop");
  WDOG_TOVALH = (uint16_t)(timeout_ms >> 16);
  WDOG_TOVALL = (uint16_t)(timeout_ms & 0xFFFF);
  WDOG_PRESC = 0;
  WDOG_STCTRLH = WDOG_STCTRLH_ALLOWUPDATE | WDOG_STCTRLH_WDOGEN;
  interrupts();
}

static void watchdogKick() {
  noInterrupts();
  WDOG_REFRESH = 0xA602;
  WDOG_REFRESH = 0xB480;
  interrupts();
}

// ---------------------------------------------------------------- I/O
static float adcV(int pin) { return analogRead(pin) * (etc::ADC_VREF / etc::ADC_FULL); }

static void readInputs() {
  in.now_ms = millis();
  in.apps1_v = fApps1.step(adcV(PIN_APPS1) * etc::SENSOR_DIV);
  in.apps2_v = fApps2.step(adcV(PIN_APPS2) * etc::SENSOR_DIV);
  in.tps1_v = fTps1.step(adcV(PIN_TPS1) * etc::SENSOR_DIV);
  in.tps2_v = fTps2.step(adcV(PIN_TPS2) * etc::SENSOR_DIV);
  in.bse_v = fBse.step(adcV(PIN_BSE) * etc::SENSOR_DIV);
  in.supply_a_v = fSa.step(adcV(PIN_SUPPLY_A) * etc::SENSOR_DIV);
  in.supply_b_v = fSb.step(adcV(PIN_SUPPLY_B) * etc::SENSOR_DIV);
  in.battery_v = fBat.step(adcV(PIN_VBAT) * etc::VBAT_DIV);
  const float isr = adcV(PIN_IS_R) * etc::SENSOR_DIV, isl = adcV(PIN_IS_L) * etc::SENSOR_DIV;
  in.motor_current_a = fIs.step((isr > isl ? isr : isl) * etc::IS_GAIN_A_PER_V);
  in.bspd_ok = digitalReadFast(PIN_BSPD_OK);
  // debounced CAL button (active low)
  static uint8_t hist = 0;
  hist = (uint8_t)((hist << 1) | (digitalReadFast(PIN_CAL_BTN) ? 0 : 1));
  if (hist == 0xFF) in.cal_button = true;
  if (hist == 0x00) in.cal_button = false;
}

static void applyOutputs(const etc::Outputs& o) {
  float duty = MOTOR_INVERT ? -o.duty : o.duty;
  if (!o.motor_enable) duty = 0.0f;
  const int full = 4095;
  const int r = duty > 0 ? (int)(duty * full) : 0;
  const int l = duty < 0 ? (int)(-duty * full) : 0;
  analogWrite(PIN_MOTOR_RPWM, r);
  analogWrite(PIN_MOTOR_LPWM, l);
  digitalWriteFast(PIN_MOTOR_EN, o.motor_enable ? HIGH : LOW);
  digitalWriteFast(PIN_SDC_OK, o.sdc_ok ? HIGH : LOW);
  digitalWriteFast(PIN_LED_FAULT, o.fault_led ? HIGH : LOW);
}

// ---------------------------------------------------------------- CAN
static void send(uint32_t id, const uint8_t* d, uint8_t len) {
  CAN_message_t m;
  m.id = id;
  m.len = len;
  memcpy(m.buf, d, len);
  can.write(m);
}

static void handleCan(const CAN_message_t& m) {
  const uint32_t now = millis();
  if (m.flags.extended) return;
  if (m.id == etc::can::ID_GEAR_TORQUE_REQ) {
    etc::can::TorqueReq c;
    if (etc::can::unpackTorqueReq(m.buf, m.len, &c))
      ctl.shiftRequest(c.kind, c.blip_pct, c.remaining_ms, c.shift_id, c.counter, now);
  } else if (m.id == etc::can::ID_ETC_CMD) {
    etc::can::EtcCmd c;
    if (etc::can::unpackEtcCmd(m.buf, m.len, &c)) ctl.command(c.map_select, c.cal_cmd, c.key, now);
  } else if (m.id == DI_MORA_P2_CAN1_GEAR_STATUS_FRAME_ID) {
    struct di_mora_p2_can1_gear_status_t gs;
    if (di_mora_p2_can1_gear_status_unpack(&gs, m.buf, m.len) == 0) { gcuGear = gs.gear; gcuSeenMs = now; }
  }
}

static void canTx(uint32_t now) {
  uint8_t d[8];
  if (now - lastStatus >= etc::can::PERIOD_STATUS_MS) {
    lastStatus = now;
    etc::can::packStatus(ctl, cntStatus++, d);
    send(etc::can::ID_ETC_STATUS, d, 8);
  }
  if (now - lastSensors >= etc::can::PERIOD_SENSORS_MS) {
    lastSensors = now;
    etc::can::packSensors(in, ctl.outputs().duty, cntSensors++, d);
    send(etc::can::ID_ETC_SENSORS, d, 8);
  }
  if (now - lastDiag >= etc::can::PERIOD_DIAG_MS) {
    lastDiag = now;
    etc::can::packDiag(in, ctl.calStep(), cntDiag++, d);
    send(etc::can::ID_ETC_DIAG, d, 8);
  }
}

// ---------------------------------------------------------------- calibration storage
static bool loadCalibration(etc::Calibration* c) {
  uint8_t blob[etc::CAL_BLOB_SIZE];
  for (int i = 0; i < etc::CAL_BLOB_SIZE; ++i) blob[i] = EEPROM.read(EEPROM_CAL_ADDR + i);
  return etc::calFromBlob(blob, c);
}

static void saveCalibration(const etc::Calibration& c) {
  uint8_t blob[etc::CAL_BLOB_SIZE];
  etc::calToBlob(c, blob);
  for (int i = 0; i < etc::CAL_BLOB_SIZE; ++i) EEPROM.update(EEPROM_CAL_ADDR + i, blob[i]);
}

static void onTick() { tick = true; }

// ---------------------------------------------------------------- setup / loop
void setup() {
  // outputs safe first (the board's pull-downs already hold them low)
  pinMode(PIN_MOTOR_EN, OUTPUT);
  digitalWriteFast(PIN_MOTOR_EN, LOW);
  pinMode(PIN_SDC_OK, OUTPUT);
  digitalWriteFast(PIN_SDC_OK, LOW);
  pinMode(PIN_MOTOR_RPWM, OUTPUT);
  pinMode(PIN_MOTOR_LPWM, OUTPUT);
  analogWriteResolution(12);
  analogWriteFrequency(PIN_MOTOR_RPWM, etc::PWM_FREQ_HZ);   // FTM0: also sets pin 6
  analogWrite(PIN_MOTOR_RPWM, 0);
  analogWrite(PIN_MOTOR_LPWM, 0);
  pinMode(PIN_LED_FAULT, OUTPUT);
  pinMode(PIN_LED_HEARTBEAT, OUTPUT);
  pinMode(PIN_BSPD_OK, INPUT);
  pinMode(PIN_CAL_BTN, INPUT_PULLUP);
  pinMode(PIN_CAN_STBY, OUTPUT);
  digitalWriteFast(PIN_CAN_STBY, LOW);

  watchdogReset = (RCM_SRS0 & RCM_SRS0_WDOG) != 0;
  analogReadResolution(12);
  analogReadAveraging(4);

  const float fs = 1e6f / etc::CONTROL_PERIOD_US;
  fApps1.design(150.0f, fs); fApps2.design(150.0f, fs);
  fTps1.design(250.0f, fs); fTps2.design(250.0f, fs);
  fBse.design(100.0f, fs);
  fSa.design(10.0f, fs); fSb.design(10.0f, fs); fBat.design(10.0f, fs);
  fIs.design(50.0f, fs);

  Serial.begin(115200);

  etc::Calibration cal = etc::defaultCalibration();
  const bool calOk = loadCalibration(&cal);
  delay(5);
  const bool enterCal = digitalReadFast(PIN_CAL_BTN) == LOW;   // hold CAL at power-up

  can.begin();
  can.setBaudRate(500000);   // CAN1 (daq/spec/pinmap.yaml)

  ctl.begin(cal, calOk, watchdogReset, enterCal);
  watchdogBegin(50);         // 50 ms: a stuck loop drops MCU_EN and K2 through the reset
  controlTimer.begin(onTick, etc::CONTROL_PERIOD_US);
}

void loop() {
  CAN_message_t m;
  while (can.read(m)) handleCan(m);

  if (!tick) return;
  tick = false;
  readInputs();
  const etc::Outputs& o = ctl.step(in);
  applyOutputs(o);
  watchdogKick();

  const uint32_t now = in.now_ms;
  canTx(now);
  if (ctl.calibrationDirty() && ctl.state() == etc::ST_CAL) {
    saveCalibration(ctl.calibration());
    ctl.clearCalibrationDirty();
  }
  digitalWriteFast(PIN_LED_HEARTBEAT, ((now / (ctl.state() == etc::ST_RUN ? 500 : 100)) & 1) ? HIGH : LOW);

  if (Serial.dtr() && now - lastPrint >= 200) {
    lastPrint = now;
    Serial.printf("%s st=%u flt=0x%04x ped=%.1f tgt=%.1f pos=%.1f duty=%.2f I=%.2fA map=%s cal=%u gear=%u gcu=%s\n",
                  FW_VERSION, ctl.state(), ctl.faults(), ctl.pedal(), ctl.target(), ctl.position(), o.duty,
                  in.motor_current_a, etc::MAP_NAMES[ctl.mapIndex()], ctl.calStep(), gcuGear,
                  (now - gcuSeenMs) < 500 ? "ok" : "--");
  }
}
