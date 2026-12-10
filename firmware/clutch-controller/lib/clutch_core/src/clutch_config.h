// DI-MORA P2 clutch control unit (CCU) -- 2026 ADDITION. Configuration and calibration.
//
// The 2018 car had no clutch-by-wire; this unit is part of the 2026 reconstruction (DC motor + gear + ball-screw
// actuator pulling the MT-07 clutch release lever through a short cable). Every number is a 2026 design value or
// estimate. Nothing has been built or tested.
//
// Conventions: clutch position in % of the calibrated travel, 0 = fully engaged (release lever at rest, no load
// on the cable), 100 = fully disengaged. Motor duty is signed, positive = disengage (pull against the clutch
// spring). Units: ms, %, V, A, N, mm, rpm, km/h, degC.
#pragma once
#include <stdint.h>

namespace clutch {

// Actuator / clutch spring model used for the feed-forward (and by the host tests' plant). 2026 estimates.
struct ActuatorParams {
  float r_ohm;            // motor winding resistance (42 mm brushed DC, 12 V class)
  float kt_nm_per_a;      // torque constant (= back-EMF constant in V s/rad)
  float gear_ratio;       // spur reduction motor -> ball-screw nut
  float lead_mm;          // ball-screw lead
  float efficiency;       // gear + screw (forward; the same factor applies when back-driven)
  float travel_mm;        // screw travel for 0..100 % (calibrated end points)
  float spring_f0_n;      // clutch release force at the start of the travel (after the cable slack)
  float spring_f100_n;    // release force at full travel (diaphragm-like springs are flatter; linear is conservative)
};

struct Config {
  ActuatorParams act;

  // ---- supplies
  float vbr_min, vbr_max;           // 12 V bridge supply window (J2.1, F17), outside -> bridge off
  float vbr_hyst;                   // re-enable only this far inside the window
  float v12_low;                    // logic supply warning
  float sens_min, sens_max;         // +5V_SENS (paddle pot supply, sourced by the CCU)

  // ---- paddle (hand-clutch pot on the steering wheel, ratiometric CLUTCH_PAD / +5V_SENS)
  float pad_ratio_min, pad_ratio_max;  // outside -> open / short (wiper or supply)
  uint16_t pad_fault_ms;               // persistence before a range fault is declared
  float pad_deadband_pct;              // at both ends of the calibrated paddle travel
  float pad_released_pct;              // "paddle released" for re-arm, calibration and launch
  float pad_full_pct;                  // "paddle fully pulled" for launch arming
  uint16_t can_paddle_max_age_ms;      // GEAR_REQ.ClutchPaddle freshness
  float pad_disagree_pct;              // wired vs CAN paddle
  uint16_t pad_disagree_ms;
  // paddle -> clutch map: three segments, the friction zone (bite +- bite_half_width) gets the middle part of the
  // paddle travel so the driver has fine control where the clutch transmits torque
  float map_paddle_lo_pct, map_paddle_hi_pct;
  float bite_half_width_pct;

  // ---- position sensor (linear pot on the screw nut, own +5V_POS)
  float pos_v_min, pos_v_max;          // outside -> sensor fault (open / short)
  uint16_t pos_fault_ms;

  // ---- set-point shaping
  float rate_disengage_pct_s;          // max target rise (disengage)
  float rate_engage_pct_s;             // max target fall from the paddle (engage)
  float degraded_engage_pct_s;         // no valid paddle: engage at this rate
  float park_target_pct;               // target at/below this = "engaged": motor off, spring holds the clutch
  float park_band_pct;                 // ... once the position is within this band

  // ---- position loop (1 kHz)
  float kp_per_pct;                    // duty per % error
  float ki_per_pct_s;                  // duty per (% s)
  float kd_per_pct_s;                  // duty per (%/s) of measured velocity (derivative on measurement)
  float i_max_duty;                    // integrator clamp
  float i_band_pct;                    // integrate only while |error| is below this
  float vel_filter_hz;
  float ff_gain;                       // scales the spring feed-forward (0 = off)

  // ---- current (ACS724 Hall sensor in series with the motor; HW cycle-by-cycle limit 30 A on the board)
  float i_limit_a;                     // software limit: duty is pulled back above this
  float i_limit_gain;                  // duty-cap reduction per (A over the limit) per second
  float i_trip_a;                      // over-current trip level ...
  uint16_t i_trip_ms;                  // ... for this long
  float i_rms_trip_a;                  // motor thermal (filtered I^2) trip
  float i_rms_tau_s;
  uint16_t gate_fault_ms;              // gate-driver fault input persistence
  uint8_t oc_max_rearms;               // re-arms per power cycle after an over-current trip
  uint16_t rearm_delay_ms;

  // ---- tracking / temperature
  float track_err_pct;
  uint16_t track_flag_ms, track_disable_ms;
  float t_bridge_max_c, t_bridge_clear_c;

  // ---- CAN freshness
  uint16_t gear_req_timeout_ms;        // dash GEAR_REQ (50 Hz)
  uint16_t rpm_stale_ms;               // ENGINE_FAST (100 Hz)
  uint16_t gear_stale_ms;              // GEAR_STATUS (20 Hz)
  uint16_t speed_stale_ms;             // DASH_DISPLAY2 (10 Hz)
  uint16_t clutch_req_timeout_ms;      // CLUTCH_REQ during an active request (100 Hz)

  // ---- launch
  bool launch_enabled;                 // default; CCU_CMD.LaunchMode can change it at run time
  float launch_max_kmh;                // arm only below this
  float launch_release_pct;            // paddle falling below this from the armed state starts the launch
  float launch_bite_offset_pct;        // first step: to bite + this
  uint16_t launch_bite_ms;             // hold there
  uint16_t launch_ramp_ms;             // then ramp to engaged over this (nominal)
  float launch_rpm_min;                // ramp slows below this engine speed ...
  float launch_rpm_bog;                // ... and stops at this one
  uint16_t launch_max_ms;              // whole launch; afterwards the nominal ramp is forced
  float launch_abort_paddle_pct;       // driver pulls the paddle again -> abort

  // ---- anti-stall
  bool antistall_enabled;
  float as_rpm_enter;                  // in gear, below this and falling ...
  float as_rpm_hard;                   // ... or below this
  float as_rpm_exit;                   // released when the engine is above this for as_exit_ms
  uint16_t as_exit_ms;
  float as_rpm_engine_off;             // below this the engine is off: no anti-stall
  float as_release_pct_s;              // engagement rate after anti-stall

  // ---- calibration
  float cal_duty_max;                  // open-loop duty at full paddle in calibration
  float cal_rpm_max;                   // engine "stopped" below this (or engine speed stale)
  uint16_t cal_key;                    // CCU_CMD.CalKey
  float cal_min_span_v;                // engaged -> disengaged sensor span
};

// Car-specific calibration (EEPROM). Sensor voltages at the pins.
struct Calibration {
  float pos_v_engaged;      // position sensor, clutch engaged (motor off, spring returned)
  float pos_v_disengaged;   // position sensor, clutch fully free (lever at its stop)
  float pad_released;       // paddle ratio CLUTCH_PAD / +5V_SENS, released
  float pad_pulled;         // paddle ratio, fully pulled
  float bite_pct;           // clutch position where it starts to transmit torque
  bool valid;               // false = nominal values (no EEPROM record)
};

Config default_config();
Calibration nominal_calibration();  // design values, valid = false
bool calibration_ok(const Config& c, const Calibration& cal);

// Spring feed-forward: duty that holds the clutch at `pos_pct` against the spring with supply v_bridge (static,
// middle of the friction band). 0 at/below 0 %.
float spring_hold_duty(const Config& c, float pos_pct, float v_bridge);

}  // namespace clutch
