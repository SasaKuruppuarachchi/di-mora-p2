#include "clutch_inputs.h"

namespace clutch {

static float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

bool Persist::update(uint32_t now, bool bad, uint16_t ms) {
  if (!bad) {
    pending_ = active_ = false;
    return false;
  }
  if (!pending_) {
    pending_ = true;
    since_ = now;
  }
  if ((uint32_t)(now - since_) >= ms) active_ = true;
  return active_;
}

float paddle_percent(const Config& c, const Calibration& k, float ratio) {
  const float span = k.pad_pulled - k.pad_released;
  if (span > -1e-3f && span < 1e-3f) return 0.0f;
  const float p = 100.0f * (ratio - k.pad_released) / span;
  const float db = c.pad_deadband_pct;
  if (p <= db) return 0.0f;
  if (p >= 100.0f - db) return 100.0f;
  return (p - db) * 100.0f / (100.0f - 2.0f * db);
}

float paddle_to_clutch(const Config& c, float bite_pct, float paddle_pct) {
  const float p = clampf(paddle_pct, 0.0f, 100.0f);
  const float lo = c.map_paddle_lo_pct, hi = c.map_paddle_hi_pct;
  const float z0 = clampf(bite_pct - c.bite_half_width_pct, 1.0f, 98.0f);
  const float z1 = clampf(bite_pct + c.bite_half_width_pct, z0 + 1.0f, 99.0f);
  if (p <= lo) return z0 * p / lo;
  if (p <= hi) return z0 + (z1 - z0) * (p - lo) / (hi - lo);
  return z1 + (100.0f - z1) * (p - hi) / (100.0f - hi);
}

float position_percent(const Calibration& k, float v) {
  const float span = k.pos_v_disengaged - k.pos_v_engaged;
  if (span > -1e-3f && span < 1e-3f) return 0.0f;
  return 100.0f * (v - k.pos_v_engaged) / span;
}

PaddleReading PaddleInput::update(uint32_t now, const Calibration& k, float v_pad, float v_sens, bool can_seen,
                                  float can_pct, uint32_t can_rx_ms) {
  PaddleReading r{};
  r.supply_ok = v_sens >= cfg_.sens_min && v_sens <= cfg_.sens_max;
  r.ratio = r.supply_ok ? v_pad / v_sens : 0.0f;
  const bool bad = !r.supply_ok || r.ratio < cfg_.pad_ratio_min || r.ratio > cfg_.pad_ratio_max;
  r.range_fault = range_.update(now, bad, cfg_.pad_fault_ms);
  // A bad sample is not used even before the fault is declared: hold off by reporting not-ok.
  r.wired_ok = !bad;
  r.wired_pct = r.wired_ok ? paddle_percent(cfg_, k, r.ratio) : 0.0f;
  r.can_ok = can_seen && (uint32_t)(now - can_rx_ms) <= cfg_.can_paddle_max_age_ms;
  const float cpct = clampf(can_pct, 0.0f, 100.0f);
  const float diff = r.wired_pct - cpct;
  r.disagree = disagree_.update(now, r.wired_ok && r.can_ok && (diff > cfg_.pad_disagree_pct || -diff > cfg_.pad_disagree_pct),
                                cfg_.pad_disagree_ms);
  if (r.wired_ok) {
    r.source = PaddleReading::Wired;
    r.paddle_pct = r.wired_pct;
  } else if (r.can_ok && range_.active()) {
    // Fall back only once the wired fault is confirmed; a single glitch keeps the last target (caller).
    r.source = PaddleReading::Can;
    r.paddle_pct = cpct;
  } else {
    r.source = PaddleReading::None;
    r.paddle_pct = 0.0f;
  }
  return r;
}

}  // namespace clutch
