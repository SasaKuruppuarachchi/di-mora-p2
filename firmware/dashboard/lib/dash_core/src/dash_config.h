// DI-MORA P2 dashboard configuration (2026 reconstruction). All numbers are assumptions unless noted;
// the 2018 values are lost. Engine numbers follow the main control board (Yamaha MT-07 CP2 assumption).
#pragma once
#include <stdint.h>

namespace dash {

constexpr uint8_t kMaxLeds = 32;
constexpr uint8_t kGears = 7;  // index 0 = neutral, 1..6

// How the dash uses GEAR_REQ (0x0A0). The paddles are wired straight to the GCU (2018 blog); the dash only
// taps them. MONITOR: GEAR_REQ.GearRequest is always 0 (LaunchArm and ClutchPaddle are still sent).
// OWNER: the dash also sends paddle pushes as GearRequest (the GCU de-duplicates against its own inputs).
enum class GearReqMode : uint8_t { Monitor = 0, Owner = 1 };

struct ShiftConfig {
  uint16_t start_rpm[kGears];  // first LED on
  uint16_t full_rpm[kGears];   // all LEDs on = shift now
  uint16_t limiter_rpm;        // at or above: all LEDs flash
  uint16_t flash_period_ms;    // full on/off period
  uint8_t num_leds;            // LEDs in the chain (8 on board + J6 expansion)
};

struct WarnConfig {
  int16_t coolant_hot_c;       // also flagged by the MCB (WarningFlags bit0)
  float oil_low_bar;           // checked locally above oil_check_rpm (MCB flag bit1 uses the same rule)
  uint16_t oil_check_rpm;
  float batt_low_v;
  uint16_t stale_ms;           // a frame older than this is "missing"
  uint32_t ack_hold_ms;        // an acknowledged warning stays hidden this long, then comes back
};

struct BrightConfig {
  float als_dark_v;            // ALS pin voltage at/below which the night level is used
  float als_bright_v;          // at/above which the day level is used (log-interpolated in between)
  uint8_t night_level;         // 0..255
  uint8_t day_level;
  uint16_t tau_ms;             // low-pass time constant of the automatic level
};

struct Config {
  ShiftConfig shift;
  WarnConfig warn;
  BrightConfig bright;
  GearReqMode gear_req_mode;
  uint16_t long_press_ms;
  uint16_t debounce_ms;
};

const Config& default_config();

}  // namespace dash
