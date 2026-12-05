// Host tests for dash_core. Plain asserts, no framework: g++ + ASan/UBSan (see Makefile).
#include <stdio.h>
#include <string.h>
#include "dash_config.h"
#include "dash_model.h"
#include "dash_tx.h"
#include "dash_ui.h"
#include "di_mora_p2_can1.h"
#include "shift_lights.h"
#include "warnings.h"

using namespace dash;

static int fails = 0, checks = 0;
#define CHECK(c)                                                    \
  do {                                                              \
    checks++;                                                       \
    if (!(c)) { fails++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #c); } \
  } while (0)

// a DASH_DISPLAY frame packed by the generated code (as the MCB does)
static void feed_display(DashState& s, uint32_t now, uint16_t rpm, uint8_t gear, int coolant, float oil_bar,
                         float batt, uint8_t flags, uint8_t lights = 0) {
  di_mora_p2_can1_dash_display_t m;
  di_mora_p2_can1_dash_display_init(&m);
  m.engine_speed = rpm; m.gear = gear; m.shift_lights = lights;
  m.coolant_temp = (uint8_t)(coolant + 40); m.oil_pressure = (uint8_t)(oil_bar / 0.05f + 0.5f);
  m.battery_voltage = (uint8_t)(batt * 10 + 0.5f); m.warning_flags = flags;
  uint8_t d[8];
  CHECK(di_mora_p2_can1_dash_display_pack(d, &m, 8) == 8);
  CHECK(dash_rx(s, DI_MORA_P2_CAN1_DASH_DISPLAY_FRAME_ID, d, 8, now));
}

static void feed_etc(DashState& s, uint32_t now, bool bspd_ok, uint8_t state, uint16_t faults) {
  uint8_t d[8] = {(uint8_t)((bspd_ok ? 1 : 0) << 2), 0, 0, 7, 0, (uint8_t)(state & 0x0F), (uint8_t)faults,
                  (uint8_t)(faults >> 8)};
  CHECK(dash_rx(s, ETC_STATUS_ID, d, 8, now));
}

static void test_rx() {
  DashState s;
  feed_display(s, 1000, 8450, 3, 92, 3.5f, 13.8f, wflag::NO_GPS);
  CHECK(s.rpm == 8450 && s.gear == 3 && s.coolant_c == 92);
  CHECK(s.oil_bar > 3.49f && s.oil_bar < 3.51f);
  CHECK(s.batt_v > 13.79f && s.batt_v < 13.81f);
  CHECK(s.warn_flags == wflag::NO_GPS);

  di_mora_p2_can1_dash_display2_t m2;
  di_mora_p2_can1_dash_display2_init(&m2);
  m2.vehicle_speed = 873; m2.lambda = 98; m2.throttle_position = 150; m2.air_temp = 65; m2.oil_temp = 140;
  m2.tyre_temp_max = 105;
  uint8_t d[8];
  di_mora_p2_can1_dash_display2_pack(d, &m2, 8);
  CHECK(dash_rx(s, DI_MORA_P2_CAN1_DASH_DISPLAY2_FRAME_ID, d, 8, 1010));
  CHECK(s.speed_kmh > 87.29f && s.speed_kmh < 87.31f);
  CHECK(s.tps_pct > 74.9f && s.tps_pct < 75.1f);
  CHECK(s.air_c == 25 && s.oil_c == 100 && s.tyre_c == 65);

  // GEAR_STATUS wins over the MCB copy while fresh
  di_mora_p2_can1_gear_status_t g;
  di_mora_p2_can1_gear_status_init(&g);
  g.gear = 4;
  di_mora_p2_can1_gear_status_pack(d, &g, 8);
  CHECK(dash_rx(s, DI_MORA_P2_CAN1_GEAR_STATUS_FRAME_ID, d, 8, 1020));
  CHECK(display_gear(s, 1100, 500) == 4);
  CHECK(display_gear(s, 1600, 500) == GEAR_UNKNOWN);  // both stale
  feed_display(s, 1600, 8450, 3, 92, 3.5f, 13.8f, 0);
  CHECK(display_gear(s, 1610, 500) == 3);             // GCU stale -> MCB copy
  CHECK(!dash_rx(s, 0x123, d, 8, 1700));               // not ours
  CHECK(!dash_rx(s, ETC_STATUS_ID, d, 3, 1700));       // too short

  CHECK(gear_segments(0) == 0x54 && gear_segments(1) == 0x06 && gear_segments(15) == 0x40);
}

static void test_shift() {
  const Config& c = default_config();
  ShiftOut o = shift_lights(c.shift, 5000, 3, true, false, 0);
  CHECK(o.lit == 0 && !o.flashing);
  o = shift_lights(c.shift, 8000, 3, true, false, 0);
  CHECK(o.lit == 1);
  o = shift_lights(c.shift, 8900, 3, true, false, 0);  // half way
  CHECK(o.lit >= 15 && o.lit <= 17);
  o = shift_lights(c.shift, 9800, 3, true, false, 0);
  CHECK(o.lit == 32 && !o.flashing);
  // first gear starts earlier
  CHECK(shift_lights(c.shift, 7900, 1, true, false, 0).lit >= 1);
  CHECK(shift_lights(c.shift, 7900, 3, true, false, 0).lit == 0);
  // monotonic
  uint8_t prev = 0;
  for (uint16_t r = 7000; r < 10000; r += 50) {
    const uint8_t l = shift_lights(c.shift, r, 2, true, false, 0).lit;
    CHECK(l >= prev);
    prev = l;
  }
  // limiter flashes with the configured period
  ShiftOut a = shift_lights(c.shift, 10000, 3, true, false, 0);
  ShiftOut b = shift_lights(c.shift, 10000, 3, true, false, c.shift.flash_period_ms / 2);
  CHECK(a.flashing && b.flashing && a.flash_on != b.flash_on);
  CHECK(a.lit == 32 && b.lit == 0);
  CHECK(led_colour(a, 0, 32) == LedColour::Limiter && led_colour(b, 0, 32) == LedColour::Off);
  // MCB limiter flag flashes too; stale data turns everything off
  CHECK(shift_lights(c.shift, 6000, 3, true, true, 0).flashing);
  CHECK(shift_lights(c.shift, 9900, 3, false, false, 0).lit == 0);
  // colours: green, yellow, red zones
  ShiftOut full{32, false, false};
  CHECK(led_colour(full, 0, 32) == LedColour::Green);
  CHECK(led_colour(full, 15, 32) == LedColour::Yellow);
  CHECK(led_colour(full, 31, 32) == LedColour::Red);
  ShiftOut part{3, false, false};
  CHECK(led_colour(part, 3, 32) == LedColour::Off);
  // configurable: 8-LED board without expansion, custom thresholds
  ShiftConfig sc = c.shift;
  sc.num_leds = 8; sc.start_rpm[2] = 6000; sc.full_rpm[2] = 7000; sc.limiter_rpm = 7500;
  CHECK(shift_lights(sc, 7000, 2, true, false, 0).lit == 8);
  CHECK(shift_lights(sc, 6500, 2, true, false, 0).lit == 4);
  CHECK(shift_lights(sc, 7500, 2, true, false, 0).flashing);
}

static void test_warnings() {
  const Config& c = default_config();
  WarningManager wm(c.warn);
  DashState s;
  LocalInputs in{true, false};
  // nothing received yet: only "ECU data lost"
  CHECK(wm.update(s, in, 100) == Warn::EcuSilent);

  feed_display(s, 1000, 4000, 2, 90, 3.0f, 13.5f, 0);
  CHECK(wm.update(s, in, 1000) == Warn::None);
  // battery low (local rule) and not-logging flag: battery shown first
  feed_display(s, 1050, 4000, 2, 90, 3.0f, 11.5f, wflag::NOT_LOGGING);
  CHECK(wm.update(s, in, 1050) == Warn::BatteryLow);
  // ETC reports BSPD tripped: replaces battery
  feed_etc(s, 1060, false, etc_state::BSPD_TRIPPED, 1u << 13);
  CHECK(wm.update(s, in, 1060) == Warn::EtcBspd);
  // coolant hot beats ETC
  feed_display(s, 1100, 4000, 2, 106, 3.0f, 11.5f, 0);
  CHECK(wm.update(s, in, 1100) == Warn::CoolantTemp);
  // oil low beats everything (local rule: 0.5 bar at 4000 rpm)
  feed_display(s, 1150, 4000, 2, 106, 0.5f, 11.5f, 0);
  CHECK(wm.update(s, in, 1150) == Warn::OilPressure);
  CHECK(wm.any_critical());
  // oil low at idle is not a warning
  feed_display(s, 1200, 1500, 2, 90, 0.5f, 13.5f, 0);
  feed_etc(s, 1200, true, etc_state::RUN, 0);
  CHECK(wm.update(s, in, 1200) == Warn::None);
  // MCB flag alone is enough
  feed_display(s, 1250, 1500, 2, 90, 0.5f, 13.5f, wflag::OIL_LOW);
  CHECK(wm.update(s, in, 1250) == Warn::OilPressure);

  // acknowledge: hidden, lower one shown, comes back after ack_hold_ms
  feed_display(s, 1300, 4000, 2, 90, 3.0f, 11.5f, wflag::NOT_LOGGING);
  feed_etc(s, 1300, true, etc_state::RUN, 0);
  CHECK(wm.update(s, in, 1300) == Warn::BatteryLow);
  wm.acknowledge(1300);
  CHECK(wm.update(s, in, 1301) == Warn::NotLogging);
  wm.acknowledge(1301);
  CHECK(wm.update(s, in, 1302) == Warn::None);
  // a new higher-priority warning still shows at once
  feed_display(s, 1400, 4000, 2, 110, 3.0f, 11.5f, wflag::NOT_LOGGING);
  feed_etc(s, 1400, true, etc_state::RUN, 0);
  CHECK(wm.update(s, in, 1400) == Warn::CoolantTemp);
  // keep the frames fresh until the battery acknowledgement runs out
  uint32_t t = 1400;
  for (; t < 1300 + c.warn.ack_hold_ms + 100; t += 100) {
    feed_display(s, t, 4000, 2, 90, 3.0f, 11.5f, wflag::NOT_LOGGING);
    feed_etc(s, t, true, etc_state::RUN, 0);
    wm.update(s, in, t);
  }
  CHECK(wm.update(s, in, t) == Warn::BatteryLow);

  // ETC silent with the engine running -> ETC/BSPD warning; SDC open with engine running
  DashState s2;
  WarningManager wm2(c.warn);
  feed_display(s2, 5000, 6000, 3, 90, 3.0f, 13.5f, 0);
  LocalInputs run{false, true};
  CHECK(wm2.update(s2, run, 5000) == Warn::EtcBspd);
  CHECK(wm2.active(Warn::SdcOpen));
  CHECK(warn_text4(Warn::OilPressure)[0] == 'O' && strlen(warn_text4(Warn::NoGps)) == 4);
}

static uint16_t bit(Input i) { return (uint16_t)(1u << i); }

static void test_inputs_ui() {
  const Config& c = default_config();
  Inputs inp(c.debounce_ms, c.long_press_ms);
  Brightness br(c.bright);
  UiState ui;
  // bounce: 2 ms pulses never register
  InputEvents e{};
  uint16_t pressed_seen = 0;
  for (uint32_t t = 0; t < 40; t++) {
    e = inp.update(t, ((t / 2) & 1) ? bit(IN_PBTN2) : 0);
    pressed_seen |= e.pressed;
  }
  CHECK(pressed_seen == 0);
  // short press of PBTN2 -> next page on release
  uint32_t t = 100;
  for (; t < 200; t++) { e = inp.update(t, bit(IN_PBTN2)); ui_apply(ui, br, e, GearReqMode::Monitor, t); }
  CHECK(ui.page == Page::Race);
  for (; t < 220; t++) { e = inp.update(t, 0); ui_apply(ui, br, e, GearReqMode::Monitor, t); }
  CHECK(ui.page == Page::Temps);
  // PBTN1 twice -> wraps to the last page
  for (int k = 0; k < 2; k++) {
    for (uint32_t u = t + 50; t < u; t++) { e = inp.update(t, bit(IN_PBTN1)); ui_apply(ui, br, e, GearReqMode::Monitor, t); }
    for (uint32_t u = t + 50; t < u; t++) { e = inp.update(t, 0); ui_apply(ui, br, e, GearReqMode::Monitor, t); }
  }
  CHECK(ui.page == Page::Diag);
  // PBTN3 long press -> brightness mode Day, no acknowledge on release
  bool acked = false;
  for (uint32_t u = t + 1000; t < u; t++) { e = inp.update(t, bit(IN_PBTN3)); ui_apply(ui, br, e, GearReqMode::Monitor, t); acked |= ui.ack_request; }
  for (uint32_t u = t + 50; t < u; t++) { e = inp.update(t, 0); ui_apply(ui, br, e, GearReqMode::Monitor, t); acked |= ui.ack_request; }
  CHECK(br.mode() == BrightMode::Day && !acked);
  // PBTN3 short -> acknowledge (one-shot)
  int acks = 0;
  for (uint32_t u = t + 100; t < u; t++) { e = inp.update(t, bit(IN_PBTN3)); ui_apply(ui, br, e, GearReqMode::Monitor, t); acks += ui.ack_request; }
  for (uint32_t u = t + 50; t < u; t++) { e = inp.update(t, 0); ui_apply(ui, br, e, GearReqMode::Monitor, t); acks += ui.ack_request; }
  CHECK(acks == 1);

  // paddles: MONITOR never requests, OWNER requests for 100 ms
  int nonzero = 0;
  for (uint32_t u = t + 50; t < u; t++) { e = inp.update(t, bit(IN_PAD_UP)); ui_apply(ui, br, e, GearReqMode::Monitor, t); nonzero += ui.gear_request != 0; }
  for (uint32_t u = t + 50; t < u; t++) { e = inp.update(t, 0); ui_apply(ui, br, e, GearReqMode::Monitor, t); }
  CHECK(nonzero == 0);
  uint8_t seen = 0;
  uint32_t first = 0, last = 0;
  for (uint32_t u = t + 300; t < u; t++) {
    e = inp.update(t, bit(IN_PAD_DN));
    ui_apply(ui, br, e, GearReqMode::Owner, t);
    if (ui.gear_request) { if (!seen) first = t; seen = ui.gear_request; last = t; }
  }
  CHECK(seen == 2 && last - first >= 95 && last - first <= 100);
  // both paddles at once: no request
  for (uint32_t u = t + 50; t < u; t++) { e = inp.update(t, 0); ui_apply(ui, br, e, GearReqMode::Owner, t); }
  seen = 0;
  for (uint32_t u = t + 50; t < u; t++) { e = inp.update(t, bit(IN_PAD_UP) | bit(IN_PAD_DN)); ui_apply(ui, br, e, GearReqMode::Owner, t); seen |= ui.gear_request; }
  CHECK(seen == 0);

  // DASH_INPUTS / GEAR_REQ frames decode back with the generated code
  ui.launch_arm = true; ui.wet_map = true; ui.page = Page::Electrical; ui.log_marker = true;
  TxFrame f = make_dash_inputs(bit(IN_WBTN_L) | bit(IN_SDC), ui, 9);
  di_mora_p2_can1_dash_inputs_t di;
  CHECK(f.id == 0x410 && f.len == 4 && di_mora_p2_can1_dash_inputs_unpack(&di, f.data, f.len) == 0);
  CHECK(di.buttons == 0x81 && di.display_page == 2 && di.rotary_switch == 3 && di.log_marker_request == 1 &&
        di.counter == 9);
  ui.gear_request = 1;
  f = make_gear_req(ui, 2.5f, 200);
  di_mora_p2_can1_gear_req_t gr;
  CHECK(f.id == 0x0A0 && di_mora_p2_can1_gear_req_unpack(&gr, f.data, f.len) == 0);
  CHECK(gr.gear_request == 1 && gr.launch_arm == 1 && gr.clutch_paddle == 100 && gr.counter == 200);
  f = make_gear_req(ui, 0.1f, 0);
  di_mora_p2_can1_gear_req_unpack(&gr, f.data, f.len);
  CHECK(gr.clutch_paddle == 0);
}

static void test_brightness() {
  const Config& c = default_config();
  Brightness br(c.bright);
  CHECK(br.update(0.01f, 10) == c.bright.night_level);   // first call: jumps to target
  uint8_t l = 0;
  for (int i = 0; i < 1000; i++) l = br.update(3.0f, 10);  // 10 s of daylight
  CHECK(l >= c.bright.day_level - 2);
  // smooth: one 10 ms step from day to dark moves only a little
  l = br.update(0.01f, 10);
  CHECK(l > 200);
  // mid light lands in between, monotonic in light
  Brightness b2(c.bright);
  uint8_t a = b2.update(0.2f, 10);
  Brightness b3(c.bright);
  uint8_t b = b3.update(1.0f, 10);
  CHECK(a > c.bright.night_level && a < b && b < c.bright.day_level);
  // manual modes
  br.set_mode(BrightMode::Night);
  CHECK(br.update(3.0f, 10) == c.bright.night_level);
  br.next_mode();
  CHECK(br.mode() == BrightMode::Auto);
}

int main() {
  test_rx();
  test_shift();
  test_warnings();
  test_inputs_ui();
  test_brightness();
  printf("%d checks, %d failed\n", checks, fails);
  return fails ? 1 : 0;
}
