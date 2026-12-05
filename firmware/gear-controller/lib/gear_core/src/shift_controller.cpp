#include "shift_controller.h"

namespace gear {

namespace {
float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
}  // namespace

ShiftController::ShiftController(const Config& cfg) : cfg_(cfg) {
  for (uint8_t c = 0; c < NUM_COILS; c++) {
    thermal_[c].init(cfg);
    budget_[c].init(cfg);
  }
  if (!cfg.clutch_fitted) {
    disabled_[COIL_CLU] = true;
    disabled_[COIL_AUX] = true;
  }
}

bool ShiftController::rpm_fresh(const Inputs& in) const {
  return in.rpm_seen && (uint32_t)(in.now_ms - in.rpm_rx_ms) <= cfg_.rpm_stale_ms;
}

Reject ShiftController::check_coil(const Inputs& in, uint8_t c, float pulse_ms) const {
  if (disabled_[c]) return Reject::CoilFault;
  if (in.v48 < cfg_.v48_min || in.v48 > cfg_.v48_max) return Reject::Supply;
  if (thermal_[c].inhibited() || !budget_[c].can_fire(pulse_ms)) return Reject::Thermal;
  return Reject::None;
}

Reject ShiftController::try_start(const Inputs& in, Request r) {
  if (latched_ & fault::STUCK_ON) return Reject::CoilFault;
  const uint8_t g = in.gear;
  aborted_ = false;
  switch (r) {
    case Request::Up: {
      if (g == TOP_GEAR) return Reject::TopGear;
      const Reject rej = check_coil(in, COIL_UP, cfg_.max_pulse_ms);
      if (rej != Reject::None) return rej;
      // MT-07 pattern 1-N-2-3-4-5-6: a full up-stroke from 1 or N lands in 2.
      target_ = (g == GEAR_UNKNOWN) ? GEAR_UNKNOWN : (g == GEAR_N ? 2 : g + 1);
      timed_ = (target_ == GEAR_UNKNOWN);
      coil_ = COIL_UP;
      cut_ = true;
      t_cut_ = in.now_ms;
      enter(State::UpCut, in.now_ms);
      break;
    }
    case Request::Down: {
      if (g == 1) return Reject::BottomGear;
      bool blip = true;
      if (g == GEAR_N) {
        // N -> 1 needs no rev check while the engine is declutched by neutral, but engaging first
        // at road speed would drag the engine up: refuse above n_to_1_max_kmh if speed is known.
        if (in.speed_valid && in.speed_kmh > cfg_.n_to_1_max_kmh) return Reject::NotAllowed;
        target_ = 1;
        blip = false;
      } else if (g == GEAR_UNKNOWN) {
        if (!rpm_fresh(in)) {
          if (!cfg_.allow_downshift_without_rpm) return Reject::RpmStale;
        } else if (in.rpm * cfg_.unknown_gear_step > cfg_.downshift_max_rpm) {
          return Reject::OverRev;
        }
        target_ = GEAR_UNKNOWN;
      } else {
        if (!rpm_fresh(in)) {
          if (!cfg_.allow_downshift_without_rpm) return Reject::RpmStale;
        } else if (in.rpm * cfg_.ratio[g - 1] / cfg_.ratio[g] > cfg_.downshift_max_rpm) {
          return Reject::OverRev;
        }
        target_ = g - 1;
      }
      const Reject rej = check_coil(in, COIL_DN, cfg_.max_pulse_ms);
      if (rej != Reject::None) return rej;
      timed_ = (target_ == GEAR_UNKNOWN);
      coil_ = COIL_DN;
      if (blip) {
        blip_ = true;
        t_blip_ = in.now_ms;
        const uint32_t want = (uint32_t)cfg_.blip_lead_ms + cfg_.max_pulse_ms + cfg_.release_ms;
        blip_ms_ = (uint16_t)(want < cfg_.blip_max_ms ? want : cfg_.blip_max_ms);
        enter(State::DnBlip, in.now_ms);
      } else {
        t_fire_ = in.now_ms;
        enter(State::DnFire, in.now_ms);
      }
      break;
    }
    case Request::Neutral: {
      if (g == GEAR_N || in.neutral_sw) return Reject::AlreadyNeutral;
      if (g != 1 && g != 2) return Reject::NotAllowed;
      if (in.speed_valid && in.speed_kmh > cfg_.neutral_max_kmh) return Reject::NotAllowed;
      coil_ = (g == 1) ? COIL_UP : COIL_DN;  // half-stroke from 1 up, or from 2 down
      const Reject rej = check_coil(in, coil_, cfg_.neutral_pulse_ms);
      if (rej != Reject::None) return rej;
      target_ = GEAR_N;
      timed_ = false;
      n_attempt_ = 0;
      n_pulse_ms_ = cfg_.neutral_pulse_ms;
      t_fire_ = in.now_ms;
      enter(State::NFire, in.now_ms);
      break;
    }
    default:
      return Reject::NotAllowed;
  }
  shift_id_++;
  t_request_ = in.now_ms;
  return Reject::None;
}

// Current supervision while a coil is driven. Returns false to abort the pulse.
bool ShiftController::fire_supervise(const Inputs& in, uint8_t c, float duty) {
  if (!in.current_valid) return true;
  const uint32_t on = in.now_ms - t_fire_;
  if (in.coil_a[c] > cfg_.i_overcurrent_a) {
    latched_ |= fault::OVER_CURRENT;
    if (++oc_count_[c] >= cfg_.oc_strikes) disabled_[c] = true;
    aborted_ = true;
    return false;
  }
  if (on >= cfg_.open_detect_ms && in.coil_a[c] < cfg_.i_open_a * duty) {
    latched_ |= fault::OPEN_CIRCUIT;
    disabled_[c] = true;
    aborted_ = true;
    return false;
  }
  return true;
}

void ShiftController::release(const Inputs& in, State next) { enter(next, in.now_ms); }

void ShiftController::finish(const Inputs& in, bool success, bool timed) {
  if (success || timed) latched_ &= (uint8_t)~fault::SHIFT_TIMEOUT;
  else if (!aborted_) latched_ |= fault::SHIFT_TIMEOUT;
  last_shift_ms_ = (uint16_t)(in.now_ms - t_request_);
  cut_ = false;
  blip_ = false;
  enter(State::Lockout, in.now_ms);
}

void ShiftController::step(const Inputs& in, Outputs& out) {
  uint32_t dt_ms = started_ ? in.now_ms - last_now_ : 1;
  if (dt_ms > 50) dt_ms = 50;
  started_ = true;
  last_now_ = in.now_ms;
  const float dt_s = dt_ms * 0.001f;
  const float v48 = in.v48 > 0.0f ? in.v48 : 0.0f;
  const float v_clamp = cfg_.fast_decay_fitted ? cfg_.v_clamp_fast : cfg_.v_clamp_slow;

  // ---- plant estimate, thermal model, budget, stuck-on detection (from last step's commands)
  for (uint8_t c = 0; c < NUM_COILS; c++) {
    const float r = thermal_[c].resistance();
    float& i = est_i_[c];
    if (duty_prev_[c] > 0.0f) i += dt_s * (duty_prev_[c] * v48 - i * r) / cfg_.coil.l_h;
    else i -= dt_s * (v_clamp + i * r) / cfg_.coil.l_h;
    if (i < 0.0f) i = 0.0f;
    const float meas = in.coil_a[c] > 0.0f ? in.coil_a[c] : 0.0f;
    thermal_[c].step(dt_s, in.current_valid ? meas : i);
    budget_[c].step((float)dt_ms, duty_prev_[c]);

    const bool off_long = duty_prev_[c] == 0.0f && (uint32_t)(in.now_ms - off_since_[c]) > cfg_.release_ms + 5u;
    if (in.current_valid && off_long && meas > cfg_.i_stuck_a) {
      if (!stuck_run_[c]) {
        stuck_run_[c] = true;
        stuck_since_[c] = in.now_ms;
      } else if ((uint32_t)(in.now_ms - stuck_since_[c]) >= cfg_.stuck_ms) {
        latched_ |= fault::STUCK_ON;
      }
    } else {
      stuck_run_[c] = false;
    }
  }

  for (uint8_t c = 0; c < NUM_COILS; c++) out.duty[c] = 0.0f;

  uint8_t dyn = 0;
  for (uint8_t c = 0; c < NUM_COILS; c++)
    if (!disabled_[c] && thermal_[c].inhibited()) dyn |= fault::THERMAL;
  if (!rpm_fresh(in)) dyn |= fault::RPM_STALE;
  if (in.v48 < cfg_.v48_min || in.v48 > cfg_.v48_max) dyn |= fault::SUPPLY;
  if (in.gear == GEAR_UNKNOWN) dyn |= fault::GEAR_SENSOR;

  if ((latched_ & fault::STUCK_ON) && state_ != State::Fault) {
    cut_ = blip_ = false;
    enter(State::Fault, in.now_ms);
  }

  // ---- request queue (one deep)
  if (in.request != Request::None) {
    queued_ = in.request;
    queued_ms_ = in.now_ms;
  }
  if (queued_ != Request::None && (uint32_t)(in.now_ms - queued_ms_) > cfg_.queue_ms) {
    queued_ = Request::None;
    last_reject_ = Reject::Busy;
  }

  // ---- sequencing
  switch (state_) {
    case State::Idle:
      if (queued_ != Request::None) {
        const Request r = queued_;
        queued_ = Request::None;
        const Reject rej = try_start(in, r);
        last_reject_ = rej;
      }
      break;
    case State::UpCut:
      if (in_state(in) >= cfg_.cut_lead_ms) {
        t_fire_ = in.now_ms;
        enter(State::UpFire, in.now_ms);
      }
      break;
    case State::DnBlip:
      if (in_state(in) >= cfg_.blip_lead_ms) {
        t_fire_ = in.now_ms;
        enter(State::DnFire, in.now_ms);
      }
      break;
    case State::UpFire:
    case State::DnFire: {
      const State rel = (state_ == State::UpFire) ? State::UpRelease : State::DnRelease;
      out.duty[coil_] = 1.0f;
      const uint32_t on = in.now_ms - t_fire_;
      const bool engaged = !timed_ && in.gear == target_;
      if (!fire_supervise(in, coil_, 1.0f)) {
        out.duty[coil_] = 0.0f;
        release(in, rel);
      } else if ((engaged && on >= cfg_.min_pulse_ms) || on >= cfg_.max_pulse_ms) {
        out.duty[coil_] = 0.0f;
        release(in, rel);
      }
      break;
    }
    case State::UpRelease:
      if (in_state(in) >= (uint32_t)cfg_.release_ms + cfg_.post_cut_ms) finish(in, in.gear == target_, timed_);
      break;
    case State::DnRelease:
      if (in_state(in) >= cfg_.release_ms) finish(in, in.gear == target_, timed_);
      break;
    case State::NFire: {
      out.duty[coil_] = cfg_.neutral_duty;
      const uint32_t on = in.now_ms - t_fire_;
      const bool found = in.neutral_sw || in.gear == GEAR_N;
      if (!fire_supervise(in, coil_, cfg_.neutral_duty) || (found && on >= 3) || on >= n_pulse_ms_) {
        out.duty[coil_] = 0.0f;
        release(in, State::NRelease);
      }
      break;
    }
    case State::NRelease:
      if (in_state(in) >= (uint32_t)cfg_.release_ms + cfg_.neutral_settle_ms) {
        if (in.neutral_sw || in.gear == GEAR_N) {
          finish(in, true, false);
        } else if (!aborted_ && ++n_attempt_ < cfg_.neutral_retries && (in.gear == 1 || in.gear == 2)) {
          coil_ = (in.gear == 1) ? COIL_UP : COIL_DN;  // overshoot into 2 is corrected downwards
          n_pulse_ms_ = (uint16_t)(n_pulse_ms_ + cfg_.neutral_pulse_step_ms);
          if (check_coil(in, coil_, n_pulse_ms_) == Reject::None) {
            t_fire_ = in.now_ms;
            enter(State::NFire, in.now_ms);
          } else {
            finish(in, false, false);
          }
        } else {
          finish(in, false, false);
        }
      }
      break;
    case State::Lockout:
      if (in_state(in) >= cfg_.lockout_ms) enter(State::Idle, in.now_ms);
      break;
    case State::Fault:
      break;
  }

  // A pulse starts in the same tick as the state change, so on-time == pulse length.
  if (t_state_ == in.now_ms) {
    if (state_ == State::UpFire || state_ == State::DnFire) out.duty[coil_] = 1.0f;
    else if (state_ == State::NFire) out.duty[coil_] = cfg_.neutral_duty;
  }

  // ---- optional clutch solenoid: current control following the hand-clutch request
  if (cfg_.clutch_fitted && !disabled_[COIL_CLU] && state_ != State::Fault) {
    const float meas = in.current_valid ? in.coil_a[COIL_CLU] : est_i_[COIL_CLU];
    const float target = clampf(in.clutch_cmd, 0.0f, 1.0f) * cfg_.clutch_i_max_a;
    if (in.current_valid && meas > cfg_.i_overcurrent_a) {
      latched_ |= fault::OVER_CURRENT;
      disabled_[COIL_CLU] = true;
    } else if (target < 0.05f * cfg_.clutch_i_max_a || thermal_[COIL_CLU].inhibited() || v48 < cfg_.v48_min) {
      clutch_int_ = 0.0f;
    } else {
      const float err = target - meas;
      clutch_int_ = clampf(clutch_int_ + cfg_.clutch_ki * err * dt_s / v48, -0.3f, 0.3f);
      const float ff = target * thermal_[COIL_CLU].resistance() / v48;
      out.duty[COIL_CLU] = clampf(ff + cfg_.clutch_kp * err + clutch_int_, 0.0f, 1.0f);
    }
  }

  // ---- outputs
  bool any = false;
  for (uint8_t c = 0; c < NUM_COILS; c++) {
    if (disabled_[c]) out.duty[c] = 0.0f;
    if (out.duty[c] > 0.0f) any = true;
    if (duty_prev_[c] > 0.0f && out.duty[c] == 0.0f) off_since_[c] = in.now_ms;
    duty_prev_[c] = out.duty[c];
  }
  out.drv_en = any;
  out.ign_cut = cut_ && (uint32_t)(in.now_ms - t_cut_) < cfg_.cut_max_ms;
  const bool blip_on = blip_ && (uint32_t)(in.now_ms - t_blip_) < blip_ms_;
  out.torque = blip_on ? TorqueReq::Blip : (out.ign_cut ? TorqueReq::Cut : TorqueReq::None);
  float bp = cfg_.blip_target_pct;
  if (bp > cfg_.bspd_throttle_pct - 5.0f) bp = cfg_.bspd_throttle_pct - 5.0f;  // stay clear of the BSPD
  out.blip_pct = blip_on ? bp : 0.0f;
  out.blip_ms = blip_on ? blip_ms_ : 0;
  switch (state_) {
    case State::UpCut: case State::UpFire: case State::UpRelease: out.shift_state = 1; break;
    case State::DnBlip: case State::DnFire: case State::DnRelease: out.shift_state = 2; break;
    case State::NFire: case State::NRelease: out.shift_state = 3; break;
    case State::Fault: out.shift_state = 4; break;
    default: out.shift_state = 0; break;
  }
  out.gear = in.gear;
  out.faults = latched_ | dyn;
  out.last_reject = last_reject_;
  out.last_shift_ms = last_shift_ms_;
  out.shift_id = shift_id_;
}

}  // namespace gear
