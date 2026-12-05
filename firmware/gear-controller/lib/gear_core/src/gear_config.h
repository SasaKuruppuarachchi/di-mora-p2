// DI-MORA P2 gear-shift controller -- 2026 RECONSTRUCTION. Configuration and coil timing.
//
// Every number here is either taken from a 2018 source (marked 2018) or is a 2026 assumption
// (marked 2026). Nothing has been tested on the car. Units: ms, A, V, ohm, H, degC, rpm.
#pragma once
#include <stdint.h>

namespace gear {

enum Coil : uint8_t { COIL_UP = 0, COIL_DN = 1, COIL_CLU = 2, COIL_AUX = 3, NUM_COILS = 4 };

constexpr uint8_t GEAR_N = 0;
constexpr uint8_t GEAR_UNKNOWN = 15;
constexpr uint8_t TOP_GEAR = 6;
constexpr uint8_t NUM_POSITIONS = 7;  // N, 1..6

struct CoilParams {
  float r20_ohm;      // DC resistance at 20 C
  float l_h;          // inductance (plunger in)
  float alpha_per_k;  // resistance temperature coefficient
  float c_th_j_per_k; // lumped heat capacity of the winding
  float r_th_k_per_w; // winding to ambient
};

struct Config {
  // ---- coil (2018 hand calculation, recomputed for aluminium in docs/solenoid/coil_calc.py)
  CoilParams coil;
  float ambient_c;            // 2026: engine-bay ambient used by the thermal model
  float coil_t_inhibit_c;     // 2026: class-F winding (155 C) less margin
  float coil_t_clear_c;
  float onbudget_ms;          // 2026: on-time leaky bucket capacity
  float max_duty;             // 2026: long-term duty limit per coil (bucket leak rate)

  // ---- supply / decay (2018: 500 W boost 12->48 V; 2026: SMCJ24A clamp)
  float supply_nominal_v;
  float v48_min, v48_max;
  bool fast_decay_fitted;     // zener (TVS) clamped freewheel fitted (default) vs plain diode
  float v_clamp_fast;         // TVS + diode drop at ~8 A
  float v_clamp_slow;         // diode only

  // ---- pulse timing (derived from tau in default_config(); overridable)
  float mech_travel_ms;       // 2026: shift drum travel time under load (estimate)
  uint16_t min_pulse_ms;      // never release before this (dogs fully engaged)
  uint16_t max_pulse_ms;      // hard cap on one pulse; also the timed-mode pulse
  uint16_t release_ms;        // current decay to ~0 after switch-off

  // ---- shift sequence
  uint16_t cut_lead_ms;       // ignition/ETC cut before the upshift pulse (dog unload)
  uint16_t post_cut_ms;       // keep the cut after release
  uint16_t cut_max_ms;        // absolute cap on any ignition cut
  uint16_t blip_lead_ms;      // throttle blip before the downshift pulse
  float blip_target_pct;      // ETC blip throttle target
  float bspd_throttle_pct;    // BSPD throttle threshold (blip must stay below)
  uint16_t blip_max_ms;
  uint16_t lockout_ms;        // minimum gap between shifts
  uint16_t queue_ms;          // a request arriving while busy is kept this long

  // ---- neutral find (MT-07 pattern 1-N-2-3-4-5-6)
  uint16_t neutral_pulse_ms;
  uint16_t neutral_pulse_step_ms;
  float neutral_duty;
  uint8_t neutral_retries;
  uint16_t neutral_settle_ms;
  float neutral_max_kmh;

  // ---- interlocks
  uint16_t rpm_stale_ms;
  bool allow_downshift_without_rpm;
  float downshift_max_rpm;    // predicted engine speed after a downshift must stay below this
  float unknown_gear_step;    // worst ratio step, used when the gear is unknown
  float n_to_1_max_kmh;       // N -> 1 only below this (if speed known)
  float ratio[NUM_POSITIONS]; // index = gear; ratio[0] unused

  // ---- diagnostics thresholds
  float i_overcurrent_a;
  float i_open_a;
  uint16_t open_detect_ms;
  float i_stuck_a;
  uint16_t stuck_ms;
  uint8_t oc_strikes;

  // ---- gear position sensor (ASSUMED ratiometric plateau per drum position)
  float gear_ratio_nominal[NUM_POSITIONS];  // Vout / Vsupply for N,1..6
  float gear_ratio_tol;
  uint16_t gear_settle_ms;
  float sens_supply_min, sens_supply_max;

  // ---- optional clutch solenoid (channel 3)
  bool clutch_fitted;
  float clutch_i_max_a;
  float clutch_kp, clutch_ki;

  // ---- CAN request path
  uint16_t can_req_max_age_ms;
  uint16_t can_dup_suppress_ms;
};

// Electrical time constant L/R at temperature t_c.
float coil_resistance(const CoilParams& p, float t_c);
float coil_tau_ms(const CoilParams& p, float t_c = 20.0f);
// Final current at supply v.
float coil_current_final(const CoilParams& p, float v, float t_c = 20.0f);
// Time for the current to reach `frac` of its final value after switch-on.
float coil_rise_ms(const CoilParams& p, float frac);
// Time for the current to decay from i0 to zero with clamp voltage v_clamp across the coil:
// L di/dt = -(v_clamp + i R)  ->  t = tau * ln(1 + i0 R / v_clamp).
float coil_release_ms(const CoilParams& p, float i0, float v_clamp);

Config default_config();

}  // namespace gear
