// DI-MORA P2 ETC firmware core -- 2026 RECONSTRUCTION. See etc_core.h.
#include "etc_core.h"

#include <string.h>

namespace etc {

// ================================================================== calibration
Calibration defaultCalibration() {
  Calibration c;
  // Typical values only (Bosch pedal sensor with a half-scale second track, DV-E5 with
  // opposite-slope tracks). The controller refuses to run until a real calibration is saved.
  c.apps1_v0 = 0.60f; c.apps1_v100 = 4.20f;
  c.apps2_v0 = 0.30f; c.apps2_v100 = 2.10f;
  c.tps1_v0 = 0.50f; c.tps1_v100 = 4.50f;
  c.tps2_v0 = 4.50f; c.tps2_v100 = 0.50f;
  c.limp_pct = 8.0f;
  c.spring_return_ms = 0;
  c.valid = false;
  return c;
}

uint16_t crc16(const uint8_t* d, int n) {
  uint16_t crc = 0xFFFF;
  for (int i = 0; i < n; ++i) {
    crc ^= (uint16_t)d[i] << 8;
    for (int b = 0; b < 8; ++b) crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
  }
  return crc;
}

static const uint8_t CAL_MAGIC[4] = {'E', 'T', 'C', '6'};
static const uint16_t CAL_VERSION = 1;

void calToBlob(const Calibration& c, uint8_t* out) {
  memset(out, 0, CAL_BLOB_SIZE);
  memcpy(out, CAL_MAGIC, 4);
  out[4] = CAL_VERSION & 0xFF;
  out[5] = CAL_VERSION >> 8;
  const float f[9] = {c.apps1_v0, c.apps1_v100, c.apps2_v0, c.apps2_v100,
                      c.tps1_v0, c.tps1_v100, c.tps2_v0, c.tps2_v100, c.limp_pct};
  memcpy(out + 6, f, sizeof(f));                 // 36 bytes, little-endian on host and Cortex-M4
  out[42] = c.spring_return_ms & 0xFF;
  out[43] = c.spring_return_ms >> 8;
  const uint16_t crc = crc16(out, 44);
  out[44] = crc & 0xFF;
  out[45] = crc >> 8;
}

bool calFromBlob(const uint8_t* in, Calibration* c) {
  if (memcmp(in, CAL_MAGIC, 4) != 0) return false;
  if ((uint16_t)(in[4] | (in[5] << 8)) != CAL_VERSION) return false;
  if (crc16(in, 44) != (uint16_t)(in[44] | (in[45] << 8))) return false;
  float f[9];
  memcpy(f, in + 6, sizeof(f));
  c->apps1_v0 = f[0]; c->apps1_v100 = f[1]; c->apps2_v0 = f[2]; c->apps2_v100 = f[3];
  c->tps1_v0 = f[4]; c->tps1_v100 = f[5]; c->tps2_v0 = f[6]; c->tps2_v100 = f[7];
  c->limp_pct = f[8];
  c->spring_return_ms = (uint16_t)(in[42] | (in[43] << 8));
  c->valid = true;
  return true;
}

// ================================================================== maps
// Driver/weather maps from the 2018 goals ("adjust pedal response, e.g. wet conditions").
// The 2018 tables are lost; these are 2026 starting points to be tuned on the dyno/track.
const char* const MAP_NAMES[NUM_MAPS] = {"linear", "progressive", "aggressive", "wet"};
static const float MAPS[NUM_MAPS][MAP_POINTS] = {
    {0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100},
    {0, 4, 9, 15, 22, 31, 41, 53, 66, 82, 100},
    {0, 16, 30, 43, 55, 65, 74, 82, 89, 95, 100},
    {0, 5, 10, 15, 21, 27, 34, 42, 51, 60, 70},
};

float mapPedal(int map, float pedal_pct) {
  if (map < 0 || map >= NUM_MAPS) map = 0;
  const float p = clampf(pedal_pct, 0.0f, 100.0f);
  int i = (int)(p / 10.0f);
  if (i >= MAP_POINTS - 1) return MAPS[map][MAP_POINTS - 1];
  const float f = (p - i * 10.0f) / 10.0f;
  return MAPS[map][i] + f * (MAPS[map][i + 1] - MAPS[map][i]);
}

// ================================================================== position controller
void PositionController::reset() {
  i_ = 0.0f;
  d_filt_ = 0.0f;
  primed_ = false;
}

float PositionController::feedForward(float target_pct, float limp_pct) const {
  const float e = target_pct - limp_pct;
  if (absf(e) < SPRING_DEADBAND_PCT) return 0.0f;
  return (e > 0 ? SPRING_PRELOAD : -SPRING_PRELOAD) + SPRING_GAIN * e;
}

float PositionController::step(float target_pct, float pos_pct, float limp_pct, float duty_limit, float dt) {
  if (!primed_) { last_pos_ = pos_pct; primed_ = true; }
  const float err = target_pct - pos_pct;
  const float ff = feedForward(target_pct, limp_pct);
  // derivative on measurement, first-order low-pass
  const float rate = (pos_pct - last_pos_) / dt;
  last_pos_ = pos_pct;
  const float tau = 1.0f / (2.0f * 3.14159265f * PID_D_FC_HZ);
  d_filt_ += (dt / (dt + tau)) * (rate - d_filt_);
  const float p = PID_KP * err;
  const float d = -PID_KD * d_filt_;
  const float unsat = ff + p + i_ + d;
  // conditional integration (anti-windup): do not integrate further into saturation
  const bool sat_hi = unsat >= duty_limit && err > 0;
  const bool sat_lo = unsat <= -duty_limit && err < 0;
  if (!sat_hi && !sat_lo && absf(err) < PID_I_ZONE_PCT) i_ = clampf(i_ + PID_KI * err * dt, -PID_I_LIMIT, PID_I_LIMIT);
  return clampf(ff + p + i_ + d, -duty_limit, duty_limit);
}

// ================================================================== controller
EtcController::EtcController() : cal_(defaultCalibration()), cal_work_(defaultCalibration()) {}

void EtcController::begin(const Calibration& cal, bool cal_valid, bool watchdog_reset, bool enter_cal) {
  cal_ = cal;
  cal_.valid = cal_valid;
  sticky_ = 0;
  if (!cal_valid) sticky_ |= F_CAL_INVALID;
  if (watchdog_reset) sticky_ |= F_WDOG_RESET;
  want_cal_ = enter_cal;
  state_ = ST_INIT;
  started_ = false;
  pid_.reset();
}

void EtcController::enterCal(uint32_t now) {
  state_ = ST_CAL;
  cal_work_ = cal_;
  cal_step_ = CS_IDLE;
  cal_pending_ = CAL_NONE;
  cal_t_ = now;
  want_cal_ = false;
  shift_kind_ = SHIFT_NONE;
  pid_.reset();
}

void EtcController::endShift(uint32_t now) {
  if (shift_kind_ == SHIFT_BLIP) last_blip_end_ = now;
  if (shift_kind_ != SHIFT_NONE) { done_shift_id_ = shift_id_; done_valid_ = true; }
  shift_kind_ = SHIFT_NONE;
}

void EtcController::shiftRequest(uint8_t kind, float blip_pct, uint16_t remaining_ms, uint8_t shift_id,
                                 uint8_t counter, uint32_t now) {
  if (have_shift_counter_ && counter == last_shift_counter_) return;   // duplicate frame
  have_shift_counter_ = true;
  last_shift_counter_ = counter;
  last_shift_frame_ = now;
  if (kind != SHIFT_CUT && kind != SHIFT_BLIP) {                       // none: end any intervention
    if (shift_kind_ != SHIFT_NONE) endShift(now);
    return;
  }
  if (state_ != ST_RUN) return;
  if (shift_kind_ == SHIFT_NONE && done_valid_ && shift_id == done_shift_id_) return;   // this shift is over
  const bool fresh = shift_kind_ == SHIFT_NONE || shift_id != shift_id_ || kind != shift_kind_;
  if (fresh) {
    if (shift_kind_ != SHIFT_NONE) endShift(now);
    if (kind == SHIFT_BLIP && blip_ever_ && (uint32_t)(now - last_blip_end_) < SHIFT_MIN_GAP_MS) return;
    shift_kind_ = kind;
    shift_id_ = shift_id;
    shift_start_ = now;
    if (kind == SHIFT_BLIP) blip_ever_ = true;
  }
  if (kind == SHIFT_BLIP) {
    blip_pct_ = clampf(blip_pct, 0.0f, BLIP_MAX_PCT);
    const uint32_t cap = shift_start_ + BLIP_MAX_MS;
    const uint32_t want = now + remaining_ms;
    shift_end_ = (int32_t)(want - cap) < 0 ? want : cap;
  } else {
    shift_end_ = shift_start_ + CUT_MAX_MS;   // a cut lasts while the GCU keeps requesting it, capped
  }
}

void EtcController::command(uint8_t map_select, uint8_t cal_cmd, uint16_t key, uint32_t now) {
  (void)now;
  if (map_select < NUM_MAPS) pending_map_ = map_select;
  if (cal_cmd == CAL_NONE || key != CAL_KEY) return;
  if (cal_cmd == CAL_ENTER) {
    if ((state_ == ST_INIT || state_ == ST_RUN || state_ == ST_MOTOR_OFF) && pedal_ < PEDAL_RELEASED_PCT) want_cal_ = true;
    return;
  }
  if (state_ == ST_CAL) cal_pending_ = cal_cmd;
}

void EtcController::evaluateSensors(const Inputs& in) {
  const uint32_t now = in.now_ms;
  uint16_t f = 0;
  const auto out = [](float v) { return v < SENSOR_MIN_V || v > SENSOR_MAX_V; };
  if (p_apps1_.update(out(in.apps1_v), now)) f |= F_APPS1_RANGE;
  if (p_apps2_.update(out(in.apps2_v), now)) f |= F_APPS2_RANGE;
  if (p_tps1_.update(out(in.tps1_v), now)) f |= F_TPS1_RANGE;
  if (p_tps2_.update(out(in.tps2_v), now)) f |= F_TPS2_RANGE;
  if (p_bse_.update(out(in.bse_v), now)) f |= F_BSE_RANGE;
  const auto supply_bad = [](float v) { return v < SUPPLY_MIN_V || v > SUPPLY_MAX_V; };
  if (p_sa_.update(supply_bad(in.supply_a_v), now)) f |= F_SUPPLY_A;
  if (p_sb_.update(supply_bad(in.supply_b_v), now)) f |= F_SUPPLY_B;
  if (in.battery_v < BATTERY_LOW_V) f |= F_BATTERY_LOW;

  apps1_ = toPct(in.apps1_v, cal_.apps1_v0, cal_.apps1_v100);
  apps2_ = toPct(in.apps2_v, cal_.apps2_v0, cal_.apps2_v100);
  tps1_ = toPct(in.tps1_v, cal_.tps1_v0, cal_.tps1_v100);
  tps2_ = toPct(in.tps2_v, cal_.tps2_v0, cal_.tps2_v100);
  // pedal: the lower of the two sensors (conservative); position: mean of the two tracks
  pedal_ = clampf(apps1_ < apps2_ ? apps1_ : apps2_, 0.0f, 100.0f);
  pos_ = clampf(0.5f * (tps1_ + tps2_), 0.0f, 100.0f);
  if (p_apps_dev_.update(absf(apps1_ - apps2_) > APPS_DEV_PCT, now)) f |= F_APPS_DEV;
  if (p_tps_dev_.update(absf(tps1_ - tps2_) > TPS_DEV_PCT, now)) f |= F_TPS_DEV;

  brake_ = in.bse_v > BSE_BRAKE_ON_V;
  if (BRAKE_APPS_CHECK) {
    if (brake_ && pedal_ > BRAKE_APPS_TRIP_PCT) brake_apps_latched_ = true;
    if (pedal_ < BRAKE_APPS_RESET_PCT) brake_apps_latched_ = false;
    if (brake_apps_latched_) f |= F_BRAKE_APPS;
  }

  const float ia = absf(in.motor_current_a);
  if (ia > CURRENT_TRIP_A) f |= F_OVERCURRENT;
  duty_limit_ = p_curr_.update(ia > CURRENT_LIMIT_A, now) ? 0.3f : DUTY_MAX;

  if (p_bspd_.update(!in.bspd_ok, now)) f |= F_BSPD;
  // latching and sticky faults survive the per-cycle recomputation
  faults_ = f | sticky_ | (faults_ & (F_TARGET_DEV | F_BSPD | F_OVERCURRENT));
}

const Outputs& EtcController::step(const Inputs& in) {
  const uint32_t now = in.now_ms;
  if (!started_) { started_ = true; t0_ = now; }
  evaluateSensors(in);

  const bool button_edge = in.cal_button && !button_prev_;
  button_prev_ = in.cal_button;

  if ((faults_ & F_BSPD) && state_ != ST_SDC_OPEN) state_ = ST_BSPD;

  switch (state_) {
    case ST_INIT:
      if ((uint32_t)(now - t0_) >= STARTUP_MS) {
        if (want_cal_) enterCal(now);
        else if (faults_ & MOTOR_OFF_FAULTS) { state_ = ST_MOTOR_OFF; clear_timing_ = false; }
        else { state_ = ST_RUN; pid_.reset(); p_target_.reset(); }
      }
      break;
    case ST_RUN:
      if (want_cal_) { enterCal(now); break; }
      if (faults_ & MOTOR_OFF_FAULTS) { state_ = ST_MOTOR_OFF; clear_timing_ = false; endShift(now); break; }
      break;
    case ST_MOTOR_OFF:
      if (want_cal_) { enterCal(now); break; }
      if (!(faults_ & MOTOR_OFF_FAULTS) && pedal_ < PEDAL_RELEASED_PCT) {
        if (!clear_timing_) { clear_timing_ = true; clear_since_ = now; }
        if ((uint32_t)(now - clear_since_) >= RECOVER_MS) { state_ = ST_RUN; pid_.reset(); p_target_.reset(); }
      } else {
        clear_timing_ = false;
      }
      break;
    case ST_CAL:
      if (button_edge) {
        static const uint8_t next[16] = {CAL_PEDAL_RELEASED, CAL_PEDAL_FULL, CAL_THROTTLE_SWEEP, 0, 0, 0, 0,
                                         CAL_SAVE, CAL_EXIT, 0, 0, 0, 0, 0, 0, CAL_EXIT};
        if (next[cal_step_ & 15]) cal_pending_ = next[cal_step_ & 15];
      }
      runCalibration(in);
      break;
    case ST_SDC_OPEN:
    case ST_BSPD:
      break;
  }

  // ---------------------------------------------------------------- outputs
  out_.duty = 0.0f;
  out_.motor_enable = false;
  if (state_ == ST_RUN) {
    if (pending_map_ < NUM_MAPS && pedal_ < PEDAL_RELEASED_PCT) { map_ = pending_map_; pending_map_ = 0xFF; }
    float t = mapPedal(map_, pedal_);
    if (shift_kind_ != SHIFT_NONE) {
      if ((int32_t)(now - shift_end_) >= 0 || (uint32_t)(now - last_shift_frame_) > SHIFT_FRAME_TIMEOUT_MS) {
        endShift(now);
      } else if (shift_kind_ == SHIFT_BLIP) {
        if (blip_pct_ > t) t = blip_pct_;
      } else {
        t = 0.0f;
      }
    }
    target_ = clampf(t, 0.0f, 100.0f);
    if (p_target_.update(absf(pos_ - target_) > TARGET_DEV_PCT, now)) {
      faults_ |= F_TARGET_DEV;
      state_ = ST_SDC_OPEN;
    } else {
      out_.duty = pid_.step(target_, pos_, cal_.limp_pct, duty_limit_, DT_S);
      out_.motor_enable = true;
    }
  } else if (state_ == ST_CAL) {
    out_.duty = 0.0f;
    if (cal_step_ == CS_SWEEP_CLOSE) { out_.duty = CAL_CLOSE_DUTY; out_.motor_enable = true; }
    if (cal_step_ == CS_SWEEP_OPEN) { out_.duty = CAL_OPEN_DUTY; out_.motor_enable = true; }
    target_ = 0.0f;
  } else {
    target_ = state_ == ST_INIT ? 0.0f : cal_.limp_pct;   // spring position when unpowered
  }
  if (state_ != ST_RUN) pid_.reset();
  out_.sdc_ok = state_ == ST_RUN || state_ == ST_MOTOR_OFF || state_ == ST_CAL;
  out_.fault_led = state_ != ST_RUN || (faults_ & ~F_BATTERY_LOW) != 0;
  return out_;
}

// ================================================================== calibration mode
// Steps (CAN ETC_CMD.CalCommand or the CAL button, in this order):
//   2 pedal released -> 3 pedal fully pressed -> 4 throttle sweep (automatic) -> 5 save -> 6 exit
// Engine OFF, IBT-2 powered. The sweep drives the plate against both stops and measures the
// spring return time; a slow return (> SPRING_RETURN_MAX_MS) fails the calibration.
void EtcController::runCalibration(const Inputs& in) {
  const uint32_t now = in.now_ms;
  const uint8_t cmd = cal_pending_;
  cal_pending_ = CAL_NONE;
  const auto in_range = [](float v) { return v >= SENSOR_MIN_V && v <= SENSOR_MAX_V; };

  if (cmd == CAL_ABORT || (cmd == CAL_EXIT && cal_step_ != CS_SAVED && cal_step_ != CS_ERROR && cal_step_ != CS_IDLE)) {
    state_ = ST_INIT; t0_ = now; cal_step_ = CS_IDLE; return;
  }
  if (cmd == CAL_EXIT) { state_ = ST_INIT; t0_ = now; cal_step_ = CS_IDLE; return; }

  if (faults_ & F_OVERCURRENT) { cal_step_ = CS_ERROR; return; }

  switch (cmd) {
    case CAL_PEDAL_RELEASED:
      if (in_range(in.apps1_v) && in_range(in.apps2_v)) {
        cal_work_.apps1_v0 = in.apps1_v; cal_work_.apps2_v0 = in.apps2_v; cal_step_ = CS_PEDAL_RELEASED_OK;
      } else cal_step_ = CS_ERROR;
      return;
    case CAL_PEDAL_FULL:
      if (cal_step_ == CS_PEDAL_RELEASED_OK && in_range(in.apps1_v) && in_range(in.apps2_v) &&
          absf(in.apps1_v - cal_work_.apps1_v0) >= CAL_MIN_APPS_SPAN_V &&
          absf(in.apps2_v - cal_work_.apps2_v0) >= CAL_MIN_APPS_SPAN_V * 0.5f) {
        cal_work_.apps1_v100 = in.apps1_v; cal_work_.apps2_v100 = in.apps2_v; cal_step_ = CS_PEDAL_FULL_OK;
      } else cal_step_ = CS_ERROR;
      return;
    case CAL_THROTTLE_SWEEP:
      if (cal_step_ == CS_PEDAL_FULL_OK || cal_step_ == CS_SWEEP_OK) { cal_step_ = CS_SWEEP_REST; cal_t_ = now; }
      else cal_step_ = CS_ERROR;
      return;
    case CAL_SAVE:
      if (cal_step_ == CS_SWEEP_OK) {
        cal_work_.valid = true;
        cal_ = cal_work_;
        cal_dirty_ = true;
        sticky_ &= ~F_CAL_INVALID;
        faults_ &= ~F_CAL_INVALID;
        cal_step_ = CS_SAVED;
      } else cal_step_ = CS_ERROR;
      return;
    default:
      break;
  }

  const uint32_t el = now - cal_t_;
  switch (cal_step_) {
    case CS_SWEEP_REST:   // motor off: spring rest (limp) position
      if (el >= CAL_PHASE_MS) { cal_rest_ = in.tps1_v; cal_min2_ = in.tps2_v; cal_step_ = CS_SWEEP_CLOSE; cal_t_ = now; }
      break;
    case CS_SWEEP_CLOSE:  // driven against the idle stop
      if (el >= CAL_PHASE_MS) { cal_min1_ = in.tps1_v; cal_max2_ = in.tps2_v; cal_step_ = CS_SWEEP_OPEN; cal_t_ = now; }
      break;
    case CS_SWEEP_OPEN:   // driven against the WOT stop
      if (el >= CAL_PHASE_MS) {
        cal_max1_ = in.tps1_v;
        const float tps2_open = in.tps2_v;
        if (!in_range(cal_min1_) || !in_range(cal_max1_) || !in_range(cal_max2_) || !in_range(tps2_open) ||
            absf(cal_max1_ - cal_min1_) < CAL_MIN_TPS_SPAN_V || absf(tps2_open - cal_max2_) < CAL_MIN_TPS_SPAN_V) {
          cal_step_ = CS_ERROR;
          break;
        }
        cal_work_.tps1_v0 = cal_min1_; cal_work_.tps1_v100 = cal_max1_;
        cal_work_.tps2_v0 = cal_max2_; cal_work_.tps2_v100 = tps2_open;
        cal_work_.limp_pct = clampf(toPct(cal_rest_, cal_min1_, cal_max1_), 0.0f, 50.0f);
        cal_step_ = CS_SWEEP_RETURN;
        cal_t_ = now;
      }
      break;
    case CS_SWEEP_RETURN: {  // motor off: time the spring return from WOT to limp
      const float p = toPct(in.tps1_v, cal_work_.tps1_v0, cal_work_.tps1_v100);
      if (absf(p - cal_work_.limp_pct) < 3.0f) {
        cal_work_.spring_return_ms = (uint16_t)el;
        cal_step_ = el <= SPRING_RETURN_MAX_MS ? CS_SWEEP_OK : CS_ERROR;
      } else if (el > 2 * SPRING_RETURN_MAX_MS) {
        cal_work_.spring_return_ms = (uint16_t)el;
        cal_step_ = CS_ERROR;
      }
      break;
    }
    default:
      break;
  }
}

}  // namespace etc
