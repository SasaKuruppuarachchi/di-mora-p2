#include "gear_inputs.h"

#include <math.h>

namespace gear {

uint8_t GearDecoder::band(float ratio) const {
  for (uint8_t g = 0; g < NUM_POSITIONS; g++) {
    if (fabsf(ratio - cfg_.gear_ratio_nominal[g]) <= cfg_.gear_ratio_tol) return g;
  }
  return GEAR_UNKNOWN;
}

GearReading GearDecoder::update(uint32_t now_ms, float v_sensor, float v_supply, bool neutral_sw) {
  GearReading r{};
  const bool supply_ok = v_supply >= cfg_.sens_supply_min && v_supply <= cfg_.sens_supply_max;
  r.ratio = supply_ok ? v_sensor / v_supply : 0.0f;
  uint8_t g = supply_ok ? band(r.ratio) : GEAR_UNKNOWN;
  bool consistent = true;
  if (neutral_sw) {
    // The neutral switch is the more trustworthy signal for N. If the sensor reads a gear far from
    // N while the switch is closed, one of them is wrong.
    if (g != GEAR_N && g != 1 && g != 2 && g != GEAR_UNKNOWN) consistent = false;
    g = GEAR_N;
  } else if (g == GEAR_N && supply_ok) {
    // Sensor says N but the switch is open: half-way between 1 and 2, treat as transition.
    g = GEAR_UNKNOWN;
  }
  if (first_ || g != candidate_) {
    candidate_ = g;
    candidate_since_ = now_ms;
    first_ = false;
  }
  r.transition = (g == GEAR_UNKNOWN);
  if (g != GEAR_UNKNOWN && (uint32_t)(now_ms - candidate_since_) >= cfg_.gear_settle_ms) stable_ = g;
  // A long time outside every band (not a drum transition) makes the reading invalid.
  const bool lost = (g == GEAR_UNKNOWN) && (uint32_t)(now_ms - candidate_since_) >= 200;
  if (!supply_ok || lost) stable_ = GEAR_UNKNOWN;
  r.gear = stable_;
  r.valid = supply_ok && consistent && stable_ != GEAR_UNKNOWN;
  if (!consistent) r.gear = GEAR_UNKNOWN;
  return r;
}

Request RequestArbiter::update(uint32_t now_ms, bool raw_up, bool raw_dn, bool raw_nbtn, const CanGearReq& can) {
  const bool e_up = up_.update(now_ms, raw_up);
  const bool e_dn = dn_.update(now_ms, raw_dn);
  const bool e_nb = nb_.update(now_ms, raw_nbtn);
  Request hw = Request::None;
  if (e_nb) hw = Request::Neutral;
  else if (e_up && !dn_.state()) hw = Request::Up;
  else if (e_dn && !up_.state()) hw = Request::Down;
  if (hw != Request::None) {
    last_hw_ = hw;
    last_hw_ms_ = now_ms;
    return hw;
  }

  if (can.new_frame) {
    const bool fresh = !can_seen_ || can.counter != can_last_counter_;
    const bool young = (uint32_t)(now_ms - can.rx_ms) <= cfg_.can_req_max_age_ms;
    const uint8_t prev = can_last_req_;
    can_seen_ = true;
    can_last_counter_ = can.counter;
    if (!fresh || !young) return Request::None;  // repeated or late frame: ignore
    can_last_req_ = can.request;
    if (can.request != 0 && can.request <= 3 && can.request != prev) {
      const Request r = static_cast<Request>(can.request);
      // The same paddle push may arrive on both paths (dash also wired to the paddles).
      if (r == last_hw_ && (uint32_t)(now_ms - last_hw_ms_) < cfg_.can_dup_suppress_ms) return Request::None;
      return r;
    }
  }
  return Request::None;
}

}  // namespace gear
