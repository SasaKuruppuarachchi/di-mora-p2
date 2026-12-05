// Coil thermal model and on-time budget (2026).
#pragma once
#include "gear_config.h"

namespace gear {

// First-order lumped model of one winding:
//   C dT/dt = I^2 R(T) - (T - T_amb) / R_th,   R(T) = R20 (1 + alpha (T - 20))
// With the default values a 78 ms full pulse adds ~0.2 K; continuous conduction at 48 V
// (~300 W) reaches the 140 C inhibit from 60 C in ~40 s. Time constant to ambient: 600 s.
class CoilThermal {
 public:
  void init(const Config& cfg) {
    p_ = cfg.coil;
    amb_ = cfg.ambient_c;
    t_inh_ = cfg.coil_t_inhibit_c;
    t_clr_ = cfg.coil_t_clear_c;
    temp_c_ = amb_;
    inhibited_ = false;
  }
  void step(float dt_s, float current_a) {
    const float r = coil_resistance(p_, temp_c_);
    const float p_in = current_a * current_a * r;
    temp_c_ += dt_s * (p_in - (temp_c_ - amb_) / p_.r_th_k_per_w) / p_.c_th_j_per_k;
    if (temp_c_ >= t_inh_) inhibited_ = true;
    else if (temp_c_ <= t_clr_) inhibited_ = false;
  }
  float temp_c() const { return temp_c_; }
  float resistance() const { return coil_resistance(p_, temp_c_); }
  bool inhibited() const { return inhibited_; }
  void set_temp(float t) { temp_c_ = t; }

 private:
  CoilParams p_{};
  float amb_ = 25.0f, t_inh_ = 140.0f, t_clr_ = 120.0f, temp_c_ = 25.0f;
  bool inhibited_ = false;
};

// Leaky bucket of on-time: fills 1 ms per ms of conduction, drains at max_duty ms per ms.
// A pulse may start only if the worst-case pulse still fits.
class OnTimeBudget {
 public:
  void init(const Config& cfg) {
    cap_ = cfg.onbudget_ms;
    leak_ = cfg.max_duty;
    level_ = 0.0f;
  }
  void step(float dt_ms, float duty) {
    level_ += dt_ms * duty - dt_ms * leak_;
    if (level_ < 0.0f) level_ = 0.0f;
  }
  bool can_fire(float pulse_ms) const { return level_ + pulse_ms <= cap_; }
  float level_ms() const { return level_; }

 private:
  float cap_ = 600.0f, leak_ = 0.1f, level_ = 0.0f;
};

}  // namespace gear
