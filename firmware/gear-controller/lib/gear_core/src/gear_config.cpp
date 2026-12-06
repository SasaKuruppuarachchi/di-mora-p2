#include "gear_config.h"

#include <math.h>

namespace gear {

float coil_resistance(const CoilParams& p, float t_c) {
  return p.r20_ohm * (1.0f + p.alpha_per_k * (t_c - 20.0f));
}

float coil_tau_ms(const CoilParams& p, float t_c) { return 1000.0f * p.l_h / coil_resistance(p, t_c); }

float coil_current_final(const CoilParams& p, float v, float t_c) { return v / coil_resistance(p, t_c); }

float coil_rise_ms(const CoilParams& p, float frac) { return -coil_tau_ms(p) * logf(1.0f - frac); }

float coil_release_ms(const CoilParams& p, float i0, float v_clamp) {
  return coil_tau_ms(p) * logf(1.0f + i0 * p.r20_ohm / v_clamp);
}

Config default_config() {
  Config c{};
  // 2018 hand calculation (TSR Table 5) recomputed for the aluminium winding (docs/solenoid):
  // 760 turns of 0.812 mm Al, 6.27 ohm, 78.7 mH, tau 12.5 ms. Thermal values are 2026 estimates:
  // 161 g Al x 0.897 J/gK + bobbin ~ 150 J/K; 4 K/W to the engine bay.
  c.coil = {6.27f, 0.0787f, 0.00403f, 150.0f, 4.0f};
  c.ambient_c = 60.0f;
  c.coil_t_inhibit_c = 140.0f;
  c.coil_t_clear_c = 120.0f;
  c.onbudget_ms = 600.0f;
  c.max_duty = 0.10f;

  c.supply_nominal_v = 48.0f;  // 2018: "500W Boost 48V @ 10A"
  c.v48_min = 36.0f;
  c.v48_max = 56.0f;
  c.fast_decay_fitted = true;
  c.v_clamp_fast = 30.0f;  // SMCJ24A (Vbr 26.7 V) at ~8 A + ES3D drop
  c.v_clamp_slow = 0.9f;

  c.mech_travel_ms = 40.0f;  // 2026 estimate; 2018 best complete shift was 250 ms (blog)
  const float tau = coil_tau_ms(c.coil);                                  // 12.55 ms
  const float i0 = coil_current_final(c.coil, c.supply_nominal_v);        // 7.66 A
  c.min_pulse_ms = (uint16_t)lroundf(2.0f * tau);                         // 25 ms: 86 % of final current
  c.max_pulse_ms = (uint16_t)lroundf(3.0f * tau + c.mech_travel_ms);      // 78 ms
  c.release_ms = (uint16_t)ceilf(coil_release_ms(c.coil, i0, c.fast_decay_fitted ? c.v_clamp_fast : c.v_clamp_slow));

  c.cut_lead_ms = 15;
  c.post_cut_ms = 10;
  c.cut_max_ms = 150;
  c.blip_lead_ms = 35;
  c.blip_target_pct = 20.0f;
  c.bspd_throttle_pct = 25.0f;
  c.blip_max_ms = 150;
  c.lockout_ms = 100;
  c.queue_ms = 200;

  c.neutral_pulse_ms = 18;
  c.neutral_pulse_step_ms = 4;
  c.neutral_duty = 0.5f;
  c.neutral_retries = 3;
  c.neutral_settle_ms = 60;
  c.neutral_max_kmh = 10.0f;

  c.rpm_stale_ms = 250;  // DASH_DISPLAY is 20 Hz: 5 missed frames
  c.allow_downshift_without_rpm = false;
  c.downshift_max_rpm = 9500.0f;  // MT-07 limiter ~10 000 rpm (verify against the Haltech tune)
  // Yamaha MT-07 internal ratios: Yamaha MT07A 2014 service manual, engine specifications (checked 2026).
  c.ratio[0] = 0.0f;
  c.ratio[1] = 2.846f;
  c.ratio[2] = 2.125f;
  c.ratio[3] = 1.632f;
  c.ratio[4] = 1.300f;
  c.ratio[5] = 1.091f;
  c.ratio[6] = 0.964f;
  c.unknown_gear_step = 2.846f / 2.125f;  // largest step (2 -> 1)
  c.n_to_1_max_kmh = 15.0f;

  c.i_overcurrent_a = 15.0f;
  c.i_open_a = 1.0f;     // a healthy coil is at ~2.5 A after 5 ms
  c.open_detect_ms = 5;
  c.i_stuck_a = 1.5f;
  c.stuck_ms = 20;
  c.oc_strikes = 3;

  // GEAR_POS / +5V_SENS with the harness resistor ladder on the MT-07 gear position switch (one wire per
  // position, grounded in that position; Yamaha MT07A 2014 service manual p. 8-141): 649R/1k54/2k87/4k99/
  // 9k09/19k6 against the GCU's 4k7 pull-up and 32k input divider (harness/README.md). Neutral and the gaps
  // between gears leave every ladder wire open, so N reads the open-circuit value and the neutral switch
  // decides (an open reading with the switch open is a transition). Worst case with 1 % parts: +/-0.005.
  c.gear_ratio_nominal[0] = 0.872f;  // N (ladder open)
  c.gear_ratio_nominal[1] = 0.119f;
  c.gear_ratio_nominal[2] = 0.238f;
  c.gear_ratio_nominal[3] = 0.359f;
  c.gear_ratio_nominal[4] = 0.479f;
  c.gear_ratio_nominal[5] = 0.601f;
  c.gear_ratio_nominal[6] = 0.721f;
  c.gear_ratio_tol = 0.04f;
  c.gear_settle_ms = 3;
  c.sens_supply_min = 4.5f;
  c.sens_supply_max = 5.5f;

  c.clutch_fitted = false;  // 2018 status of the clutch solenoid on the car is unknown
  c.clutch_i_max_a = 7.0f;
  c.clutch_kp = 0.05f;
  c.clutch_ki = 5.0f;

  c.can_req_max_age_ms = 100;
  c.can_dup_suppress_ms = 150;
  return c;
}

}  // namespace gear
