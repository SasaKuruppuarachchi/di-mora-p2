// Driver inputs (debounce, short/long press), OLED page selection and display brightness.
#pragma once
#include <stdint.h>
#include "dash_config.h"

namespace dash {

// Input channels. The order of the first eight is the DASH_INPUTS.Buttons bit order (see dashboard.md).
enum Input : uint8_t {
  IN_WBTN_L = 0, IN_WBTN_R, IN_PBTN1, IN_PBTN2, IN_PBTN3, IN_GREEN, IN_MAP, IN_SDC,
  IN_PAD_UP, IN_PAD_DN, IN_NBTN, IN_COUNT
};

struct InputEvents {
  uint16_t pressed;    // bit per Input: went active this update
  uint16_t released;   // went inactive (after a short press, i.e. no long-press event was given)
  uint16_t long_press; // held for long_press_ms (once per press)
  uint16_t state;      // debounced state
};

// Integrating debouncer for all channels, called every 1 ms (or slower; it uses the time stamps).
class Inputs {
 public:
  Inputs(uint16_t debounce_ms, uint16_t long_press_ms) : deb_(debounce_ms), long_(long_press_ms) {}
  // raw: bit per Input, 1 = active (button pressed / SDC closed)
  InputEvents update(uint32_t now_ms, uint16_t raw);
  uint16_t state() const { return state_; }

 private:
  uint16_t deb_, long_;
  uint16_t state_ = 0, last_raw_ = 0, long_given_ = 0;
  uint32_t raw_since_[IN_COUNT] = {};
  uint32_t press_ms_[IN_COUNT] = {};
};

enum class Page : uint8_t { Race = 0, Temps, Electrical, Inputs, Diag, Count };
const char* page_name(Page p);

enum class BrightMode : uint8_t { Auto = 0, Day, Night, Count };
const char* bright_mode_name(BrightMode m);

class Brightness {
 public:
  explicit Brightness(const BrightConfig& c) : c_(c) {}
  // als_v: TEPT4400 pin voltage. dt_ms since the last call. Returns 0..255.
  uint8_t update(float als_v, uint32_t dt_ms);
  void set_mode(BrightMode m) { mode_ = m; }
  void next_mode() { mode_ = (BrightMode)(((uint8_t)mode_ + 1) % (uint8_t)BrightMode::Count); }
  BrightMode mode() const { return mode_; }
  uint8_t level() const { return (uint8_t)(level_ + 0.5f); }

 private:
  const BrightConfig& c_;
  BrightMode mode_ = BrightMode::Auto;
  float level_ = -1.0f;
};

// What the driver controls do. Kept apart from the Arduino code so the mapping is tested.
struct UiState {
  Page page = Page::Race;
  bool ack_request = false;        // acknowledge the shown warning (one-shot)
  bool log_marker = false;         // LOG_MARKER request (set for one DASH_INPUTS frame)
  bool launch_arm = false;
  bool wet_map = false;
  uint8_t gear_request = 0;        // GEAR_REQ.GearRequest to send (OWNER mode only)
  uint32_t gear_request_until = 0;
};

// Apply one set of input events: pages, acknowledge, brightness mode, log marker, launch, gear requests.
//   PBTN1 short: page back      PBTN2 short / WBTN_R short: page forward
//   PBTN3 short / WBTN_L short: acknowledge warning       PBTN3 long: brightness mode Auto -> Day -> Night
//   WBTN_L long: log marker     GREEN held: launch arm    MAP switch: wet map
//   paddles/neutral (OWNER mode): GearRequest 1/2/3 held for 100 ms (5 GEAR_REQ frames), then 0
void ui_apply(UiState& ui, Brightness& br, const InputEvents& ev, GearReqMode mode, uint32_t now_ms);

}  // namespace dash
