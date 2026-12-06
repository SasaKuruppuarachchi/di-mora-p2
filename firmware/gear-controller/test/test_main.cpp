// Host-side unit tests for gear_core (g++, no Arduino, no network).
//   make -C firmware/gear-controller/test
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "can_proposed.h"
#include "gear_config.h"
#include "gear_inputs.h"
#include "shift_controller.h"

using namespace gear;

static int g_checks = 0, g_fail = 0, g_tests = 0, g_tests_failed = 0;
static bool g_cur_failed = false;
#define CHECK(cond)                                                          \
  do {                                                                       \
    g_checks++;                                                              \
    if (!(cond)) {                                                           \
      g_fail++;                                                              \
      g_cur_failed = true;                                                   \
      printf("    FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);             \
    }                                                                        \
  } while (0)
#define CHECK_NEAR(a, b, tol) CHECK(fabs((double)(a) - (double)(b)) <= (tol))
#define TEST(name) static void name()
#define RUN(name)                                                            \
  do {                                                                       \
    g_cur_failed = false;                                                    \
    g_tests++;                                                               \
    name();                                                                  \
    if (g_cur_failed) g_tests_failed++;                                      \
    printf("%s %s\n", g_cur_failed ? "[FAIL]" : "[ ok ]", #name);            \
  } while (0)

// ------------------------------------------------------------------ plant simulation
// RL coils, a shift drum that moves one position after `travel_ms` of coil current above
// `move_a`, and a neutral switch. Models the MT-07 pattern 1-N-2-3-4-5-6.
struct Plant {
  Config cfg;
  float i[NUM_COILS] = {0, 0, 0, 0};
  int pos = 1;               // 0 = N, 1..6
  float push_ms[2] = {0, 0}; // accumulated drive time per direction
  float travel_ms = 35.0f, half_ms = 10.0f, move_a = 3.0f;
  bool jammed = false, open_up = false, short_dn = false;
  float v48 = 48.0f;
  explicit Plant(const Config& c) : cfg(c) {}

  void step(const Outputs& o) {
    const float dt = 0.001f;
    for (int c = 0; c < NUM_COILS; c++) {
      const float d = o.drv_en ? o.duty[c] : 0.0f;
      if (c == COIL_UP && open_up) { i[c] = 0; continue; }
      if (c == COIL_DN && short_dn && d > 0) { i[c] = 30.0f; continue; }
      if (d > 0) i[c] += dt * (d * v48 - i[c] * cfg.coil.r20_ohm) / cfg.coil.l_h;
      else i[c] -= dt * (cfg.v_clamp_fast + i[c] * cfg.coil.r20_ohm) / cfg.coil.l_h;
      if (i[c] < 0) i[c] = 0;
    }
    for (int dir = 0; dir < 2; dir++) {
      const int c = dir == 0 ? COIL_UP : COIL_DN;
      if (i[c] > move_a * (o.duty[c] < 1.0f && o.duty[c] > 0 ? 0.5f : 1.0f)) push_ms[dir] += 1.0f;
      else if (i[c] < 0.5f) push_ms[dir] = 0;
      if (jammed) continue;
      // half stroke from 1 or 2 reaches N
      if (dir == 0 && pos == 1 && push_ms[0] >= half_ms && push_ms[0] < travel_ms) pos = 0;
      if (dir == 1 && pos == 2 && push_ms[1] >= half_ms && push_ms[1] < travel_ms) pos = 0;
      if (push_ms[dir] >= travel_ms) {
        push_ms[dir] = -1000;  // one position per pulse
        if (dir == 0) pos = (pos == 1 || pos == 0) ? 2 : (pos < 6 ? pos + 1 : 6);
        else pos = (pos == 2) ? 1 : (pos == 0 ? 1 : (pos > 1 ? pos - 1 : 1));
      }
    }
  }
};

struct Rig {
  Config cfg;
  ShiftController sc;
  Plant plant;
  Inputs in{};
  Outputs out{};
  uint32_t t = 1000;
  float rpm = 6000;
  bool rpm_live = true;
  int max_cut_run = 0, cut_run = 0;
  bool saw_cut = false, saw_blip = false, saw_hw_cut = false;
  float max_blip_pct = 0;

  explicit Rig(const Config& c) : cfg(c), sc(cfg), plant(cfg) {}
  void tick(Request r = Request::None) {
    in.now_ms = t;
    in.request = r;
    in.gear = (uint8_t)plant.pos;
    in.neutral_sw = plant.pos == 0;
    in.rpm_seen = true;
    in.rpm = rpm;
    if (rpm_live) in.rpm_rx_ms = t;
    in.speed_valid = false;
    in.current_valid = true;
    for (int c = 0; c < NUM_COILS; c++) in.coil_a[c] = plant.i[c];
    in.v48 = plant.v48;
    sc.step(in, out);
    plant.step(out);
    if (out.torque == TorqueReq::Cut) saw_cut = true;
    if (out.torque == TorqueReq::Blip) { saw_blip = true; if (out.blip_pct > max_blip_pct) max_blip_pct = out.blip_pct; }
    if (out.ign_cut) { saw_hw_cut = true; cut_run++; if (cut_run > max_cut_run) max_cut_run = cut_run; }
    else cut_run = 0;
    t++;
  }
  void run(int ms) { for (int k = 0; k < ms; k++) tick(); }
  void request(Request r) { tick(r); }
};

static Config cfg0() { return default_config(); }

// ------------------------------------------------------------------ tests
TEST(timing_from_tau) {
  Config c = cfg0();
  CHECK_NEAR(coil_tau_ms(c.coil), 12.55, 0.05);
  CHECK_NEAR(coil_current_final(c.coil, 48.0f), 7.66, 0.02);
  CHECK_NEAR(coil_rise_ms(c.coil, 0.9f), 28.9, 0.2);
  CHECK(c.min_pulse_ms == 25);
  CHECK(c.max_pulse_ms == 78);
  CHECK(c.release_ms == 12);  // fast decay through SMCJ24A
  CHECK_NEAR(coil_release_ms(c.coil, 7.66f, 0.9f), 50.1, 0.5);  // diode only
  CHECK(c.blip_target_pct < c.bspd_throttle_pct);
}

TEST(upshift_success) {
  Rig r(cfg0());
  r.plant.pos = 3;
  r.run(10);
  r.request(Request::Up);
  CHECK(r.sc.state() == State::UpCut);
  CHECK(r.out.ign_cut);
  CHECK(r.out.torque == TorqueReq::Cut);
  CHECK(r.out.shift_state == 1);
  r.run(14);
  CHECK(r.out.duty[COIL_UP] == 0.0f);  // still in the cut lead
  r.run(2);
  CHECK(r.out.duty[COIL_UP] == 1.0f && r.out.drv_en);
  r.run(300);
  CHECK(r.plant.pos == 4);
  CHECK(r.sc.state() == State::Idle);
  CHECK(!r.out.ign_cut && !r.out.drv_en);
  CHECK((r.out.faults & fault::SHIFT_TIMEOUT) == 0);
  CHECK(r.saw_cut && r.saw_hw_cut && !r.saw_blip);
  CHECK(r.max_cut_run <= (int)r.cfg.cut_max_ms);
  CHECK(r.out.last_shift_ms > 40 && r.out.last_shift_ms < 120);
  printf("    upshift 3->4: %u ms request to cut restore\n", r.out.last_shift_ms);
}

TEST(upshift_from_first_and_neutral_goes_to_second) {
  Rig r(cfg0());
  r.plant.pos = 1;
  r.request(Request::Up);
  r.run(300);
  CHECK(r.plant.pos == 2);
  r.plant.pos = 0;
  r.request(Request::Up);
  r.run(300);
  CHECK(r.plant.pos == 2);
}

TEST(upshift_timeout) {
  Rig r(cfg0());
  r.plant.pos = 2;
  r.plant.jammed = true;
  r.request(Request::Up);
  int on = 0;
  for (int k = 0; k < 300; k++) { r.tick(); if (r.out.duty[COIL_UP] > 0) on++; }
  CHECK(on == r.cfg.max_pulse_ms);
  CHECK(r.out.faults & fault::SHIFT_TIMEOUT);
  CHECK(r.sc.state() == State::Idle);
  // next good shift clears the timeout flag
  r.plant.jammed = false;
  r.request(Request::Up);
  r.run(300);
  CHECK(r.plant.pos == 3);
  CHECK((r.out.faults & fault::SHIFT_TIMEOUT) == 0);
}

TEST(top_gear_rejected) {
  Rig r(cfg0());
  r.plant.pos = 6;
  r.request(Request::Up);
  CHECK(r.sc.state() == State::Idle);
  CHECK(r.out.last_reject == Reject::TopGear);
  CHECK(!r.out.drv_en);
}

TEST(downshift_with_blip) {
  Rig r(cfg0());
  r.plant.pos = 4;
  r.rpm = 6000;
  r.request(Request::Down);
  CHECK(r.sc.state() == State::DnBlip);
  CHECK(r.out.torque == TorqueReq::Blip);
  CHECK(r.out.blip_pct > 0 && r.out.blip_pct < r.cfg.bspd_throttle_pct);
  CHECK(!r.out.ign_cut);
  r.run(r.cfg.blip_lead_ms - 2);
  CHECK(r.out.duty[COIL_DN] == 0.0f);
  r.run(3);
  CHECK(r.out.duty[COIL_DN] == 1.0f);
  r.run(300);
  CHECK(r.plant.pos == 3);
  CHECK(r.saw_blip && !r.saw_hw_cut);
  CHECK(r.out.torque == TorqueReq::None);
  CHECK(r.max_blip_pct <= r.cfg.bspd_throttle_pct - 5.0f);
}

TEST(downshift_overrev_blocked) {
  Rig r(cfg0());
  r.plant.pos = 2;
  r.rpm = 7500;  // 7500 * 2.846/2.125 = 10045 > 9500
  r.request(Request::Down);
  CHECK(r.out.last_reject == Reject::OverRev);
  r.run(200);
  CHECK(r.plant.pos == 2);
  CHECK(!r.saw_blip);
  r.rpm = 7000;  // 9375 < 9500
  r.request(Request::Down);
  r.run(300);
  CHECK(r.plant.pos == 1);
}

TEST(bottom_gear_rejected) {
  Rig r(cfg0());
  r.plant.pos = 1;
  r.request(Request::Down);
  CHECK(r.out.last_reject == Reject::BottomGear);
}

TEST(neutral_to_first_no_blip) {
  Rig r(cfg0());
  r.plant.pos = 0;
  r.rpm_live = false;  // even without engine data
  r.request(Request::Down);
  CHECK(r.sc.state() == State::DnFire);
  r.run(300);
  CHECK(r.plant.pos == 1);
  CHECK(!r.saw_blip);
}

TEST(stale_rpm_inhibits_downshift) {
  Rig r(cfg0());
  r.plant.pos = 4;
  r.tick();
  r.rpm_live = false;
  r.run(r.cfg.rpm_stale_ms + 5);
  CHECK(r.out.faults & fault::RPM_STALE);
  r.request(Request::Down);
  CHECK(r.out.last_reject == Reject::RpmStale);
  r.run(200);
  CHECK(r.plant.pos == 4);
  r.request(Request::Up);  // upshifts are still allowed (hard-wired ignition cut)
  r.run(300);
  CHECK(r.plant.pos == 5);
  Config c = cfg0();
  c.allow_downshift_without_rpm = true;
  Rig r2(c);
  r2.plant.pos = 4;
  r2.rpm_live = false;
  r2.run(300);
  r2.request(Request::Down);
  r2.run(300);
  CHECK(r2.plant.pos == 3);
}

TEST(neutral_find_from_first) {
  Rig r(cfg0());
  r.plant.pos = 1;
  r.request(Request::Neutral);
  CHECK(r.sc.state() == State::NFire);
  CHECK(r.out.duty[COIL_UP] == r.cfg.neutral_duty);
  CHECK(r.out.shift_state == 3);
  r.run(400);
  CHECK(r.plant.pos == 0);
  CHECK(r.sc.state() == State::Idle);
  CHECK((r.out.faults & fault::SHIFT_TIMEOUT) == 0);
}

TEST(neutral_find_from_second) {
  Rig r(cfg0());
  r.plant.pos = 2;
  r.request(Request::Neutral);
  CHECK(r.out.duty[COIL_DN] == r.cfg.neutral_duty);
  r.run(400);
  CHECK(r.plant.pos == 0);
}

TEST(neutral_find_retries_then_times_out) {
  Rig r(cfg0());
  r.plant.pos = 1;
  r.plant.half_ms = 30;  // too stiff for the first attempts
  r.plant.travel_ms = 200;
  r.request(Request::Neutral);
  int pulses = 0;
  bool prev = false;
  for (int k = 0; k < 1000; k++) {
    r.tick();
    const bool on = r.out.duty[COIL_UP] > 0;
    if (on && !prev) pulses++;
    prev = on;
  }
  CHECK(pulses == r.cfg.neutral_retries);
  CHECK(r.out.faults & fault::SHIFT_TIMEOUT);
  CHECK(r.plant.pos == 1);
  Rig r3(cfg0());
  r3.plant.pos = 3;
  r3.request(Request::Neutral);
  CHECK(r3.out.last_reject == Reject::NotAllowed);
}

TEST(thermal_model_heats_cools_inhibits) {
  Config c = cfg0();
  CoilThermal th;
  th.init(c);
  CHECK_NEAR(th.temp_c(), c.ambient_c, 1e-3);
  // one 78 ms pulse at 7.66 A
  for (int k = 0; k < 78; k++) th.step(0.001f, 7.66f);
  const float dT = th.temp_c() - c.ambient_c;
  CHECK(dT > 0.1f && dT < 0.4f);
  // continuous conduction: inhibit within a minute
  int ms = 0;
  while (!th.inhibited() && ms < 120000) { th.step(0.001f, 48.0f / th.resistance()); ms++; }
  CHECK(th.inhibited());
  CHECK(ms > 20000 && ms < 70000);
  printf("    stuck-on coil reaches %.0f C after %.1f s\n", (double)c.coil_t_inhibit_c, ms / 1000.0);
  // cools back below the clear threshold (hysteresis)
  int cool = 0;
  while (th.inhibited() && cool < 3600000) { th.step(0.01f, 0.0f); cool += 10; }
  CHECK(!th.inhibited());
  CHECK(th.temp_c() <= c.coil_t_clear_c + 0.01f);
  // resistance rises with temperature (alpha Al)
  th.set_temp(120.0f);
  CHECK_NEAR(th.resistance(), 6.27 * (1 + 0.00403 * 100), 1e-3);
}

TEST(thermal_inhibit_blocks_shift) {
  Rig r(cfg0());
  r.plant.pos = 3;
  r.sc.thermal_mut(COIL_UP).set_temp(150.0f);
  r.tick();
  CHECK(r.out.faults & fault::THERMAL);
  r.request(Request::Up);
  CHECK(r.out.last_reject == Reject::Thermal);
  CHECK(r.plant.pos == 3);
}

TEST(duty_budget_limits_rapid_shifts) {
  Config c = cfg0();
  c.lockout_ms = 0;
  Rig r(c);
  r.plant.pos = 1;
  r.plant.jammed = true;  // every pulse runs to max_pulse
  int accepted = 0;
  for (int k = 0; k < 30; k++) {
    r.request(Request::Up);
    if (r.sc.state() != State::Idle) accepted++;
    r.run(130);
  }
  CHECK(accepted < 30);
  CHECK(accepted >= 7);  // 600 ms bucket / 78 ms pulses, plus leak
  CHECK(r.out.last_reject == Reject::Thermal);
}

TEST(open_circuit_fault) {
  Rig r(cfg0());
  r.plant.pos = 3;
  r.plant.open_up = true;
  r.request(Request::Up);
  r.run(r.cfg.cut_lead_ms + r.cfg.open_detect_ms + 3);
  CHECK(r.out.faults & fault::OPEN_CIRCUIT);
  CHECK(r.sc.coil_disabled(COIL_UP));
  CHECK(r.out.duty[COIL_UP] == 0.0f);
  r.run(300);
  CHECK((r.out.faults & fault::SHIFT_TIMEOUT) == 0);  // aborted, not timed out
  r.request(Request::Up);
  CHECK(r.out.last_reject == Reject::CoilFault);
}

TEST(over_current_fault) {
  Rig r(cfg0());
  r.plant.pos = 4;
  r.plant.short_dn = true;
  for (int n = 0; n < 3; n++) {
    r.request(Request::Down);
    r.run(r.cfg.blip_lead_ms + 3);
    CHECK(r.out.faults & fault::OVER_CURRENT);
    CHECK(r.out.duty[COIL_DN] == 0.0f);
    r.run(300);
  }
  CHECK(r.sc.coil_disabled(COIL_DN));
  r.request(Request::Down);
  CHECK(r.out.last_reject == Reject::CoilFault);
}

TEST(stuck_on_fault) {
  Rig r(cfg0());
  r.plant.pos = 3;
  r.run(50);
  // FET shorted: current flows with the driver off
  for (int k = 0; k < 60; k++) {
    r.plant.i[COIL_UP] = 7.0f;
    r.tick();
  }
  CHECK(r.out.faults & fault::STUCK_ON);
  CHECK(r.sc.state() == State::Fault);
  CHECK(r.out.shift_state == 4);
  r.request(Request::Down);
  CHECK(!r.out.drv_en);
}

TEST(supply_window) {
  Rig r(cfg0());
  r.plant.pos = 3;
  r.plant.v48 = 30.0f;
  r.request(Request::Up);
  CHECK(r.out.last_reject == Reject::Supply);
  CHECK(r.out.faults & fault::SUPPLY);
}

TEST(request_queue_during_lockout) {
  Rig r(cfg0());
  r.plant.pos = 2;
  r.request(Request::Up);
  r.run(60);
  r.request(Request::Up);  // driver double-taps
  r.run(400);
  CHECK(r.plant.pos == 4);
  // a request older than queue_ms is dropped
  Config c = cfg0();
  c.queue_ms = 50;
  Rig r2(c);
  r2.plant.pos = 2;
  r2.request(Request::Up);
  r2.run(20);
  r2.request(Request::Up);
  r2.run(400);
  CHECK(r2.out.last_reject == Reject::Busy);
  CHECK(r2.plant.pos == 3);
}

TEST(debouncer) {
  Debouncer d(5);
  uint32_t t = 0;
  int edges = 0;
  // chatter for 4 ms: no edge
  for (int k = 0; k < 4; k++) edges += d.update(t++, k % 2 == 0);
  CHECK(edges == 0 && !d.state());
  for (int k = 0; k < 6; k++) edges += d.update(t++, true);
  CHECK(edges == 1 && d.state());
  for (int k = 0; k < 20; k++) edges += d.update(t++, true);
  CHECK(edges == 1);
  for (int k = 0; k < 10; k++) edges += d.update(t++, false);
  CHECK(!d.state() && edges == 1);
}

TEST(arbiter_hardwired_and_can) {
  Config c = cfg0();
  RequestArbiter a(c);
  CanGearReq none{false, 0, 0, 0};
  uint32_t t = 0;
  Request got = Request::None;
  for (int k = 0; k < 10; k++) { Request q = a.update(t++, true, false, false, none); if (q != Request::None) got = q; }
  CHECK(got == Request::Up);
  // the dash reports the same push on CAN shortly after: suppressed
  CanGearReq f{true, 1, 7, t};
  CHECK(a.update(t++, true, false, false, f) == Request::None);
  for (int k = 0; k < 10; k++) a.update(t++, false, false, false, none);
  // CAN: release then a new down request with a fresh counter
  t += 200;
  CanGearReq f0{true, 0, 8, t};
  CHECK(a.update(t++, false, false, false, f0) == Request::None);
  CanGearReq f2{true, 2, 9, t};
  CHECK(a.update(t++, false, false, false, f2) == Request::Down);
  // repeated frame (held paddle, 50 Hz repeat) does not re-trigger
  CanGearReq f3{true, 2, 10, t};
  CHECK(a.update(t++, false, false, false, f3) == Request::None);
  // a frozen counter is ignored
  CanGearReq f4{true, 1, 10, t};
  CHECK(a.update(t++, false, false, false, f4) == Request::None);
  // old frame ignored
  CanGearReq f5{true, 3, 11, t - 500};
  CHECK(a.update(t++, false, false, false, f5) == Request::None);
  // both paddles together: nothing; neutral button: Neutral
  RequestArbiter b(c);
  t = 0;
  got = Request::None;
  for (int k = 0; k < 10; k++) { Request q = b.update(t++, true, true, false, none); if (q != Request::None) got = q; }
  CHECK(got == Request::None);
  for (int k = 0; k < 10; k++) { Request q = b.update(t++, false, false, true, none); if (q != Request::None) got = q; }
  CHECK(got == Request::Neutral);
}

TEST(gear_decoder) {
  Config c = cfg0();
  GearDecoder d(c);
  uint32_t t = 0;
  GearReading g{};
  const float* n = c.gear_ratio_nominal;
  for (int k = 0; k < 5; k++) g = d.update(t++, n[3] * 5.0f, 5.0f, false);
  CHECK(g.gear == 3 && g.valid);
  // ratiometric: supply sags to 4.8 V, sensor follows
  for (int k = 0; k < 5; k++) g = d.update(t++, n[3] * 4.8f, 4.8f, false);
  CHECK(g.gear == 3);
  // between plateaus: keep last stable gear, flag transition
  g = d.update(t++, 0.5f * (n[3] + n[4]) * 5.0f, 5.0f, false);
  CHECK(g.gear == 3 && g.transition);
  for (int k = 0; k < 5; k++) g = d.update(t++, n[4] * 5.0f, 5.0f, false);
  CHECK(g.gear == 4);
  // ladder open between gears (no wire grounded) with the neutral switch open: transition, gear held
  g = d.update(t++, n[GEAR_N] * 5.0f, 5.0f, false);
  CHECK(g.gear == 4 && g.transition);
  // neutral: ladder open and the neutral switch closed
  for (int k = 0; k < 5; k++) g = d.update(t++, n[GEAR_N] * 5.0f, 5.0f, true);
  CHECK(g.gear == GEAR_N && g.valid);
  // switch closed while the sensor says 5th: inconsistent
  g = d.update(t++, n[5] * 5.0f, 5.0f, true);
  CHECK(g.gear == GEAR_UNKNOWN && !g.valid);
  // supply out of range -> unknown
  g = d.update(t++, 2.0f, 3.0f, false);
  CHECK(g.gear == GEAR_UNKNOWN && !g.valid);
  // ladder open for > 200 ms without the neutral switch (broken GEAR_POS wire) -> unknown
  GearDecoder d2(c);
  for (int k = 0; k < 5; k++) g = d2.update(t++, n[6] * 5.0f, 5.0f, false);
  CHECK(g.gear == 6);
  for (int k = 0; k < 250; k++) g = d2.update(t++, n[GEAR_N] * 5.0f, 5.0f, false);
  CHECK(g.gear == GEAR_UNKNOWN);
  // bands do not overlap, and the 1 % worst case (+/-0.005) stays well inside the tolerance
  for (int a = 0; a <= 6; a++) {
    CHECK(d.band(n[a] + 0.005f) == a && d.band(n[a] - 0.005f) == a);
    for (int b = a + 1; b <= 6; b++) CHECK(fabsf(n[a] - n[b]) > 2.0f * c.gear_ratio_tol);
  }
  CHECK(d.band(0.05f) == GEAR_UNKNOWN);
}

TEST(unknown_gear_timed_upshift) {
  Rig r(cfg0());
  r.plant.pos = 3;
  r.tick();
  r.in.gear = GEAR_UNKNOWN;
  Outputs o{};
  Inputs in = r.in;
  in.now_ms = r.t++;
  in.request = Request::Up;
  in.gear = GEAR_UNKNOWN;
  in.current_valid = false;  // open-loop: no plant attached in this test
  r.sc.step(in, o);
  CHECK(r.sc.state() == State::UpCut);
  int on = 0;
  for (int k = 0; k < 300; k++) {
    in.now_ms = r.t++;
    in.request = Request::None;
    r.sc.step(in, o);
    if (o.duty[COIL_UP] > 0) on++;
  }
  CHECK(on == r.cfg.max_pulse_ms);
  CHECK((o.faults & fault::SHIFT_TIMEOUT) == 0);
  CHECK(o.faults & fault::GEAR_SENSOR);
}

TEST(clutch_channel_current_control) {
  Config c = cfg0();
  c.clutch_fitted = true;
  Rig r(c);
  r.in.clutch_cmd = 0.5f;
  for (int k = 0; k < 400; k++) { r.in.clutch_cmd = 0.5f; r.tick(); }
  CHECK_NEAR(r.plant.i[COIL_CLU], 3.5, 0.4);
  CHECK(r.out.drv_en);
  for (int k = 0; k < 200; k++) { r.in.clutch_cmd = 0.0f; r.tick(); }
  CHECK(r.out.duty[COIL_CLU] == 0.0f);
  Rig r2(cfg0());  // not fitted: never driven
  for (int k = 0; k < 100; k++) { r2.in.clutch_cmd = 1.0f; r2.tick(); }
  CHECK(r2.out.duty[COIL_CLU] == 0.0f && !r2.out.drv_en);
}

TEST(proposed_frames_roundtrip) {
  using namespace proposed;
  uint8_t d[8];
  GearTorqueReq q{2, 1, 9, 20.0f, 60, 77}, q2{};
  pack(q, d);
  unpack(q2, d);
  CHECK(q2.request == 2 && q2.ign_cut_hw == 1 && q2.shift_id == 9 && q2.blip_ms == 60 && q2.counter == 77);
  CHECK_NEAR(q2.blip_target_pct, 20.0, 1e-6);
  GcuDiag g{7.6f, 0.0f, 85.0f, 61.0f, 48.25f, 96, 3, 0x2, 5}, g2{};
  pack(g, d);
  unpack(g2, d);
  CHECK_NEAR(g2.i_up_a, 7.6, 0.051);
  CHECK_NEAR(g2.t_up_c, 85, 0.5);
  CHECK_NEAR(g2.v48, 48.25, 0.13);
  CHECK(g2.last_shift_ms == 96 && g2.last_reject == 3 && g2.coils_disabled == 2 && g2.counter == 5);
  EngineFast e{9876, 33.5f, 1}, e2{};
  pack(e, d);
  unpack(e2, d);
  CHECK(e2.rpm == 9876 && e2.counter == 1);
  CHECK_NEAR(e2.throttle_pct, 33.5, 1e-6);
  EtcStatus s{2, 1, 18.0f, 4}, s2{};
  pack(s, d);
  unpack(s2, d);
  CHECK(s2.intervention == 2 && s2.bspd_ok == 1 && s2.counter == 4);
  CHECK(u8_scale(70.0f, 0.25f) == 255);  // saturates instead of wrapping
  CHECK(d[2] == 0);                      // ThrottleTarget not set by the GCU
  g.v48 = 70.0f;                         // 48 V rail clamps at 63.75 V in GCU_DIAG
  g.t_up_c = -60.0f;                     // below the -40 C offset: clamps to raw 0
  pack(g, d);
  CHECK(d[4] == 255 && d[2] == 0);
  unpack(g2, d);
  CHECK_NEAR(g2.v48, 63.75, 1e-6);
  CHECK_NEAR(g2.t_up_c, -40.0, 1e-6);
}

int main() {
  RUN(timing_from_tau);
  RUN(upshift_success);
  RUN(upshift_from_first_and_neutral_goes_to_second);
  RUN(upshift_timeout);
  RUN(top_gear_rejected);
  RUN(downshift_with_blip);
  RUN(downshift_overrev_blocked);
  RUN(bottom_gear_rejected);
  RUN(neutral_to_first_no_blip);
  RUN(stale_rpm_inhibits_downshift);
  RUN(neutral_find_from_first);
  RUN(neutral_find_from_second);
  RUN(neutral_find_retries_then_times_out);
  RUN(thermal_model_heats_cools_inhibits);
  RUN(thermal_inhibit_blocks_shift);
  RUN(duty_budget_limits_rapid_shifts);
  RUN(open_circuit_fault);
  RUN(over_current_fault);
  RUN(stuck_on_fault);
  RUN(supply_window);
  RUN(request_queue_during_lockout);
  RUN(debouncer);
  RUN(arbiter_hardwired_and_can);
  RUN(gear_decoder);
  RUN(unknown_gear_timed_upshift);
  RUN(clutch_channel_current_control);
  RUN(proposed_frames_roundtrip);
  printf("\n%d tests, %d failed; %d checks, %d failed\n", g_tests, g_tests_failed, g_checks, g_fail);
  return g_fail ? 1 : 0;
}
