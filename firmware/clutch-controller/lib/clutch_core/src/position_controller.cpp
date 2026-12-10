#include "position_controller.h"

namespace clutch {

static float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

void PositionController::reset(float pos_pct) {
  integ_ = 0.0f;
  vel_ = 0.0f;
  last_pos_ = pos_pct;
  duty_ = 0.0f;
  cap_ = 1.0f;
  emf_limited_ = false;
  parked_ = true;
  first_ = false;
}

float PositionController::step(float target_pct, float pos_pct, float i_a, float v_bridge, float dt_s) {
  if (first_) reset(pos_pct);
  // velocity, first-order filtered
  const float raw_vel = (pos_pct - last_pos_) / dt_s;
  last_pos_ = pos_pct;
  const float a = dt_s * 6.2831853f * cfg_.vel_filter_hz;
  vel_ += (a / (1.0f + a)) * (raw_vel - vel_);

  // current limit, two parts:
  //  1. back-EMF window: the duty that drives +-i_limit through the winding at the present (measured) speed,
  //     (kt w +- i_limit R) / V. Without it a 0.25 Ohm motor on 12 V would see 50 A at every start.
  //  2. adaptive cap (model errors, cold winding, seized mechanism): pulled down while |I| is above the limit,
  //     recovers at 10/s.
  const float ia = i_a < 0.0f ? -i_a : i_a;
  if (ia > cfg_.i_limit_a) cap_ -= cfg_.i_limit_gain * (ia - cfg_.i_limit_a) * dt_s;
  else cap_ += 10.0f * dt_s;
  cap_ = clampf(cap_, 0.05f, 1.0f);
  float hi = cap_, lo = -cap_;
  emf_limited_ = false;
  if (v_bridge > 1.0f) {
    const ActuatorParams& p = cfg_.act;
    const float rad_per_pct = p.travel_mm * 0.01f * 6.2831853f * p.gear_ratio / p.lead_mm;  // motor rad per %
    const float emf = p.kt_nm_per_a * vel_ * rad_per_pct;
    const float span = cfg_.i_limit_a * p.r_ohm;
    hi = clampf((emf + span) / v_bridge, -cap_, cap_);
    lo = clampf((emf - span) / v_bridge, -cap_, cap_);
  }

  // park at the engaged end
  if (target_pct <= cfg_.park_target_pct && pos_pct <= cfg_.park_band_pct) {
    parked_ = true;
    integ_ = 0.0f;
    duty_ = 0.0f;
    return duty_;
  }
  parked_ = false;

  const float err = target_pct - pos_pct;
  const float ff = cfg_.ff_gain * spring_hold_duty(cfg_, pos_pct > 0.0f ? pos_pct : 0.0f, v_bridge);
  const float pd = cfg_.kp_per_pct * err - cfg_.kd_per_pct_s * vel_;
  float u = ff + pd + integ_;
  // conditional integration: no wind-up while saturated in the direction of the error
  const bool sat_hi = u >= hi && err > 0.0f, sat_lo = u <= lo && err < 0.0f;
  // integral separation: integrate only near the target (the P/D terms do the large moves; the integrator only
  // trims the spring-model and friction error, so it cannot wind up during a long approach)
  if (!sat_hi && !sat_lo && (err < cfg_.i_band_pct && err > -cfg_.i_band_pct)) {
    integ_ = clampf(integ_ + cfg_.ki_per_pct_s * err * dt_s, -cfg_.i_max_duty, cfg_.i_max_duty);
    u = ff + pd + integ_;
  }
  duty_ = clampf(u, lo, hi);
  emf_limited_ = (u > hi && hi < cap_) || (u < lo && lo > -cap_);
  return duty_;
}

float RateLimiter::step(float x, float up_per_s, float down_per_s, float dt_s) {
  const float up = up_per_s * dt_s, dn = down_per_s * dt_s;
  if (x > y_ + up) y_ += up;
  else if (x < y_ - dn) y_ -= dn;
  else y_ = x;
  return y_;
}

}  // namespace clutch
