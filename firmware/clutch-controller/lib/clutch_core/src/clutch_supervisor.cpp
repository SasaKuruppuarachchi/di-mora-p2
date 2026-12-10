#include "clutch_supervisor.h"

#include <math.h>

namespace clutch {

static float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
static constexpr float DT = 0.001f;        // 1 kHz tick
static constexpr uint16_t INIT_MS = 50;    // sensors settle, first CAN frames

Supervisor::Supervisor(const Config& c, const Calibration& k)
    : cfg_(c), cal_(k), cal_work_(k), paddle_(c), pc_(c), launch_on_(c.launch_enabled) {}

void Supervisor::enter(State s, float pos, uint32_t now) {
  if (s == state_) return;
  if (s == State::Disabled || s == State::Calibration || state_ == State::Disabled || state_ == State::Init ||
      state_ == State::Calibration) {
    // (re)start the loop from where the actuator is, no set-point jump
    pc_.reset(pos);
    rl_.reset(clampf(pos, 0.0f, 100.0f));
    pad_target_ = clampf(pos, 0.0f, 100.0f);
  }
  if (s == State::Launch) {
    launch_t0_ = now;
    launch_target_ = 100.0f;
  }
  if (s == State::Calibration) cal_work_ = cal_;
  state_ = s;
  state_ms_ = now;
}

// Returns true if the bridge must be off. Sets the corresponding fault bits.
bool Supervisor::hard_faults(const Inputs& in, const PaddleReading& pr, uint32_t now, uint16_t& flags) {
  // position sensor
  const bool pos_bad = in.v_pos < cfg_.pos_v_min || in.v_pos > cfg_.pos_v_max;
  if (pos_bad_.update(now, pos_bad, cfg_.pos_fault_ms)) flags |= fault::POS_RANGE;
  // 12 V bridge-supply window (F17) with hysteresis
  const bool out_win = in.v_bridge < cfg_.vbr_min || in.v_bridge > cfg_.vbr_max;
  if (vbr_bad_.update(now, out_win, 50)) vbr_off_ = true;
  if (vbr_off_ && in.v_bridge >= cfg_.vbr_min + cfg_.vbr_hyst && in.v_bridge <= cfg_.vbr_max - cfg_.vbr_hyst) vbr_off_ = false;
  if (vbr_off_) flags |= fault::BRIDGE_SUPPLY;
  // bridge temperature with hysteresis
  if (in.t_bridge_c > cfg_.t_bridge_max_c) hot_ = true;
  else if (in.t_bridge_c < cfg_.t_bridge_clear_c) hot_ = false;
  if (hot_) flags |= fault::OVER_TEMP;
  // over-current: instantaneous level for i_trip_ms, motor thermal I^2 filter, gate-driver fault
  const float ia = fabsf(in.i_motor_a);
  i2_ += (ia * ia - i2_) * (DT / cfg_.i_rms_tau_s);
  const bool inst = oc_inst_.update(now, ia > cfg_.i_trip_a, cfg_.i_trip_ms);
  const bool gate = gate_.update(now, in.gate_fault, cfg_.gate_fault_ms);
  const bool rms = i2_ > cfg_.i_rms_trip_a * cfg_.i_rms_trip_a;
  if (!oc_latched_ && (inst || gate || rms)) {
    oc_latched_ = true;
    trip_ms_ = now;
    if (oc_trips_ < 255) oc_trips_++;
  }
  // re-arm: paddle released (or no paddle reading at all), delay elapsed, current gone, retries left
  const bool released = pr.source == PaddleReading::None || pr.paddle_pct <= cfg_.pad_released_pct;
  if ((oc_latched_ || track_latched_) && released && (uint32_t)(now - trip_ms_) >= cfg_.rearm_delay_ms &&
      !inst && !gate && rms == false && rearms_ < cfg_.oc_max_rearms) {
    oc_latched_ = track_latched_ = false;
    rearms_++;
  }
  if (oc_latched_) flags |= fault::OVER_CURRENT;
  return (flags & fault::POS_RANGE) || vbr_off_ || hot_ || oc_latched_ || track_latched_;
}

void Supervisor::run_calibration(const Inputs& in, const PaddleReading& pr, Outputs& out) {
  const uint32_t now = in.now_ms;
  const bool engine_off = !in.rpm_seen || (uint32_t)(now - in.rpm_rx_ms) > cfg_.rpm_stale_ms || in.rpm < cfg_.cal_rpm_max;
  if (!engine_off) {  // engine started: abort, keep the old calibration
    enter(State::Ready, out.pos_pct, now);
    return;
  }
  if (in.cmd_new && in.cal_key == cfg_.cal_key) {
    switch (in.cal_command) {
      case CalCommand::StoreEngaged:
        if (pr.wired_ok && pr.wired_pct <= cfg_.pad_released_pct + 5.0f) {
          cal_work_.pos_v_engaged = in.v_pos;
          cal_work_.pad_released = pr.ratio;
        }
        break;
      case CalCommand::StoreDisengaged:
        if (pr.wired_ok) {
          cal_work_.pos_v_disengaged = in.v_pos;
          cal_work_.pad_pulled = pr.ratio;
        }
        break;
      case CalCommand::SetBite: cal_work_.bite_pct = in.cmd_bite_pct; break;
      case CalCommand::Save:
        if (calibration_ok(cfg_, cal_work_)) {
          cal_ = cal_work_;
          cal_.valid = true;
          out.cal_save = true;
        }
        break;
      case CalCommand::Exit: enter(State::Ready, out.pos_pct, now); return;
      case CalCommand::Abort:
        cal_work_ = cal_;
        enter(State::Ready, out.pos_pct, now);
        return;
      default: break;
    }
  }
  // Open loop: the operator pulls the paddle to move the actuator until the clutch is free. Duty is proportional
  // to the paddle (raw ratio between the nominal 0.1 and 0.9 ends, so a missing paddle calibration does not matter),
  // and cut while the current is above the software limit.
  float p = pr.wired_ok ? clampf((pr.ratio - 0.10f) / 0.80f, 0.0f, 1.0f) : 0.0f;
  if (fabsf(in.i_motor_a) > cfg_.i_limit_a) p = 0.0f;
  out.duty = p * cfg_.cal_duty_max;
  out.bridge_en = true;
  out.source = Source::Calibration;
  out.target_pct = out.pos_pct;
}

void Supervisor::step(const Inputs& in, Outputs& out) {
  const uint32_t now = in.now_ms;
  if (!started_) {
    started_ = true;
    start_ms_ = state_ms_ = now;
  }
  out.cal_save = false;
  uint16_t flags = 0;

  // ---------------------------------------------------------------- inputs
  const PaddleReading pr = paddle_.update(now, cal_, in.v_pad, in.v_sens, in.gear_req_seen, in.can_paddle_pct, in.gear_req_rx_ms);
  if (pr.range_fault) flags |= fault::PAD_RANGE;
  if (pad_sup_.update(now, !pr.supply_ok, cfg_.pad_fault_ms)) flags |= fault::PAD_SUPPLY;
  if (pr.disagree) flags |= fault::PAD_DISAGREE;
  const float pos_raw = position_percent(cal_, in.v_pos);
  out.pos_pct = clampf(pos_raw, 0.0f, 100.0f);
  out.paddle_pct = pr.paddle_pct;
  out.i_a = in.i_motor_a;
  out.bite_pct = cal_.bite_pct;

  const bool gear_req_fresh = in.gear_req_seen && (uint32_t)(now - in.gear_req_rx_ms) <= cfg_.gear_req_timeout_ms;
  if (!gear_req_fresh && (in.gear_req_seen || (uint32_t)(now - start_ms_) > cfg_.gear_req_timeout_ms))
    flags |= fault::GEAR_REQ_TIMEOUT;
  const bool rpm_fresh = in.rpm_seen && (uint32_t)(now - in.rpm_rx_ms) <= cfg_.rpm_stale_ms;
  if (!rpm_fresh) flags |= fault::RPM_STALE;
  const bool gear_fresh = in.gear_seen && (uint32_t)(now - in.gear_rx_ms) <= cfg_.gear_stale_ms;
  const bool speed_fresh = in.speed_seen && (uint32_t)(now - in.speed_rx_ms) <= cfg_.speed_stale_ms;
  if (v12_low_.update(now, in.v12 < cfg_.v12_low, 100)) flags |= fault::LOGIC_LOW;
  if (!cal_.valid) flags |= fault::NO_CAL;
  if (in.watchdog_reset) flags |= fault::WATCHDOG;
  // engine speed history (one sample per received frame) for "falling"
  if (in.rpm_seen && in.rpm_rx_ms != last_rpm_rx_) {
    prev_rpm_ = last_rpm_;
    last_rpm_ = in.rpm;
    last_rpm_rx_ = in.rpm_rx_ms;
  }
  // run-time launch mode (no key needed)
  if (in.cmd_new && in.launch_mode != LaunchMode::Keep) launch_on_ = in.launch_mode == LaunchMode::On;

  // GCU clutch request: valid while fresh and inside its hold budget
  const uint32_t creq_age = (uint32_t)(now - in.creq_rx_ms);
  const bool creq_live = in.creq_seen && in.creq != ClutchRequest::None && creq_age <= in.creq_hold_ms;
  if (creq_live && creq_age > cfg_.clutch_req_timeout_ms) creq_timeout_ = true;
  else if (in.creq_seen && creq_age <= cfg_.clutch_req_timeout_ms) creq_timeout_ = false;
  if (creq_timeout_) flags |= fault::CLUTCH_REQ_TIMEOUT;
  const bool assist_req = creq_live && creq_age <= cfg_.clutch_req_timeout_ms;

  const bool hard = hard_faults(in, pr, now, flags);
  out.oc_trips = oc_trips_;

  // ---------------------------------------------------------------- init / disabled
  if (state_ == State::Init) {
    if ((uint32_t)(now - start_ms_) < INIT_MS) {
      out.duty = 0;
      out.bridge_en = false;
      out.state = state_;
      out.source = Source::None;
      out.target_pct = out.pos_pct;
      out.faults = flags;
      return;
    }
    enter(hard ? State::Disabled : State::Ready, pos_raw, now);
  }
  if (hard) {
    enter(State::Disabled, pos_raw, now);
    as_active_ = false;
  } else if (state_ == State::Disabled) {
    enter(State::Ready, pos_raw, now);
  }
  if (state_ == State::Disabled) {
    out.duty = 0;
    out.bridge_en = false;
    out.state = state_;
    out.source = Source::None;
    out.target_pct = out.pos_pct;
    out.faults = flags;
    return;
  }

  // ---------------------------------------------------------------- calibration
  if (state_ == State::Calibration) {
    run_calibration(in, pr, out);
    if (state_ == State::Calibration) {
      out.state = state_;
      out.faults = flags;
      return;
    }
  }
  const bool released = pr.source != PaddleReading::None && pr.paddle_pct <= cfg_.pad_released_pct;
  const bool engine_off = !rpm_fresh || in.rpm < cfg_.cal_rpm_max;
  if (in.cmd_new && in.cal_command == CalCommand::Enter && in.cal_key == cfg_.cal_key && engine_off && released &&
      (state_ == State::Ready || state_ == State::Degraded)) {
    enter(State::Calibration, pos_raw, now);
    out.target_pct = out.pos_pct;
    out.duty = 0;
    out.bridge_en = true;
    out.state = state_;
    out.source = Source::Calibration;
    out.faults = flags;
    return;
  }

  // ---------------------------------------------------------------- driver paddle target
  bool degraded = false;
  Source pad_src = Source::None;
  if (pr.source == PaddleReading::Wired) {
    pad_target_ = paddle_to_clutch(cfg_, cal_.bite_pct, pr.paddle_pct);
    pad_src = Source::Paddle;
  } else if (pr.source == PaddleReading::Can) {
    pad_target_ = paddle_to_clutch(cfg_, cal_.bite_pct, pr.paddle_pct);
    pad_src = Source::PaddleCan;
  } else if (!pr.range_fault && pr.supply_ok) {
    // transient bad sample: hold the last target until the fault is confirmed
  } else {
    degraded = true;
    pad_target_ = clampf(pad_target_ - cfg_.degraded_engage_pct_s * DT, 0.0f, 100.0f);
  }
  float target = pad_target_;
  Source src = pad_src;
  State st = degraded ? State::Degraded : State::Ready;

  // automatic functions need fresh CAN data and a real calibration
  const bool autos_ok = !degraded && rpm_fresh && gear_fresh && cal_.valid;

  // ---------------------------------------------------------------- launch
  const bool launch_cond = launch_on_ && autos_ok && gear_req_fresh && in.launch_arm && speed_fresh &&
                           in.speed_kmh <= cfg_.launch_max_kmh && in.gear == 1;
  if (state_ == State::Launch) {
    const uint32_t t = now - launch_t0_;
    const float start = clampf(cal_.bite_pct + cfg_.launch_bite_offset_pct, 0.0f, 100.0f);
    if (t < cfg_.launch_bite_ms) {
      launch_target_ = start;
    } else {
      float f = 1.0f;
      if (rpm_fresh && t < cfg_.launch_max_ms)
        f = clampf((in.rpm - cfg_.launch_rpm_bog) / (cfg_.launch_rpm_min - cfg_.launch_rpm_bog), 0.0f, 1.0f);
      launch_target_ = clampf(launch_target_ - f * start / cfg_.launch_ramp_ms, 0.0f, 100.0f);
      if (launch_target_ > start) launch_target_ = start;
    }
    if (pr.paddle_pct >= cfg_.launch_abort_paddle_pct || degraded) {
      enter(State::Ready, pos_raw, now);  // driver took over (the paddle target is already the larger one)
    } else if (launch_target_ <= 0.0f) {
      enter(State::Ready, pos_raw, now);
    } else {
      st = State::Launch;
      if (launch_target_ >= target) {
        target = launch_target_;
        src = Source::Launch;
      }
    }
  } else if (state_ == State::LaunchArmed) {
    if (!launch_cond) {
      enter(State::Ready, pos_raw, now);
    } else if (pr.paddle_pct < cfg_.launch_release_pct) {
      enter(State::Launch, pos_raw, now);
      launch_target_ = clampf(cal_.bite_pct + cfg_.launch_bite_offset_pct, 0.0f, 100.0f);
      st = State::Launch;
      if (launch_target_ >= target) {
        target = launch_target_;
        src = Source::Launch;
      }
    } else {
      st = State::LaunchArmed;
    }
  } else if (launch_cond && pr.paddle_pct >= cfg_.pad_full_pct && !as_active_) {
    enter(State::LaunchArmed, pos_raw, now);
    st = State::LaunchArmed;
  }
  const bool launching = st == State::Launch || st == State::LaunchArmed;

  // ---------------------------------------------------------------- GCU assist
  if (!degraded && assist_req && !launching) {
    const float a = in.creq == ClutchRequest::Disengage ? 100.0f : cal_.bite_pct;
    if (a > target) {
      target = a;
      src = Source::Gcu;
      st = State::Assist;
    }
  }

  // ---------------------------------------------------------------- anti-stall
  const bool as_allowed = cfg_.antistall_enabled && autos_ok && !launching;
  const bool in_gear = in.gear >= 1 && in.gear <= 6;
  if (!as_allowed) {
    as_active_ = false;
  } else if (!as_active_) {
    const bool falling = last_rpm_ < prev_rpm_;
    if (in_gear && in.rpm > cfg_.as_rpm_engine_off &&
        (in.rpm < cfg_.as_rpm_hard || (in.rpm < cfg_.as_rpm_enter && falling))) {
      as_active_ = true;
      as_exit_pending_ = false;
    }
  } else {
    if (!in_gear || in.rpm < cfg_.as_rpm_engine_off) {
      as_active_ = false;
    } else if (in.rpm > cfg_.as_rpm_exit) {
      if (!as_exit_pending_) {
        as_exit_pending_ = true;
        as_exit_since_ = now;
      }
      if ((uint32_t)(now - as_exit_since_) >= cfg_.as_exit_ms) as_active_ = false;
    } else {
      as_exit_pending_ = false;
    }
  }
  if (as_active_) as_target_ = 100.0f;
  else as_target_ = clampf(as_target_ - cfg_.as_release_pct_s * DT, 0.0f, 100.0f);
  if (as_allowed && as_target_ > target) {
    target = as_target_;
    src = Source::AntiStall;
    st = State::AntiStall;
  }
  if (!as_allowed) as_target_ = 0.0f;

  if (st != state_) enter(st, pos_raw, now);

  // ---------------------------------------------------------------- loop
  const float down = state_ == State::Launch ? 2000.0f : (degraded ? 1000.0f : cfg_.rate_engage_pct_s);
  const float tgt = rl_.step(target, cfg_.rate_disengage_pct_s, down, DT);
  out.duty = pc_.step(tgt, pos_raw, in.i_motor_a, in.v_bridge, DT);
  out.bridge_en = true;
  out.target_pct = tgt;
  out.source = src;
  out.state = state_;

  // tracking error (only while the loop is closed and not limited by the rate limiter or current)
  const bool track_bad = !pc_.parked() && fabsf(tgt - pos_raw) > cfg_.track_err_pct;
  if (track_flag_.update(now, track_bad, cfg_.track_flag_ms)) flags |= fault::TRACKING;
  if (track_dis_.update(now, track_bad, cfg_.track_disable_ms) && !track_latched_) {
    track_latched_ = true;
    trip_ms_ = now;
  }
  out.faults = flags;
}

}  // namespace clutch
