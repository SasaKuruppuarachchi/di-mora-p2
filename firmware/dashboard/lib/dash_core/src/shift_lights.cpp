#include "shift_lights.h"

namespace dash {

ShiftOut shift_lights(const ShiftConfig& c, uint16_t rpm, uint8_t gear, bool rpm_valid, bool mcb_flash,
                      uint32_t now_ms) {
  ShiftOut o{0, false, false};
  if (!rpm_valid || c.num_leds == 0) return o;
  const uint8_t n = c.num_leds > kMaxLeds ? kMaxLeds : c.num_leds;
  if (rpm >= c.limiter_rpm || mcb_flash) {
    o.flashing = true;
    const uint32_t half = c.flash_period_ms ? c.flash_period_ms / 2u : 1u;
    o.flash_on = ((now_ms / half) & 1u) == 0;
    o.lit = o.flash_on ? n : 0;
    return o;
  }
  const uint8_t g = gear < kGears ? gear : 0;
  const uint16_t lo = c.start_rpm[g], hi = c.full_rpm[g];
  if (rpm < lo) return o;
  if (rpm >= hi || hi <= lo) { o.lit = n; return o; }
  // first LED at lo, last LED at hi, linear in between
  const uint32_t span = hi - lo;
  o.lit = (uint8_t)(1u + (uint32_t)(rpm - lo) * (n - 1u) / span);
  if (o.lit > n) o.lit = n;
  return o;
}

LedColour led_colour(const ShiftOut& s, uint8_t i, uint8_t n) {
  if (s.flashing) return s.flash_on ? LedColour::Limiter : LedColour::Off;
  if (i >= s.lit || n == 0) return LedColour::Off;
  const uint16_t pct = (uint16_t)((i * 100u) / n);
  if (pct < 40) return LedColour::Green;
  if (pct < 70) return LedColour::Yellow;
  return LedColour::Red;
}

uint32_t colour_rgb(LedColour c) {
  switch (c) {
    case LedColour::Green: return 0x00FF00;
    case LedColour::Yellow: return 0xFFB000;
    case LedColour::Red: return 0xFF0000;
    case LedColour::Limiter: return 0x0040FF;  // blue: unmistakable from the red shift zone
    default: return 0;
  }
}

}  // namespace dash
