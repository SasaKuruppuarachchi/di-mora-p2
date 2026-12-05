// Gear-position decoding, switch debouncing and request arbitration (2026).
#pragma once
#include <stdint.h>

#include "gear_config.h"

namespace gear {

enum class Request : uint8_t { None = 0, Up = 1, Down = 2, Neutral = 3 };  // = GEAR_REQ.GearRequest

// ------------------------------------------------------------------ gear position
// ASSUMPTION (documented in the README): the MT-07 gear-position sensor gives one voltage plateau
// per drum position, ratiometric to its 5 V supply. The neutral switch overrides to N.
struct GearReading {
  uint8_t gear;      // stable gear 0..6, or GEAR_UNKNOWN
  bool valid;        // sensor plausible (supply OK, inside a band, consistent with the neutral switch)
  bool transition;   // between plateaus right now (drum moving)
  float ratio;       // Vout / Vsupply
};

class GearDecoder {
 public:
  explicit GearDecoder(const Config& cfg) : cfg_(cfg) {}
  // v_sensor: sensor output in volts (before the board divider); v_supply: +5V_SENS.
  GearReading update(uint32_t now_ms, float v_sensor, float v_supply, bool neutral_sw);
  // Raw band lookup, no filtering: 0..6, or GEAR_UNKNOWN.
  uint8_t band(float ratio) const;

 private:
  const Config& cfg_;
  uint8_t candidate_ = GEAR_UNKNOWN;
  uint32_t candidate_since_ = 0;
  uint8_t stable_ = GEAR_UNKNOWN;
  bool first_ = true;
};

// ------------------------------------------------------------------ debounce
// Integrating debouncer: the output changes after the input has been steady for `ms`.
class Debouncer {
 public:
  explicit Debouncer(uint16_t ms = 5) : ms_(ms) {}
  // Returns true on a rising edge (released -> pressed) of the debounced state.
  bool update(uint32_t now_ms, bool raw) {
    if (raw != last_raw_) {
      last_raw_ = raw;
      since_ = now_ms;
    }
    if (raw != state_ && (uint32_t)(now_ms - since_) >= ms_) {
      state_ = raw;
      return state_;
    }
    return false;
  }
  bool state() const { return state_; }

 private:
  uint16_t ms_;
  bool last_raw_ = false, state_ = false;
  uint32_t since_ = 0;
};

// ------------------------------------------------------------------ arbitration
// Hard-wired paddles (primary, 2018) and CAN GEAR_REQ from the dash (redundant, 2026).
struct CanGearReq {
  bool new_frame;   // a GEAR_REQ frame was received since the last call
  uint8_t request;  // GearRequest 0..3
  uint8_t counter;
  uint32_t rx_ms;
};

class RequestArbiter {
 public:
  explicit RequestArbiter(const Config& cfg) : cfg_(cfg), up_(5), dn_(5), nb_(5) {}
  // raw_*: true = switch closed (pin LOW). Returns at most one request event per call.
  Request update(uint32_t now_ms, bool raw_up, bool raw_dn, bool raw_nbtn, const CanGearReq& can);
  bool up_held() const { return up_.state(); }
  bool dn_held() const { return dn_.state(); }

 private:
  const Config& cfg_;
  Debouncer up_, dn_, nb_;
  uint8_t can_last_req_ = 0;
  uint8_t can_last_counter_ = 0;
  bool can_seen_ = false;
  Request last_hw_ = Request::None;
  uint32_t last_hw_ms_ = 0;
};

}  // namespace gear
