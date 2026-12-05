// Shift-light logic: progressive bar from start_rpm to full_rpm (per gear), whole bar flashing at the limiter.
#pragma once
#include <stdint.h>
#include "dash_config.h"

namespace dash {

struct ShiftOut {
  uint8_t lit;      // LEDs lit from the outside in (0..num_leds)
  bool flashing;    // limiter: all LEDs, colour kLimiter, on/off with flash_period_ms
  bool flash_on;    // current phase of the flash
};

// rpm_valid = false (engine data stale) -> all off. gear 0..6 or 15 (unknown -> neutral thresholds).
// mcb_flash: DASH_DISPLAY.ShiftLights == 15 (the MCB's own limiter decision) also flashes.
ShiftOut shift_lights(const ShiftConfig& c, uint16_t rpm, uint8_t gear, bool rpm_valid, bool mcb_flash,
                      uint32_t now_ms);

enum class LedColour : uint8_t { Off, Green, Yellow, Red, Limiter };
// Colour of LED i (0 = first to light) for a bar of n LEDs: 40 % green, 30 % yellow, rest red.
LedColour led_colour(const ShiftOut& s, uint8_t i, uint8_t n);
// 0xRRGGBB for a colour (before global brightness).
uint32_t colour_rgb(LedColour c);

}  // namespace dash
