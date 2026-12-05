// DI-MORA P2 ETC firmware core -- 2026 RECONSTRUCTION (the 2018 firmware is lost).
//
// Hardware-independent logic: sensor scaling and range checks, APPS/TPS plausibility,
// throttle maps, PID position control with return-spring feed-forward, gear-shift
// blip/cut handling, the safety state machine and calibration. Plain C++11, no Arduino,
// compiled on the host by firmware/etc/host_test.
#pragma once
#include <stdint.h>

#include "etc_config.h"

namespace etc {

// ================================================================== small helpers
inline float clampf(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
inline float absf(float x) { return x < 0 ? -x : x; }

// Condition that must persist for `limit_ms` before it counts (rule "for more than N ms").
class Persist {
 public:
  explicit Persist(uint32_t limit_ms = 100) : limit_(limit_ms) {}
  // returns true while the condition has been continuously true for > limit
  bool update(bool cond, uint32_t now_ms) {
    if (!cond) { active_ = false; return false; }
    if (!active_) { active_ = true; since_ = now_ms; }
    return (uint32_t)(now_ms - since_) > limit_;
  }
  void reset() { active_ = false; }
 private:
  uint32_t limit_;
  uint32_t since_ = 0;
  bool active_ = false;
};

// ================================================================== calibration data
struct Calibration {
  // sensor volts at 0 % and 100 %; a falling sensor simply has v0 > v100
  float apps1_v0, apps1_v100;
  float apps2_v0, apps2_v100;
  float tps1_v0, tps1_v100;    // 0 % = closed against the idle stop, 100 % = WOT stop
  float tps2_v0, tps2_v100;
  float limp_pct;              // spring rest position (motor off), percent
  uint16_t spring_return_ms;   // measured by the calibration sweep
  bool valid;
};
Calibration defaultCalibration();
// pack/unpack for EEPROM: 48 bytes with magic, version and CRC-16
static const int CAL_BLOB_SIZE = 48;
void calToBlob(const Calibration& c, uint8_t* out);
bool calFromBlob(const uint8_t* in, Calibration* c);   // false = bad magic/CRC (c untouched)
uint16_t crc16(const uint8_t* d, int n);              // CRC-16/CCITT-FALSE

// percent (unclamped) from a two-point calibration
inline float toPct(float v, float v0, float v100) {
  const float span = v100 - v0;
  if (absf(span) < 1e-3f) return 0.0f;
  return (v - v0) * 100.0f / span;
}

// ================================================================== throttle maps
// 11 points, pedal 0,10,...,100 % -> throttle target %. Map 0..NUM_MAPS-1.
static const int NUM_MAPS = 4;
static const int MAP_POINTS = 11;
extern const char* const MAP_NAMES[NUM_MAPS];
float mapPedal(int map, float pedal_pct);

// ================================================================== position controller
class PositionController {
 public:
  void reset();
  // returns duty -1..1 (+ = open). limp = spring rest position (%).
  float step(float target_pct, float pos_pct, float limp_pct, float duty_limit, float dt);
  float feedForward(float target_pct, float limp_pct) const;
  float integrator() const { return i_; }
 private:
  float i_ = 0.0f;
  float last_pos_ = 0.0f;
  float d_filt_ = 0.0f;
  bool primed_ = false;
};

// ================================================================== CAN-side requests
enum ShiftKind : uint8_t { SHIFT_NONE = 0, SHIFT_CUT = 1, SHIFT_BLIP = 2 };   // GEAR_TORQUE_REQ.Request
enum CalCommand : uint8_t {
  CAL_NONE = 0, CAL_ENTER = 1, CAL_PEDAL_RELEASED = 2, CAL_PEDAL_FULL = 3, CAL_THROTTLE_SWEEP = 4,
  CAL_SAVE = 5, CAL_EXIT = 6, CAL_ABORT = 7
};

// ================================================================== state machine
enum State : uint8_t {
  ST_INIT = 0,        // filters settling, motor off
  ST_RUN = 1,         // closed loop
  ST_MOTOR_OFF = 2,   // implausibility: H-bridge disabled, spring closes the throttle; recoverable
  ST_SDC_OPEN = 3,    // latched until power cycle: shutdown circuit opened by the MCU relay
  ST_CAL = 4,         // calibration mode
  ST_BSPD = 5         // BSPD latch tripped (read back): motor off, latched
};

enum Fault : uint16_t {
  F_APPS1_RANGE = 1u << 0, F_APPS2_RANGE = 1u << 1, F_APPS_DEV = 1u << 2,
  F_TPS1_RANGE = 1u << 3, F_TPS2_RANGE = 1u << 4, F_TPS_DEV = 1u << 5,
  F_BSE_RANGE = 1u << 6, F_BRAKE_APPS = 1u << 7, F_TARGET_DEV = 1u << 8,
  F_SUPPLY_A = 1u << 9, F_SUPPLY_B = 1u << 10, F_BATTERY_LOW = 1u << 11,
  F_OVERCURRENT = 1u << 12, F_BSPD = 1u << 13, F_CAL_INVALID = 1u << 14, F_WDOG_RESET = 1u << 15
};
// faults that disable the motor (recoverable) / latch the shutdown circuit open
static const uint16_t MOTOR_OFF_FAULTS = F_APPS1_RANGE | F_APPS2_RANGE | F_APPS_DEV | F_TPS1_RANGE | F_TPS2_RANGE |
                                         F_TPS_DEV | F_BSE_RANGE | F_BRAKE_APPS | F_SUPPLY_A | F_SUPPLY_B |
                                         F_OVERCURRENT | F_CAL_INVALID;
static const uint16_t LATCHING_FAULTS = F_TARGET_DEV | F_BSPD;

struct Inputs {
  uint32_t now_ms;
  float apps1_v, apps2_v, tps1_v, tps2_v, bse_v;   // sensor pin volts (0..5)
  float supply_a_v, supply_b_v, battery_v;
  float motor_current_a;
  bool bspd_ok;                                    // BSPD latch read-back (high = OK)
  bool cal_button;                                 // debounced, true while pressed
};

struct Outputs {
  float duty;          // -1..1, + opens
  bool motor_enable;   // MCU_EN (AND-ed with BSPD_OK in hardware)
  bool sdc_ok;         // K2 relay: true = shutdown circuit may be closed
  bool fault_led;
};

enum CalStep : uint8_t {
  CS_IDLE = 0, CS_PEDAL_RELEASED_OK = 1, CS_PEDAL_FULL_OK = 2, CS_SWEEP_REST = 3, CS_SWEEP_CLOSE = 4,
  CS_SWEEP_OPEN = 5, CS_SWEEP_RETURN = 6, CS_SWEEP_OK = 7, CS_SAVED = 8, CS_ERROR = 15
};

class EtcController {
 public:
  EtcController();
  void begin(const Calibration& cal, bool cal_valid, bool watchdog_reset, bool enter_cal);
  const Outputs& step(const Inputs& in);

  // CAN requests (called from the CAN receive path; `now_ms` = arrival time)
  // GEAR_TORQUE_REQ frame: kind 0 none / 1 cut / 2 blip, blip target %, remaining blip budget (ms),
  // shift id (new id = new intervention), rolling counter (repeats are ignored)
  void shiftRequest(uint8_t kind, float blip_pct, uint16_t remaining_ms, uint8_t shift_id, uint8_t counter,
                    uint32_t now_ms);
  void command(uint8_t map_select, uint8_t cal_cmd, uint16_t key, uint32_t now_ms);

  // status for CAN / tests
  State state() const { return state_; }
  uint16_t faults() const { return faults_; }
  float target() const { return target_; }
  float position() const { return pos_; }
  float pedal() const { return pedal_; }
  bool brakeActive() const { return brake_; }
  uint8_t mapIndex() const { return map_; }
  uint8_t shiftActive() const { return shift_kind_; }
  uint8_t calStep() const { return cal_step_; }
  const Calibration& calibration() const { return cal_; }
  bool calibrationDirty() const { return cal_dirty_; }   // main loop saves and clears
  void clearCalibrationDirty() { cal_dirty_ = false; }
  const Outputs& outputs() const { return out_; }

 private:
  void evaluateSensors(const Inputs& in);
  void runCalibration(const Inputs& in);
  void enterCal(uint32_t now);

  Calibration cal_;
  Calibration cal_work_;
  State state_ = ST_INIT;
  uint16_t faults_ = 0;
  uint16_t sticky_ = 0;          // warnings that stay set (watchdog reset, cal invalid)
  uint32_t t0_ = 0;
  bool started_ = false;
  float pedal_ = 0, pos_ = 0, target_ = 0;
  float apps1_ = 0, apps2_ = 0, tps1_ = 0, tps2_ = 0;
  bool brake_ = false;
  bool brake_apps_latched_ = false;
  uint8_t map_ = 0;
  uint8_t pending_map_ = 0xFF;
  Persist p_apps1_{RANGE_FAULT_MS}, p_apps2_{RANGE_FAULT_MS}, p_tps1_{RANGE_FAULT_MS}, p_tps2_{RANGE_FAULT_MS},
      p_bse_{RANGE_FAULT_MS}, p_apps_dev_{APPS_DEV_MS}, p_tps_dev_{TPS_DEV_MS}, p_target_{TARGET_DEV_MS},
      p_sa_{RANGE_FAULT_MS}, p_sb_{RANGE_FAULT_MS}, p_curr_{CURRENT_LIMIT_MS}, p_bspd_{20};
  uint32_t clear_since_ = 0;
  bool clear_timing_ = false;
  PositionController pid_;
  float duty_limit_ = DUTY_MAX;
  // shift
  uint8_t shift_kind_ = SHIFT_NONE;
  uint8_t last_shift_counter_ = 0;
  bool have_shift_counter_ = false;
  uint8_t shift_id_ = 0;
  uint8_t done_shift_id_ = 0;
  bool done_valid_ = false;
  uint32_t shift_start_ = 0, shift_end_ = 0, last_blip_end_ = 0, last_shift_frame_ = 0;
  float blip_pct_ = 0;
  bool blip_ever_ = false;
  void endShift(uint32_t now);
  // calibration
  bool want_cal_ = false;
  uint8_t cal_step_ = CS_IDLE;
  uint8_t cal_pending_ = CAL_NONE;
  uint32_t cal_t_ = 0;
  float cal_min1_ = 0, cal_max1_ = 0, cal_min2_ = 0, cal_max2_ = 0, cal_rest_ = 0;
  bool cal_dirty_ = false;
  bool button_prev_ = false;
  Outputs out_ = {0.0f, false, false, false};
};

}  // namespace etc
