// DI-MORA P2 clutch control unit -- 2026 ADDITION. Paddle and position-sensor conditioning.
#pragma once
#include <stdint.h>

#include "clutch_config.h"

namespace clutch {

// Range check with persistence: `bad` must hold for `ms` before the fault is set; it clears as soon as the
// input is good again (the consumer decides what latches).
class Persist {
 public:
  bool update(uint32_t now, bool bad, uint16_t ms);
  bool active() const { return active_; }

 private:
  bool active_ = false, pending_ = false;
  uint32_t since_ = 0;
};

// Calibrated paddle travel in % from the ratiometric reading (CLUTCH_PAD / +5V_SENS), with end deadbands.
float paddle_percent(const Config& c, const Calibration& k, float ratio);

// Paddle % -> clutch target %: three linear segments, the friction zone (bite +- half width) spread over the
// middle of the paddle travel. Monotonic, 0 -> 0, 100 -> 100.
float paddle_to_clutch(const Config& c, float bite_pct, float paddle_pct);

// Position sensor voltage -> clutch position % (0 engaged, 100 disengaged), unclamped (may be < 0 or > 100).
float position_percent(const Calibration& k, float v);

struct PaddleReading {
  float paddle_pct;     // selected driver paddle 0..100 (valid only if source != None)
  float wired_pct;      // wired paddle (valid if wired_ok)
  float ratio;          // raw wired ratio
  bool wired_ok;
  bool can_ok;
  bool supply_ok;       // +5V_SENS in range
  bool range_fault;     // wired paddle out of range (or supply bad), persistent
  bool disagree;        // wired vs CAN
  enum Source : uint8_t { None = 0, Wired = 1, Can = 2 } source;
};

// Selects the driver's clutch request: the wired paddle (primary), else the dash's CAN copy
// (GEAR_REQ.ClutchPaddle), else none.
class PaddleInput {
 public:
  explicit PaddleInput(const Config& c) : cfg_(c) {}
  // v_pad / v_sens at the pins; can_pct/can_rx_ms/can_seen from GEAR_REQ.
  PaddleReading update(uint32_t now, const Calibration& k, float v_pad, float v_sens, bool can_seen, float can_pct,
                       uint32_t can_rx_ms);

 private:
  const Config& cfg_;
  Persist range_, disagree_;
};

}  // namespace clutch
