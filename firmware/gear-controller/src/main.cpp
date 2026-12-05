// DI-MORA P2 gear-shift controller (GCU), Teensy 3.2 -- 2026 RECONSTRUCTION.
//
// The 2018 GCU firmware and driver files are lost. What survives: the solenoid driver schematic
// image (Shift UP/DN -> 330R -> 4N35 -> IRFZ44N, 500 W 12->48 V boost, flyback diodes), the coil
// design (docs/solenoid) and "best shift delay 250 ms" (2018 blog). This sketch is hardware glue
// around gear_core (lib/gear_core), which holds all the logic and is unit-tested on the host.
//
//   1 kHz tick: ADC -> debounce/arbitrate -> gear decode -> ShiftController -> gates/opto
//   CAN1 rx: GEAR_REQ 0x0A0 (dash), DASH_DISPLAY 0x400 (RPM), DASH_DISPLAY2 0x401 (speed),
//            proposed ENGINE_FAST 0x0A4 (RPM, 100 Hz), proposed ETC_STATUS 0x0B0
//   CAN1 tx: GEAR_STATUS 0x0A1 (20 Hz + on change), proposed GEAR_TORQUE_REQ 0x0A2
//            (100 Hz in a shift, 10 Hz idle), proposed GCU_DIAG 0x0A3 (10 Hz)
#include <Arduino.h>
#include <FlexCAN_T4.h>

#include "can_proposed.h"
#include "di_mora_p2_can1.h"
#include "gear_config.h"
#include "gear_inputs.h"
#include "pins.h"
#include "shift_controller.h"

using namespace gear;

static Config cfg = default_config();
static ShiftController shift(cfg);
static GearDecoder decoder(cfg);
static RequestArbiter arbiter(cfg);
static Debouncer nswDeb(10);
static FlexCAN_T4<CAN0, RX_SIZE_16, TX_SIZE_16> can;

static Inputs in{};
static Outputs out{};
static GearReading gearRd{};
static CanGearReq canReq{};
static uint8_t canClutchRaw = 0;
static uint32_t canClutchMs = 0;
static proposed::EtcStatus etc{};
static uint32_t etcMs = 0;
static uint8_t txCounter = 0, tqCounter = 0, diagCounter = 0;
static uint8_t lastState = 0xFF, lastGear = 0xFF;
static float v12 = 0.0f;

static const uint8_t GATE_PINS[NUM_COILS] = {PIN_GATE_UP, PIN_GATE_DN, PIN_GATE_CLU, PIN_GATE_AUX};
static const uint8_t I_PINS[NUM_COILS] = {PIN_I_UP, PIN_I_DN, PIN_I_CLU, PIN_I_AUX};

static inline float adcVolts(uint8_t pin) { return analogRead(pin) * (ADC_VREF / ADC_FS); }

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

// ---------------------------------------------------------------- outputs
static void allOff() {
  digitalWriteFast(PIN_DRV_EN, LOW);
  for (uint8_t c = 0; c < NUM_COILS; c++) analogWrite(GATE_PINS[c], 0);
  digitalWriteFast(PIN_IGN_CUT, LOW);
}

static void applyOutputs(const Outputs& o) {
  for (uint8_t c = 0; c < NUM_COILS; c++) {
    const float d = o.duty[c];
    analogWrite(GATE_PINS[c], d <= 0.0f ? 0 : (d >= 1.0f ? 4096 : (int)(d * 4095.0f)));
  }
  digitalWriteFast(PIN_DRV_EN, o.drv_en ? HIGH : LOW);
  digitalWriteFast(PIN_IGN_CUT, o.ign_cut ? HIGH : LOW);
}

// ---------------------------------------------------------------- CAN
static void sendFrame(uint32_t id, const uint8_t* d, uint8_t len) {
  CAN_message_t m;
  m.id = id;
  m.len = len;
  memcpy(m.buf, d, len);
  can.write(m);
}

static void canReceive(uint32_t now) {
  CAN_message_t m;
  while (can.read(m)) {
    switch (m.id) {
      case DI_MORA_P2_CAN1_GEAR_REQ_FRAME_ID: {
        di_mora_p2_can1_gear_req_t r;
        if (di_mora_p2_can1_gear_req_unpack(&r, m.buf, m.len) == 0) {
          canReq.new_frame = true;
          canReq.request = r.gear_request;
          canReq.counter = r.counter;
          canReq.rx_ms = now;
          canClutchRaw = r.clutch_paddle;
          canClutchMs = now;
        }
        break;
      }
      case DI_MORA_P2_CAN1_DASH_DISPLAY_FRAME_ID: {
        di_mora_p2_can1_dash_display_t d;
        // Use the 20 Hz copy only when the faster proposed ENGINE_FAST is absent.
        if (di_mora_p2_can1_dash_display_unpack(&d, m.buf, m.len) == 0 &&
            (!in.rpm_seen || (uint32_t)(now - in.rpm_rx_ms) > 30)) {
          in.rpm = di_mora_p2_can1_dash_display_engine_speed_decode(d.engine_speed);
          in.rpm_rx_ms = now;
          in.rpm_seen = true;
        }
        break;
      }
      case DI_MORA_P2_CAN1_DASH_DISPLAY2_FRAME_ID: {
        di_mora_p2_can1_dash_display2_t d;
        if (di_mora_p2_can1_dash_display2_unpack(&d, m.buf, m.len) == 0) {
          in.speed_kmh = di_mora_p2_can1_dash_display2_vehicle_speed_decode(d.vehicle_speed);
          in.speed_valid = true;
        }
        break;
      }
      case proposed::ENGINE_FAST_ID: {
        if (m.len >= proposed::ENGINE_FAST_DLC) {
          proposed::EngineFast e;
          proposed::unpack(e, m.buf);
          in.rpm = e.rpm;
          in.rpm_rx_ms = now;
          in.rpm_seen = true;
        }
        break;
      }
      case proposed::ETC_STATUS_ID:
        if (m.len >= proposed::ETC_STATUS_DLC) {
          proposed::unpack(etc, m.buf);
          etcMs = now;
        }
        break;
      default:
        break;
    }
  }
}

static float maxCoilCurrent() {
  float m = 0.0f;
  for (uint8_t c = 0; c < NUM_COILS; c++) m = max(m, in.coil_a[c]);
  return m;
}

static void sendGearStatus() {
  di_mora_p2_can1_gear_status_t s;
  di_mora_p2_can1_gear_status_init(&s);
  s.gear = out.gear;
  s.shift_state = out.shift_state;
  s.clutch_position = di_mora_p2_can1_gear_status_clutch_position_encode(100.0f * out.duty[COIL_CLU]);
  s.solenoid_current = di_mora_p2_can1_gear_status_solenoid_current_encode(min(maxCoilCurrent(), 25.5f));
  // DBC scaling (0.1 V x 8 bit) saturates at 25.5 V: the 48 V rail always reads 25.5 here.
  // Change request: daq/spec/dbc_change_requests/gear.md. Full value is in GCU_DIAG.
  s.supply_voltage = di_mora_p2_can1_gear_status_supply_voltage_encode(min(in.v48, 25.5f));
  s.fault_flags = out.faults;
  s.counter = txCounter++;
  s.ignition_cut_request = out.ign_cut ? 1 : 0;
  uint8_t d[8];
  if (di_mora_p2_can1_gear_status_pack(d, &s, sizeof d) > 0) sendFrame(DI_MORA_P2_CAN1_GEAR_STATUS_FRAME_ID, d, 8);
}

static void sendTorqueReq() {
  proposed::GearTorqueReq q;
  q.request = (uint8_t)out.torque;
  q.ign_cut_hw = out.ign_cut ? 1 : 0;
  q.shift_id = out.shift_id;
  q.blip_target_pct = out.blip_pct;
  q.blip_ms = (uint8_t)min<uint16_t>(out.blip_ms / 2, 255);
  q.counter = tqCounter++;
  uint8_t d[proposed::GEAR_TORQUE_REQ_DLC];
  proposed::pack(q, d);
  sendFrame(proposed::GEAR_TORQUE_REQ_ID, d, sizeof d);
}

static void sendDiag() {
  proposed::GcuDiag g;
  g.i_up_a = in.coil_a[COIL_UP];
  g.i_dn_a = in.coil_a[COIL_DN];
  g.t_up_c = shift.thermal(COIL_UP).temp_c();
  g.t_dn_c = shift.thermal(COIL_DN).temp_c();
  g.v48 = in.v48;
  g.last_shift_ms = out.last_shift_ms;
  g.last_reject = (uint8_t)out.last_reject;
  g.coils_disabled = 0;
  for (uint8_t c = 0; c < NUM_COILS; c++)
    if (shift.coil_disabled(c)) g.coils_disabled |= (uint8_t)(1u << c);
  g.counter = diagCounter++;
  uint8_t d[proposed::GCU_DIAG_DLC];
  proposed::pack(g, d);
  sendFrame(proposed::GCU_DIAG_ID, d, sizeof d);
}

// ---------------------------------------------------------------- 1 kHz tick
static void tick(uint32_t now) {
  // analog
  float vsens = adcVolts(PIN_SENS5) * K_SENS;
  float vgear = adcVolts(PIN_GEAR_POS) * K_SENS;
  in.v48 = adcVolts(PIN_V48) * K_V48;
  v12 = adcVolts(PIN_V12) * K_V12;
  for (uint8_t c = 0; c < NUM_COILS; c++)
    in.coil_a[c] = (adcVolts(I_PINS[c]) * K_ACS - ACS_ZERO_V) / ACS_V_PER_A;
  in.current_valid = true;  // ACS724 fitted on the gear channels (UP/DN)
  // hand clutch: local pot on J2.4 if present, else CAN GEAR_REQ.ClutchPaddle
  const float vpad = adcVolts(PIN_CLUTCH_PAD) * K_SENS;
  if (vpad > 0.3f) in.clutch_cmd = constrain((vpad - 0.5f) / 4.0f, 0.0f, 1.0f);
  else if ((uint32_t)(now - canClutchMs) < 200) in.clutch_cmd = canClutchRaw * 0.005f;
  else in.clutch_cmd = 0.0f;

  // digital (active low)
  const bool nsw = nswDeb.update(now, digitalReadFast(PIN_NSW) == LOW), nswState = nswDeb.state();
  (void)nsw;
  gearRd = decoder.update(now, vgear, vsens, nswState);
  in.request = arbiter.update(now, digitalReadFast(PIN_PAD_UP) == LOW, digitalReadFast(PIN_PAD_DN) == LOW,
                              digitalReadFast(PIN_NBTN) == LOW, canReq);
  canReq.new_frame = false;
  in.gear = gearRd.gear;
  in.neutral_sw = nswState;
  in.now_ms = now;

  shift.step(in, out);
  applyOutputs(out);

  // CAN tx schedule
  const bool changed = out.shift_state != lastState || out.gear != lastGear;
  if (changed || now % 50 == 0) sendGearStatus();
  lastState = out.shift_state;
  lastGear = out.gear;
  const bool active = out.torque != TorqueReq::None || out.shift_state != 0;
  if ((active && now % 10 == 0) || now % 100 == 0) sendTorqueReq();
  if (now % 100 == 50) sendDiag();

  // LEDs
  digitalWriteFast(PIN_LED_HEARTBEAT, (now / 250) & 1);
  digitalWriteFast(PIN_LED_FAULT, out.faults & (fault::OPEN_CIRCUIT | fault::OVER_CURRENT | fault::STUCK_ON |
                                                 fault::GEAR_SENSOR | fault::SUPPLY) ? HIGH : LOW);
}

void setup() {
  pinMode(PIN_DRV_EN, OUTPUT);
  pinMode(PIN_IGN_CUT, OUTPUT);
  for (uint8_t c = 0; c < NUM_COILS; c++) pinMode(GATE_PINS[c], OUTPUT);
  allOff();
  pinMode(PIN_PAD_UP, INPUT);  // external pull-ups (2.2k to +5V_SENS, divided)
  pinMode(PIN_PAD_DN, INPUT);
  pinMode(PIN_NBTN, INPUT);
  pinMode(PIN_NSW, INPUT);
  pinMode(PIN_CAN_STBY, OUTPUT);
  digitalWriteFast(PIN_CAN_STBY, LOW);
  pinMode(PIN_LED_HEARTBEAT, OUTPUT);
  pinMode(PIN_LED_FAULT, OUTPUT);

  analogReadResolution(12);
  analogReadAveraging(1);
  analogWriteResolution(12);
  for (uint8_t c = 0; c < NUM_COILS; c++) analogWriteFrequency(GATE_PINS[c], 2000);  // FTM0: 2 kHz PWM

  Serial.begin(115200);
  can.begin();
  can.setBaudRate(CAN1_BITRATE);
  in.rpm_seen = false;
  watchdogStart(100);
}

void loop() {
  static uint32_t lastTick = 0;
  static elapsedMicros sinceTick;
  canReceive(millis());
  if (sinceTick >= 1000) {
    sinceTick -= 1000;
    const uint32_t now = ++lastTick;  // 1 ms tick counter (monotonic, independent of millis jitter)
    tick(now);
    watchdogKick();
  }
}
