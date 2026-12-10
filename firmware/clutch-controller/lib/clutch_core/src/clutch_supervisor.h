// DI-MORA P2 clutch control unit -- 2026 ADDITION. Supervisor: input selection, target arbitration, launch,
// anti-stall, calibration and fail-safes. One step() per 1 ms tick; no Arduino dependency.
//
// States and sources have the values of the DBC tables CCU_STATUS.State / CCU_STATUS.Source
// (daq/spec/can_dbc/gen_dbc.py). Fault bits are CCU_STATUS.FaultFlags.
#pragma once
#include <stdint.h>

#include "clutch_config.h"
#include "clutch_inputs.h"
#include "position_controller.h"

namespace clutch {

enum class State : uint8_t {
  Init = 0, Ready = 1, LaunchArmed = 2, Launch = 3, Assist = 4, AntiStall = 5, Calibration = 6, Degraded = 7, Disabled = 8
};
enum class Source : uint8_t { None = 0, Paddle = 1, PaddleCan = 2, Gcu = 3, Launch = 4, AntiStall = 5, Calibration = 6 };
enum class ClutchRequest : uint8_t { None = 0, Disengage = 1, Bite = 2 };       // CLUTCH_REQ.Request
enum class CalCommand : uint8_t {                                               // CCU_CMD.CalCommand
  None = 0, Enter = 1, StoreEngaged = 2, StoreDisengaged = 3, SetBite = 4, Save = 5, Exit = 6, Abort = 7
};
enum class LaunchMode : uint8_t { Keep = 0, Off = 1, On = 2 };                  // CCU_CMD.LaunchMode

namespace fault {
constexpr uint16_t POS_RANGE = 1u << 0;        // position sensor out of range          -> Disabled
constexpr uint16_t PAD_RANGE = 1u << 1;        // wired paddle out of range              -> CAN paddle / Degraded
constexpr uint16_t PAD_DISAGREE = 1u << 2;     // wired vs CAN paddle                    -> flag only
constexpr uint16_t GEAR_REQ_TIMEOUT = 1u << 3; // dash GEAR_REQ missing                  -> no CAN paddle, no launch
constexpr uint16_t OVER_CURRENT = 1u << 4;     // trip latched (incl. gate-driver fault) -> Disabled until re-arm
constexpr uint16_t TRACKING = 1u << 5;         // position does not follow the target    -> flag; Disabled if long
constexpr uint16_t BRIDGE_SUPPLY = 1u << 6;    // 12 V bridge supply outside 9-16 V      -> Disabled
constexpr uint16_t LOGIC_LOW = 1u << 7;        // 12 V logic < 9 V                        -> flag only
constexpr uint16_t OVER_TEMP = 1u << 8;        // bridge over-temperature                -> Disabled
constexpr uint16_t NO_CAL = 1u << 9;           // nominal calibration in use             -> no launch / anti-stall
constexpr uint16_t RPM_STALE = 1u << 10;       // ENGINE_FAST stale                      -> no launch / anti-stall
constexpr uint16_t CLUTCH_REQ_TIMEOUT = 1u << 11;  // CLUTCH_REQ stopped during a request -> request dropped
constexpr uint16_t WATCHDOG = 1u << 12;        // last reset was the watchdog            -> flag only
constexpr uint16_t PAD_SUPPLY = 1u << 13;      // +5V_SENS out of range                  -> wired paddle unusable
}  // namespace fault

struct Inputs {
  uint32_t now_ms = 0;
  // analogue, at the pins (after the board dividers): V, A, degC
  float v_pad = 0, v_sens = 0, v_pos = 0, v_bridge = 0, v12 = 0, i_motor_a = 0, t_bridge_c = 25;
  bool gate_fault = false;      // gate driver fault output (HW cycle-by-cycle limit latched, UVLO)
  bool watchdog_reset = false;
  // CAN1
  bool gear_req_seen = false;   // GEAR_REQ 0x0A0 (dash)
  uint32_t gear_req_rx_ms = 0;
  float can_paddle_pct = 0;
  bool launch_arm = false;
  bool rpm_seen = false;        // ENGINE_FAST 0x0A4 (or DASH_DISPLAY fallback)
  uint32_t rpm_rx_ms = 0;
  float rpm = 0;
  bool gear_seen = false;       // GEAR_STATUS 0x0A1
  uint32_t gear_rx_ms = 0;
  uint8_t gear = 15;
  bool speed_seen = false;      // DASH_DISPLAY2 0x401
  uint32_t speed_rx_ms = 0;
  float speed_kmh = 0;
  bool creq_seen = false;       // CLUTCH_REQ 0x0A5 (GCU)
  uint32_t creq_rx_ms = 0;
  ClutchRequest creq = ClutchRequest::None;
  uint16_t creq_hold_ms = 0;
  bool cmd_new = false;         // CCU_CMD 0x0A8, one tick per frame
  CalCommand cal_command = CalCommand::None;
  LaunchMode launch_mode = LaunchMode::Keep;
  float cmd_bite_pct = 0;
  uint16_t cal_key = 0;
};

struct Outputs {
  float duty = 0;               // signed, positive = disengage
  bool bridge_en = false;       // gate-driver enable
  State state = State::Init;
  Source source = Source::None;
  float target_pct = 0;         // after arbitration and rate limit
  float pos_pct = 0;            // measured, clamped 0..100 for reporting
  float paddle_pct = 0;         // selected driver paddle
  float bite_pct = 0;
  float i_a = 0;
  uint16_t faults = 0;
  bool cal_save = false;        // one tick: persist calibration() to EEPROM
  uint8_t oc_trips = 0;
};

class Supervisor {
 public:
  Supervisor(const Config& c, const Calibration& k);
  void step(const Inputs& in, Outputs& out);

  const Calibration& calibration() const { return cal_; }
  bool launch_enabled() const { return launch_on_; }
  const PositionController& controller() const { return pc_; }

 private:
  bool hard_faults(const Inputs& in, const PaddleReading& pr, uint32_t now, uint16_t& flags);
  void run_calibration(const Inputs& in, const PaddleReading& pr, Outputs& out);
  void enter(State s, float pos, uint32_t now);

  const Config& cfg_;
  Calibration cal_, cal_work_;
  PaddleInput paddle_;
  PositionController pc_;
  RateLimiter rl_;
  Persist pos_bad_, pad_sup_, vbr_bad_, v12_low_, oc_inst_, gate_, track_flag_, track_dis_;
  State state_ = State::Init;
  uint32_t start_ms_ = 0, state_ms_ = 0;
  bool started_ = false;
  bool launch_on_;
  // supplies / temperature with hysteresis
  bool vbr_off_ = false, hot_ = false;
  // over-current / tracking latch
  bool oc_latched_ = false, track_latched_ = false;
  uint32_t trip_ms_ = 0;
  uint8_t rearms_ = 0, oc_trips_ = 0;
  float i2_ = 0;
  // paddle hold / degraded ramp
  float pad_target_ = 0;
  // GCU request
  bool creq_was_active_ = false, creq_timeout_ = false;
  // anti-stall
  bool as_active_ = false;
  float as_target_ = 0, last_rpm_ = 0, prev_rpm_ = 0;
  uint32_t last_rpm_rx_ = 0, as_exit_since_ = 0;
  bool as_exit_pending_ = false;
  // launch
  uint32_t launch_t0_ = 0;
  float launch_target_ = 0;
};

}  // namespace clutch
