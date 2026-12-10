#include "clutch_config.h"

namespace clutch {

Config default_config() {
  Config c{};
  // 2026 design values (lead engineer, 2026-12-09): 42 mm brushed DC motor, 12 V class (kt 0.025 N m/A, 0.25 Ohm,
  // about 4600-5000 rpm no-load at 12 V), 1.5:1 spur stage, 6 mm-lead ball screw (4 mm of nut travel per motor
  // turn), 18 mm release-lever stroke, design cable force 300 N. The release force is assumed to rise from 200 N
  // after the cable slack to 300 N at full stroke (to measure on the engine with a spring balance before tuning).
  // Static motor current at full stroke: 6.5 A to hold (back-driving), 9 A to keep pulling (forward efficiency).
  c.act = {0.25f, 0.025f, 1.5f, 6.0f, 0.85f, 18.0f, 200.0f, 300.0f};

  c.vbr_min = 9.0f;  // 12 V bridge supply (F17): below 9 V the motor cannot hold the clutch reliably
  c.vbr_max = 16.0f; // above 16 V: load dump / charger fault, protect the 40 V bridge
  c.vbr_hyst = 0.5f;
  c.v12_low = 9.0f;
  c.sens_min = 4.5f;
  c.sens_max = 5.5f;

  c.pad_ratio_min = 0.03f;  // pot wired with end stops inside 0.05-0.95 of the track
  c.pad_ratio_max = 0.97f;
  c.pad_fault_ms = 20;
  c.pad_deadband_pct = 3.0f;
  c.pad_released_pct = 5.0f;
  c.pad_full_pct = 90.0f;
  c.can_paddle_max_age_ms = 100;  // GEAR_REQ is 50 Hz
  c.pad_disagree_pct = 15.0f;
  c.pad_disagree_ms = 200;
  c.map_paddle_lo_pct = 20.0f;    // paddle 0-20 %   -> clutch engaged .. start of the friction zone
  c.map_paddle_hi_pct = 80.0f;    // paddle 20-80 %  -> friction zone (bite +- 10 %), paddle 80-100 % -> free
  c.bite_half_width_pct = 10.0f;

  c.pos_v_min = 0.25f;
  c.pos_v_max = 4.75f;
  c.pos_fault_ms = 10;

  c.rate_disengage_pct_s = 4000.0f;  // the motor limits the real speed (about 70 ms for 0->100 %), not the ramp
  c.rate_engage_pct_s = 600.0f;      // a dropped paddle still engages in under 0.2 s, but not as a step
  c.degraded_engage_pct_s = 25.0f;   // 4 s from fully free to engaged
  c.park_target_pct = 1.0f;
  c.park_band_pct = 3.0f;

  // Tuned on the host plant model (test position_step_response); retune on the car.
  c.kp_per_pct = 0.10f;
  c.ki_per_pct_s = 3.0f;
  c.kd_per_pct_s = 0.0002f;
  c.i_max_duty = 0.15f;      // about the spring feed-forward at full travel
  c.i_band_pct = 4.0f;
  c.vel_filter_hz = 80.0f;
  c.ff_gain = 1.0f;

  c.i_limit_a = 20.0f;     // design: about 9 A while disengaging, 6.5 A holding; 20 A gives the acceleration margin
  c.i_limit_gain = 20.0f;
  c.i_trip_a = 25.0f;      // ACS724-30AB range +-30 A; CCU_STATUS.MotorCurrent reads up to +-25.4 A
  c.i_trip_ms = 20;
  c.i_rms_trip_a = 10.0f;  // design 7 A rms over a launch-line wait
  c.i_rms_tau_s = 2.0f;
  c.gate_fault_ms = 5;
  c.oc_max_rearms = 3;
  c.rearm_delay_ms = 500;

  c.track_err_pct = 10.0f;
  c.track_flag_ms = 300;
  c.track_disable_ms = 2000;
  c.t_bridge_max_c = 110.0f;
  c.t_bridge_clear_c = 90.0f;

  c.gear_req_timeout_ms = 200;
  c.rpm_stale_ms = 100;
  c.gear_stale_ms = 200;
  c.speed_stale_ms = 300;
  c.clutch_req_timeout_ms = 30;

  c.launch_enabled = true;
  c.launch_max_kmh = 2.0f;
  c.launch_release_pct = 50.0f;
  c.launch_bite_offset_pct = 5.0f;
  c.launch_bite_ms = 60;
  c.launch_ramp_ms = 400;
  c.launch_rpm_min = 5000.0f;
  c.launch_rpm_bog = 3500.0f;
  c.launch_max_ms = 1500;
  c.launch_abort_paddle_pct = 60.0f;

  c.antistall_enabled = true;
  c.as_rpm_enter = 2000.0f;  // MT-07 idles at about 1300 rpm in the bike; a race idle is higher
  c.as_rpm_hard = 1700.0f;
  c.as_rpm_exit = 3000.0f;
  c.as_exit_ms = 200;
  c.as_rpm_engine_off = 300.0f;
  c.as_release_pct_s = 100.0f;

  c.cal_duty_max = 0.35f;  // 4.5 V at 13 V: moves the clutch slowly against the spring
  c.cal_rpm_max = 300.0f;
  c.cal_key = 0xC1C7;
  c.cal_min_span_v = 1.0f;
  return c;
}

Calibration nominal_calibration() {
  Calibration k{};
  k.pos_v_engaged = 0.80f;      // pot travel 0.5-4.5 V over the 22 mm sensor stroke, 18 mm used
  k.pos_v_disengaged = 4.00f;
  k.pad_released = 0.10f;
  k.pad_pulled = 0.90f;
  k.bite_pct = 35.0f;
  k.valid = false;
  return k;
}

bool calibration_ok(const Config& c, const Calibration& k) {
  const bool pos_in = k.pos_v_engaged > c.pos_v_min && k.pos_v_engaged < c.pos_v_max && k.pos_v_disengaged > c.pos_v_min &&
                      k.pos_v_disengaged < c.pos_v_max;
  const float span = k.pos_v_disengaged - k.pos_v_engaged;
  const bool span_ok = span >= c.cal_min_span_v || -span >= c.cal_min_span_v;  // either sensor direction
  const bool pad_ok = k.pad_released > c.pad_ratio_min && k.pad_pulled < c.pad_ratio_max &&
                      (k.pad_pulled - k.pad_released > 0.3f || k.pad_released - k.pad_pulled > 0.3f);
  const bool bite_ok = k.bite_pct >= 10.0f && k.bite_pct <= 80.0f;
  return pos_in && span_ok && pad_ok && bite_ok;
}

float spring_hold_duty(const Config& c, float pos_pct, float v_bridge) {
  if (pos_pct <= 0.0f || v_bridge < 1.0f) return 0.0f;
  const ActuatorParams& a = c.act;
  const float p = pos_pct > 100.0f ? 100.0f : pos_pct;
  const float force = a.spring_f0_n + (a.spring_f100_n - a.spring_f0_n) * p * 0.01f;
  // Middle of the friction band: the mechanism stands still between F lead eta / (2 pi ratio) (being back-driven)
  // and F lead / (2 pi ratio eta) (driving), so the ideal torque F lead / (2 pi ratio) holds it with margin both ways.
  const float torque = force * (a.lead_mm * 0.001f) / (6.2831853f * a.gear_ratio);
  const float amps = torque / a.kt_nm_per_a;
  return amps * a.r_ohm / v_bridge;
}

}  // namespace clutch
