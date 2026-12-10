// DI-MORA P2 clutch control unit (CCU), Teensy 3.2 -- 2026 ADDITION (clutch-by-wire), not built or tested.
//
// The 2018 car had no clutch-by-wire. This sketch is hardware glue around clutch_core (lib/clutch_core), which
// holds all the logic and is unit-tested on the host:
//
//   1 kHz tick: ADC -> Supervisor (paddle, launch, anti-stall, GCU assist, fail-safes) -> position loop
//               -> sign-magnitude PWM on the H-bridge
//   CAN1 rx: GEAR_REQ 0x0A0 (dash: CAN paddle, launch arm), GEAR_STATUS 0x0A1 (gear), ENGINE_FAST 0x0A4 (rpm),
//            CLUTCH_REQ 0x0A5 (GCU), CCU_CMD 0x0A8 (calibration, launch mode), DASH_DISPLAY 0x400 (rpm fallback),
//            DASH_DISPLAY2 0x401 (vehicle speed)
//   CAN1 tx: CCU_STATUS 0x0A6 (50 Hz), CCU_DIAG 0x0A7 (10 Hz)
#include <Arduino.h>
#include <EEPROM.h>
#include <FlexCAN_T4.h>
#include <math.h>

#include "ccu_can.h"
#include "clutch_config.h"
#include "clutch_supervisor.h"
#include "di_mora_p2_can1.h"
#include "pins.h"

using namespace clutch;

static Config cfg = default_config();
static Calibration cal = nominal_calibration();
static Supervisor* sup = nullptr;
static FlexCAN_T4<CAN0, RX_SIZE_16, TX_SIZE_16> can0;

static Inputs in{};
static Outputs out{};
static uint8_t statusCounter = 0, diagCounter = 0;
static bool fastRpmSeen = false;
static uint32_t fastRpmMs = 0;

static float iZeroV = I_ZERO_V;  // current-sensor zero at the pin, measured at power-up

static inline float adcVolts(uint8_t pin) { return analogRead(pin) * (ADC_VREF / ADC_FS); }

// ACS724 zero (ratiometric to its 5 V, plus offset drift): average with the bridge off; keep the nominal value if
// the reading is implausible (sensor missing or a current flowing -- the supervisor's current checks still apply).
static void currentAutoZero() {
  float sum = 0.0f;
  for (int k = 0; k < 64; k++) {
    sum += adcVolts(PIN_I_MOTOR);
    delayMicroseconds(100);
  }
  const float z = sum / 64.0f;
  if (fabsf(z - I_ZERO_V) <= I_ZERO_TOL_V) iZeroV = z;
}

// ---------------------------------------------------------------- watchdog (MK20 WDOG, LPO 1 kHz)
static void watchdogStart(uint16_t ms) {
  noInterrupts();
  WDOG_UNLOCK = WDOG_UNLOCK_SEQ1;
  WDOG_UNLOCK = WDOG_UNLOCK_SEQ2;
  __asm__ volatile("nop");
  __asm__ volatile("nop");
  WDOG_TOVALH = 0;
  WDOG_TOVALL = ms;
  WDOG_PRESC = 0;
  WDOG_STCTRLH = WDOG_STCTRLH_ALLOWUPDATE | WDOG_STCTRLH_WDOGEN | WDOG_STCTRLH_WAITEN | WDOG_STCTRLH_STOPEN;
  interrupts();
}
static void watchdogKick() {
  noInterrupts();
  WDOG_REFRESH = 0xA602;
  WDOG_REFRESH = 0xB480;
  interrupts();
}

// ---------------------------------------------------------------- calibration in EEPROM
struct CalRecord {
  uint32_t magic;
  Calibration cal;
  uint8_t crc;
};
constexpr uint32_t CAL_MAGIC = 0xCC0C2026;
constexpr int CAL_ADDR = 0;

static uint8_t crc8(const uint8_t* p, size_t n) {
  uint8_t c = 0xFF;
  while (n--) {
    c ^= *p++;
    for (int b = 0; b < 8; b++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x31) : (uint8_t)(c << 1);
  }
  return c;
}
static bool loadCalibration(Calibration& k) {
  CalRecord r;
  EEPROM.get(CAL_ADDR, r);
  if (r.magic != CAL_MAGIC || r.crc != crc8((const uint8_t*)&r.cal, sizeof r.cal)) return false;
  if (!calibration_ok(cfg, r.cal)) return false;
  k = r.cal;
  k.valid = true;
  return true;
}
static void saveCalibration(const Calibration& k) {
  CalRecord r;
  r.magic = CAL_MAGIC;
  r.cal = k;
  r.crc = crc8((const uint8_t*)&r.cal, sizeof r.cal);
  EEPROM.put(CAL_ADDR, r);
}

// ---------------------------------------------------------------- bridge
static void bridgeOff() {
  digitalWriteFast(PIN_DRV_EN, LOW);
  analogWrite(PIN_PWM_A, 0);
  analogWrite(PIN_PWM_B, 0);
}

// Sign-magnitude: one half switches, the other holds its low side on. EN is low while parked so the clutch
// spring returns the actuator freely (no dynamic braking against the spring).
static void applyBridge(const Outputs& o, bool parked) {
  if (!o.bridge_en || parked) {
    bridgeOff();
    return;
  }
  const float d = o.duty;
  const int a = d > 0.0f ? (int)(d * 4095.0f) : 0;
  const int b = d < 0.0f ? (int)(-d * 4095.0f) : 0;
  analogWrite(PIN_PWM_A, a);
  analogWrite(PIN_PWM_B, b);
  digitalWriteFast(PIN_DRV_EN, HIGH);
}

// ---------------------------------------------------------------- CAN
static void sendFrame(uint32_t id, const uint8_t* d, uint8_t len) {
  CAN_message_t m;
  m.id = id;
  m.len = len;
  memcpy(m.buf, d, len);
  can0.write(m);
}

static void canReceive(uint32_t now) {
  CAN_message_t m;
  while (can0.read(m)) {
    switch (m.id) {
      case can::GEAR_REQ_ID: {
        di_mora_p2_can1_gear_req_t r;
        if (di_mora_p2_can1_gear_req_unpack(&r, m.buf, m.len) == 0) {
          in.gear_req_seen = true;
          in.gear_req_rx_ms = now;
          in.can_paddle_pct = di_mora_p2_can1_gear_req_clutch_paddle_decode(r.clutch_paddle);
          in.launch_arm = r.launch_arm != 0;
        }
        break;
      }
      case can::GEAR_STATUS_ID: {
        di_mora_p2_can1_gear_status_t r;
        if (di_mora_p2_can1_gear_status_unpack(&r, m.buf, m.len) == 0) {
          in.gear_seen = true;
          in.gear_rx_ms = now;
          in.gear = r.gear;
        }
        break;
      }
      case can::ENGINE_FAST_ID: {
        di_mora_p2_can1_engine_fast_t r;
        if (di_mora_p2_can1_engine_fast_unpack(&r, m.buf, m.len) == 0) {
          in.rpm_seen = true;
          in.rpm_rx_ms = now;
          in.rpm = r.engine_speed;
          fastRpmSeen = true;
          fastRpmMs = now;
        }
        break;
      }
      case can::DASH_DISPLAY_ID: {
        // 20 Hz fallback, used only when ENGINE_FAST is absent (the 100 ms staleness limit still applies)
        di_mora_p2_can1_dash_display_t r;
        if ((!fastRpmSeen || (uint32_t)(now - fastRpmMs) > 30) &&
            di_mora_p2_can1_dash_display_unpack(&r, m.buf, m.len) == 0) {
          in.rpm_seen = true;
          in.rpm_rx_ms = now;
          in.rpm = r.engine_speed;
        }
        break;
      }
      case can::DASH_DISPLAY2_ID: {
        di_mora_p2_can1_dash_display2_t r;
        if (di_mora_p2_can1_dash_display2_unpack(&r, m.buf, m.len) == 0) {
          in.speed_seen = true;
          in.speed_rx_ms = now;
          in.speed_kmh = di_mora_p2_can1_dash_display2_vehicle_speed_decode(r.vehicle_speed);
        }
        break;
      }
      case can::CLUTCH_REQ_ID: {
        can::ClutchReq q;
        if (can::unpack(q, m.buf, m.len)) {
          in.creq_seen = true;
          in.creq_rx_ms = now;
          in.creq = (ClutchRequest)q.request;
          in.creq_hold_ms = q.hold_ms;
        }
        break;
      }
      case can::CCU_CMD_ID: {
        can::CcuCmd c;
        if (can::unpack(c, m.buf, m.len)) {
          in.cmd_new = true;
          in.cal_command = (CalCommand)c.cal_command;
          in.launch_mode = (LaunchMode)c.launch_mode;
          in.cmd_bite_pct = c.bite_pct;
          in.cal_key = c.cal_key;
        }
        break;
      }
      default:
        break;
    }
  }
}

static void sendStatus() {
  can::CcuStatus s;
  s.position_pct = out.pos_pct;
  s.target_pct = out.target_pct;
  s.state = (uint8_t)out.state;
  s.source = (uint8_t)out.source;
  s.current_a = out.i_a;
  s.faults = out.faults;
  s.counter = statusCounter++;
  s.bite_pct = out.bite_pct;
  uint8_t d[can::CCU_STATUS_DLC];
  can::pack(s, d);
  sendFrame(can::CCU_STATUS_ID, d, sizeof d);
}

static void sendDiag() {
  can::CcuDiag g;
  g.v_pos = in.v_pos;
  g.v_pad = in.v_pad;
  g.v_sens = in.v_sens;
  g.v_bridge = in.v_bridge;
  g.duty_pct = 100.0f * out.duty;
  g.t_bridge_c = in.t_bridge_c;
  g.counter = diagCounter++;
  uint8_t d[can::CCU_DIAG_DLC];
  can::pack(g, d);
  sendFrame(can::CCU_DIAG_ID, d, sizeof d);
}

static float ntcCelsius(float v) {
  if (v <= 0.01f || v >= ADC_VREF - 0.01f) return 150.0f;  // open/short NTC reads hot: fail safe
  const float r = NTC_RPU * v / (ADC_VREF - v);
  return 1.0f / (logf(r / NTC_R25) / NTC_B + 1.0f / 298.15f) - 273.15f;
}

// ---------------------------------------------------------------- 1 kHz tick
static void tick(uint32_t now) {
  in.now_ms = now;
  in.i_motor_a = (adcVolts(PIN_I_MOTOR) - iZeroV) / I_V_PER_A;
  in.v_pos = adcVolts(PIN_POS) * K_SENS;
  in.v_pad = adcVolts(PIN_CLUTCH_PAD) * K_SENS;
  in.v_sens = adcVolts(PIN_SENS5) * K_SENS;
  in.v_bridge = adcVolts(PIN_VBRIDGE) * K_VBRIDGE;
  in.v12 = adcVolts(PIN_V12) * K_V12;
  in.t_bridge_c = ntcCelsius(adcVolts(PIN_NTC));
  in.gate_fault = digitalReadFast(PIN_DRV_FAULT) == LOW;

  sup->step(in, out);
  in.cmd_new = false;  // one tick per CCU_CMD frame
  applyBridge(out, sup->controller().parked());
  if (out.cal_save) saveCalibration(sup->calibration());

  if (now % 20 == 0) sendStatus();
  if (now % 100 == 50) sendDiag();

  digitalWriteFast(PIN_LED_HEARTBEAT, (now / 250) & 1);
  const uint16_t hard = fault::POS_RANGE | fault::OVER_CURRENT | fault::BRIDGE_SUPPLY | fault::OVER_TEMP;
  digitalWriteFast(PIN_LED_FAULT, (out.faults & hard) ? HIGH : LOW);
}

void setup() {
  pinMode(PIN_DRV_EN, OUTPUT);
  pinMode(PIN_PWM_A, OUTPUT);
  pinMode(PIN_PWM_B, OUTPUT);
  bridgeOff();
  pinMode(PIN_DRV_FAULT, INPUT_PULLUP);
  pinMode(PIN_CAN_STBY, OUTPUT);
  digitalWriteFast(PIN_CAN_STBY, LOW);
  pinMode(PIN_LED_HEARTBEAT, OUTPUT);
  pinMode(PIN_LED_FAULT, OUTPUT);

  analogReadResolution(12);
  analogReadAveraging(1);
  analogWriteResolution(12);
  analogWriteFrequency(PIN_PWM_A, PWM_HZ);  // FTM0: pins 5 and 6 share the timer
  delay(5);  // ACS724 power-on settling
  currentAutoZero();
  in.watchdog_reset = (RCM_SRS0 & RCM_SRS0_WDOG) != 0;

  loadCalibration(cal);  // nominal values (valid = false, fault bit9) if there is no good record
  static Supervisor s(cfg, cal);
  sup = &s;

  Serial.begin(115200);
  can0.begin();
  can0.setBaudRate(CAN1_BITRATE);
  watchdogStart(100);
}

void loop() {
  static uint32_t lastTick = 0;
  static elapsedMicros sinceTick;
  canReceive(lastTick);
  if (sinceTick >= 1000) {
    sinceTick -= 1000;
    const uint32_t now = ++lastTick;  // 1 ms tick counter, the time base for every CAN timestamp too
    tick(now);
    watchdogKick();
  }
}
