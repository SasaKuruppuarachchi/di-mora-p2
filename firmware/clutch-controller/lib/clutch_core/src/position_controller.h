// DI-MORA P2 clutch control unit -- 2026 ADDITION. Actuator position loop (1 kHz).
//
//   target (rate-limited) --> PID (P + I with anti-windup, D on the measured velocity) + spring feed-forward
//   --> duty cap from the current limiter --> signed duty (positive = disengage)
//
// "Park": a target at the engaged end with the actuator already there gives zero duty, so the motor never
// pushes the lever into its stop and the clutch spring alone clamps the plates (no residual pull = no slip).
#pragma once
#include <stdint.h>

#include "clutch_config.h"

namespace clutch {

class PositionController {
 public:
  explicit PositionController(const Config& c) : cfg_(c) {}
  void reset(float pos_pct);
  // target_pct: already arbitrated set-point (0..100). pos_pct: measured. i_a: measured bridge current (signed,
  // positive = disengaging). v_bridge: bridge supply. dt_s: tick. Returns the duty in [-1, 1].
  float step(float target_pct, float pos_pct, float i_a, float v_bridge, float dt_s);

  float duty() const { return duty_; }
  float duty_cap() const { return cap_; }
  float velocity_pct_s() const { return vel_; }
  bool parked() const { return parked_; }
  // true while the adaptive cap is pulled down or the back-EMF window clips the duty
  bool current_limited() const { return cap_ < 0.999f || emf_limited_; }

 private:
  const Config& cfg_;
  float integ_ = 0.0f, vel_ = 0.0f, last_pos_ = 0.0f, duty_ = 0.0f, cap_ = 1.0f;
  bool emf_limited_ = false;
  bool parked_ = true, first_ = true;
};

// Slew-rate limiter for the set-point (separate up/down rates).
class RateLimiter {
 public:
  void reset(float v) { y_ = v; }
  float step(float x, float up_per_s, float down_per_s, float dt_s);
  float value() const { return y_; }

 private:
  float y_ = 0.0f;
};

}  // namespace clutch
