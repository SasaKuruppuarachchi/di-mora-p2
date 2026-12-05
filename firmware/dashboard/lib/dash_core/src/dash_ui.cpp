#include "dash_ui.h"
#include <math.h>

namespace dash {

InputEvents Inputs::update(uint32_t now_ms, uint16_t raw) {
  InputEvents ev{0, 0, 0, 0};
  for (uint8_t i = 0; i < IN_COUNT; i++) {
    const uint16_t bit = (uint16_t)(1u << i);
    if ((raw ^ last_raw_) & bit) raw_since_[i] = now_ms;
    const bool r = raw & bit, s = state_ & bit;
    if (r != s && (uint32_t)(now_ms - raw_since_[i]) >= deb_) {
      if (r) {
        state_ |= bit;
        ev.pressed |= bit;
        press_ms_[i] = now_ms;
        long_given_ &= (uint16_t)~bit;
      } else {
        state_ &= (uint16_t)~bit;
        if (!(long_given_ & bit)) ev.released |= bit;
      }
    }
    if ((state_ & bit) && !(long_given_ & bit) && (uint32_t)(now_ms - press_ms_[i]) >= long_) {
      long_given_ |= bit;
      ev.long_press |= bit;
    }
  }
  last_raw_ = raw;
  ev.state = state_;
  return ev;
}

const char* page_name(Page p) {
  static const char* const n[] = {"RACE", "TEMPS", "ELECTRICAL", "INPUTS", "DIAG"};
  return (uint8_t)p < (uint8_t)Page::Count ? n[(uint8_t)p] : "?";
}

const char* bright_mode_name(BrightMode m) {
  static const char* const n[] = {"AUTO", "DAY", "NIGHT"};
  return (uint8_t)m < (uint8_t)BrightMode::Count ? n[(uint8_t)m] : "?";
}

uint8_t Brightness::update(float als_v, uint32_t dt_ms) {
  float target;
  if (mode_ == BrightMode::Day) {
    target = c_.day_level;
  } else if (mode_ == BrightMode::Night) {
    target = c_.night_level;
  } else {
    // photocurrent is ~ proportional to lux: interpolate on a log scale between the dark and bright points
    const float lo = c_.als_dark_v > 1e-3f ? c_.als_dark_v : 1e-3f;
    const float hi = c_.als_bright_v > lo ? c_.als_bright_v : lo * 2.0f;
    float x = als_v <= lo ? 0.0f : als_v >= hi ? 1.0f : logf(als_v / lo) / logf(hi / lo);
    target = c_.night_level + x * (float)(c_.day_level - c_.night_level);
  }
  if (level_ < 0.0f || mode_ != BrightMode::Auto || c_.tau_ms == 0) {
    level_ = target;  // manual modes act at once
  } else {
    const float k = (float)dt_ms / ((float)c_.tau_ms + (float)dt_ms);
    level_ += k * (target - level_);
  }
  return level();
}

static Page step(Page p, int d) {
  const int n = (int)Page::Count;
  return (Page)((((int)p + d) % n + n) % n);
}

void ui_apply(UiState& ui, Brightness& br, const InputEvents& ev, GearReqMode mode, uint32_t now_ms) {
  auto pr = [&ev](Input i) { return (ev.pressed >> i) & 1u; };
  auto sh = [&ev](Input i) { return (ev.released >> i) & 1u; };
  auto lg = [&ev](Input i) { return (ev.long_press >> i) & 1u; };
  auto st = [&ev](Input i) { return (ev.state >> i) & 1u; };

  if (sh(IN_PBTN1)) ui.page = step(ui.page, -1);
  if (sh(IN_PBTN2) || sh(IN_WBTN_R)) ui.page = step(ui.page, +1);
  ui.ack_request = sh(IN_PBTN3) || sh(IN_WBTN_L);
  if (lg(IN_PBTN3)) br.next_mode();
  ui.log_marker = lg(IN_WBTN_L);
  ui.launch_arm = st(IN_GREEN);
  ui.wet_map = st(IN_MAP);

  if (mode == GearReqMode::Owner) {
    uint8_t r = 0;
    if (pr(IN_NBTN)) r = 3;
    else if (pr(IN_PAD_UP) && !st(IN_PAD_DN)) r = 1;
    else if (pr(IN_PAD_DN) && !st(IN_PAD_UP)) r = 2;
    if (r) { ui.gear_request = r; ui.gear_request_until = now_ms + 100; }
  }
  if (ui.gear_request && (int32_t)(now_ms - ui.gear_request_until) >= 0) ui.gear_request = 0;
  if (mode != GearReqMode::Owner) ui.gear_request = 0;
}

}  // namespace dash
