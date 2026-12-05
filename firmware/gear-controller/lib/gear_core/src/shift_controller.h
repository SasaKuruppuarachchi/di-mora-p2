// Shift sequencing state machine (2026 reconstruction of the lost 2018 GCU logic).
//
// Called once per millisecond with the latest inputs; returns the solenoid duty commands,
// the hard-wired ignition-cut output and the torque request for the ETC.
#pragma once
#include <stdint.h>

#include "coil_model.h"
#include "gear_config.h"
#include "gear_inputs.h"

namespace gear {

enum class State : uint8_t {
  Idle, UpCut, UpFire, UpRelease, DnBlip, DnFire, DnRelease, NFire, NRelease, Lockout, Fault
};
enum class TorqueReq : uint8_t { None = 0, Cut = 1, Blip = 2 };
enum class Reject : uint8_t {
  None = 0, Busy, TopGear, BottomGear, OverRev, RpmStale, GearUnknown, Thermal, Supply, CoilFault,
  AlreadyNeutral, NotAllowed
};

// GEAR_STATUS.FaultFlags. Bits 0-3 are defined in the DBC; bits 4-7 are PROPOSED in
// daq/spec/dbc_change_requests/gear.md.
namespace fault {
constexpr uint8_t SHIFT_TIMEOUT = 1u << 0;
constexpr uint8_t OPEN_CIRCUIT = 1u << 1;
constexpr uint8_t OVER_CURRENT = 1u << 2;
constexpr uint8_t GEAR_SENSOR = 1u << 3;
constexpr uint8_t THERMAL = 1u << 4;   // proposed: coil thermal model / duty budget limit
constexpr uint8_t RPM_STALE = 1u << 5; // proposed: engine-speed data missing
constexpr uint8_t STUCK_ON = 1u << 6;  // proposed: coil current with the driver off (FET short)
constexpr uint8_t SUPPLY = 1u << 7;    // proposed: 48 V outside its window
}  // namespace fault

struct Inputs {
  uint32_t now_ms;
  Request request;       // event from RequestArbiter
  uint8_t gear;          // GearDecoder stable gear (0..6, GEAR_UNKNOWN)
  bool neutral_sw;
  bool rpm_seen;         // at least one engine-speed frame received
  float rpm;
  uint32_t rpm_rx_ms;
  bool speed_valid;
  float speed_kmh;
  bool current_valid;    // ACS724 readings usable
  float coil_a[NUM_COILS];
  float v48;
  float clutch_cmd;      // 0..1 hand-clutch request (only with the clutch solenoid fitted)
};

struct Outputs {
  float duty[NUM_COILS];  // 0 off .. 1 full on
  bool drv_en;            // UCC27524 enables: high only while some coil is commanded
  bool ign_cut;           // hard-wired opto to the Haltech
  TorqueReq torque;       // CAN request to the ETC
  float blip_pct;
  uint16_t blip_ms;
  uint8_t shift_state;    // GEAR_STATUS.ShiftState enum (0 idle,1 up,2 down,3 neutral,4 fault)
  uint8_t gear;
  uint8_t faults;
  Reject last_reject;
  uint16_t last_shift_ms;
  uint8_t shift_id;
};

class ShiftController {
 public:
  explicit ShiftController(const Config& cfg);
  void step(const Inputs& in, Outputs& out);

  State state() const { return state_; }
  const CoilThermal& thermal(uint8_t c) const { return thermal_[c]; }
  CoilThermal& thermal_mut(uint8_t c) { return thermal_[c]; }
  const OnTimeBudget& budget(uint8_t c) const { return budget_[c]; }
  bool coil_disabled(uint8_t c) const { return disabled_[c]; }
  float est_current(uint8_t c) const { return est_i_[c]; }

 private:
  bool rpm_fresh(const Inputs& in) const;
  Reject check_coil(const Inputs& in, uint8_t c, float pulse_ms) const;
  Reject try_start(const Inputs& in, Request r);
  bool fire_supervise(const Inputs& in, uint8_t c, float duty);
  void release(const Inputs& in, State next);
  void finish(const Inputs& in, bool success, bool timed);
  void enter(State s, uint32_t now) { state_ = s; t_state_ = now; }
  uint32_t in_state(const Inputs& in) const { return in.now_ms - t_state_; }

  const Config& cfg_;
  CoilThermal thermal_[NUM_COILS];
  OnTimeBudget budget_[NUM_COILS];
  float est_i_[NUM_COILS] = {0, 0, 0, 0};
  float duty_prev_[NUM_COILS] = {0, 0, 0, 0};
  uint32_t off_since_[NUM_COILS] = {0, 0, 0, 0};
  uint32_t stuck_since_[NUM_COILS] = {0, 0, 0, 0};
  bool stuck_run_[NUM_COILS] = {false, false, false, false};
  bool disabled_[NUM_COILS] = {false, false, false, false};
  uint8_t oc_count_[NUM_COILS] = {0, 0, 0, 0};

  State state_ = State::Idle;
  uint32_t t_state_ = 0, last_now_ = 0;
  bool started_ = false;

  Request queued_ = Request::None;
  uint32_t queued_ms_ = 0;

  // active shift
  uint8_t coil_ = COIL_UP;
  uint8_t target_ = GEAR_UNKNOWN;
  bool timed_ = false, aborted_ = false;
  uint32_t t_request_ = 0, t_fire_ = 0, t_cut_ = 0, t_blip_ = 0;
  bool cut_ = false, blip_ = false;
  uint16_t blip_ms_ = 0;
  uint16_t n_pulse_ms_ = 0;
  uint8_t n_attempt_ = 0;

  uint8_t latched_ = 0;
  Reject last_reject_ = Reject::None;
  uint16_t last_shift_ms_ = 0;
  uint8_t shift_id_ = 0;
  float clutch_int_ = 0.0f;
};

}  // namespace gear
