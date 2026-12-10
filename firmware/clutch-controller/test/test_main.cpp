// Host-side unit tests for clutch_core (g++, no Arduino, no network).
//   make -C firmware/clutch-controller/test
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "ccu_can.h"
#include "clutch_config.h"
#include "clutch_inputs.h"
#include "clutch_supervisor.h"
#include "position_controller.h"

using namespace clutch;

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
// Brushed DC motor (R, L, kt; 12 V class) -> 1.5:1 spur -> 6 mm ball screw -> cable -> clutch release lever. The
// clutch spring acts only above x = 0 (below that is cable slack); hard stops 1 mm outside the calibrated travel.
// Gear + screw losses act as a friction band: pulling needs F k / eta, holding against the spring only F k eta
// (about 9 A and 6.5 A at 300 N). Integrated at 20 us.
struct Plant {
  Config cfg;
  float x_mm = 0.0f;        // nut travel; 0 = engaged, travel_mm = calibrated full travel
  float w = 0.0f;           // motor speed rad/s
  float i = 0.0f;           // motor current A (positive = disengaging)
  float v_bridge = 13.0f;   // 12 V system with the engine running, after the harness drop
  float l_h = 0.0001f, j = 1.5e-5f, b = 5e-6f, coulomb_nm = 0.008f;
  float hw_limit_a = 30.0f;   // board: cycle-by-cycle current limit
  float spring_scale = 1.0f;  // stiffer/softer clutch than the feed-forward assumes
  bool jam = false;           // mechanism seized
  bool short_motor = false;   // bridge output (motor leads) shorted: only the wiring limits the current
  explicit Plant(const Config& c) : cfg(c) {}

  float spring_n() const {
    if (x_mm <= 0.0f) return 0.0f;
    const ActuatorParams& a = cfg.act;
    const float p = x_mm / a.travel_mm;
    return spring_scale * (a.spring_f0_n + (a.spring_f100_n - a.spring_f0_n) * p);
  }
  float v_pos() const { return 0.8f + 3.2f * x_mm / cfg.act.travel_mm; }

  void step_ms(float duty, bool en) {
    const ActuatorParams& a = cfg.act;
    const float k = (a.lead_mm * 0.001f) / (6.2831853f * a.gear_ratio);  // m of nut per rad of motor
    const float eta = a.efficiency;
    for (int s = 0; s < 50; s++) {
      const float dt = 20e-6f;
      if (en) {
        const float r = short_motor ? 0.05f : a.r_ohm;
        float v = short_motor ? v_bridge * (duty > 0 ? 1.0f : (duty < 0 ? -1.0f : 0.0f)) : duty * v_bridge;
        // cycle-by-cycle limit: the bridge freewheels for the rest of the PWM period
        if (fabsf(i) > hw_limit_a) v = 0.0f;
        // a short across the bridge output bypasses the motor: no back-EMF, no torque
        i += dt * (v - r * i - (short_motor ? 0.0f : a.kt_nm_per_a * w)) / l_h;
      } else {
        i = 0.0f;  // bridge off: fast decay through the body diodes, current gone well within a tick
      }
      if (jam) { w = 0; continue; }
      const float t_sp = spring_n() * k;  // spring torque at the motor, ideal mechanism
      const float t_m = short_motor ? 0.0f : a.kt_nm_per_a * i;
      float t_net;
      if (fabsf(w) < 1e-3f) {
        const float fwd = t_m - t_sp / eta - coulomb_nm;   // breaks away forward (pulling)
        const float back = t_m - t_sp * eta + coulomb_nm;  // spring back-drives the motor
        if (fwd > 0.0f) t_net = fwd;
        else if (back < 0.0f) t_net = back;
        else { w = 0; continue; }
      } else {
        const float load = w > 0 ? t_sp / eta : t_sp * eta;
        t_net = t_m - load - b * w - (w > 0 ? coulomb_nm : -coulomb_nm);
      }
      const float w_new = w + dt * t_net / j;
      w = (fabsf(w) >= 1e-3f && w * w_new < 0.0f) ? 0.0f : w_new;  // friction stops it, does not reverse it
      x_mm += dt * w * k * 1000.0f;
      if (x_mm < -1.0f) { x_mm = -1.0f; if (w < 0) w = 0; }
      if (x_mm > a.travel_mm + 1.0f) { x_mm = a.travel_mm + 1.0f; if (w > 0) w = 0; }
    }
  }
};

static Calibration cal0() {
  Calibration k = nominal_calibration();
  k.valid = true;
  return k;
}

// Supervisor + plant + a configurable car around them.
struct Rig {
  Config cfg;
  Calibration cal;
  Supervisor sup;
  Plant plant;
  Inputs in{};
  Outputs out{};
  uint32_t t = 1000;
  float paddle_ratio = 0.10f;    // wired paddle CLUTCH_PAD / +5V_SENS
  bool wired_broken = false;     // wiper open: reads 0 V
  bool can_on = true;            // dash GEAR_REQ, ENGINE_FAST, GEAR_STATUS, DASH_DISPLAY2 present
  float can_paddle_pct = 0.0f;
  float rpm = 4000.0f;
  uint8_t gear = 1;
  float speed = 0.0f;
  float max_pos = 0, max_abs_i = 0;

  Rig(const Config& c, const Calibration& k) : cfg(c), cal(k), sup(cfg, cal), plant(cfg) {}
  explicit Rig(const Config& c) : Rig(c, cal0()) {}
  Rig() : Rig(default_config()) {}

  void tick() {
    in.now_ms = t;
    in.v_sens = 5.0f;
    in.v_pad = wired_broken ? 0.0f : paddle_ratio * 5.0f;
    in.v_pos = plant.v_pos();
    in.v_bridge = plant.v_bridge;
    in.v12 = 13.0f;
    in.i_motor_a = plant.i;
    if (can_on) {
      in.gear_req_seen = in.rpm_seen = in.gear_seen = in.speed_seen = true;
      if (t % 20 == 0) { in.gear_req_rx_ms = t; in.can_paddle_pct = can_paddle_pct; }
      if (t % 10 == 0) { in.rpm_rx_ms = t; in.rpm = rpm; }
      if (t % 50 == 0) { in.gear_rx_ms = t; in.gear = gear; }
      if (t % 100 == 0) { in.speed_rx_ms = t; in.speed_kmh = speed; }
    }
    sup.step(in, out);
    in.cmd_new = false;
    plant.step_ms(out.duty, out.bridge_en);
    if (plant.x_mm > max_pos) max_pos = plant.x_mm;
    if (fabsf(plant.i) > max_abs_i) max_abs_i = fabsf(plant.i);
    t++;
  }
  void run(int ms) { for (int k = 0; k < ms; k++) tick(); }
  float pos_pct() const { return 100.0f * plant.x_mm / cfg.act.travel_mm; }
  // paddle at p % of its calibrated travel
  void paddle(float p) { paddle_ratio = cal.pad_released + (cal.pad_pulled - cal.pad_released) * p / 100.0f; }
  void cmd(CalCommand c, uint16_t key = 0xC1C7, float bite = 0.0f, LaunchMode lm = LaunchMode::Keep) {
    in.cmd_new = true;
    in.cal_command = c;
    in.cal_key = key;
    in.cmd_bite_pct = bite;
    in.launch_mode = lm;
    tick();
  }
};

// ------------------------------------------------------------------ tests
TEST(config_and_feedforward) {
  Config c = default_config();
  CHECK(calibration_ok(c, cal0()));
  CHECK(!nominal_calibration().valid);
  // full travel: 300 N x 0.006 m / (2 pi x 1.5) = 0.191 Nm at the motor -> 7.64 A (middle of the band between
  // 6.5 A holding and 9.0 A pulling with eta 0.85)
  const float d100 = spring_hold_duty(c, 100.0f, 13.0f);
  CHECK_NEAR(d100 * 13.0f / c.act.r_ohm, 7.639, 0.01);
  CHECK(spring_hold_duty(c, 0.0f, 13.0f) == 0.0f);
  CHECK(spring_hold_duty(c, 50.0f, 13.0f) < d100);
  Calibration k = cal0();
  k.pos_v_disengaged = k.pos_v_engaged + 0.5f;  // span too small
  CHECK(!calibration_ok(c, k));
  k = cal0();
  k.bite_pct = 95.0f;
  CHECK(!calibration_ok(c, k));
}

TEST(paddle_mapping) {
  Config c = default_config();
  Calibration k = cal0();
  CHECK(paddle_percent(c, k, 0.10f) == 0.0f);
  CHECK(paddle_percent(c, k, 0.11f) == 0.0f);   // deadband 3 %
  CHECK(paddle_percent(c, k, 0.90f) == 100.0f);
  CHECK(paddle_percent(c, k, 0.89f) == 100.0f);
  CHECK_NEAR(paddle_percent(c, k, 0.50f), 50.0, 0.01);
  // map: monotonic, ends fixed, friction zone over paddle 20-80 %
  float last = -1;
  for (int p = 0; p <= 100; p++) {
    const float v = paddle_to_clutch(c, 35.0f, (float)p);
    CHECK(v >= last);
    last = v;
  }
  CHECK(paddle_to_clutch(c, 35.0f, 0.0f) == 0.0f);
  CHECK_NEAR(paddle_to_clutch(c, 35.0f, 100.0f), 100.0, 1e-4);
  CHECK_NEAR(paddle_to_clutch(c, 35.0f, 20.0f), 25.0, 1e-4);
  CHECK_NEAR(paddle_to_clutch(c, 35.0f, 50.0f), 35.0, 1e-4);
  CHECK_NEAR(paddle_to_clutch(c, 35.0f, 80.0f), 45.0, 1e-4);
  // 60 % of the paddle travel covers 20 % of clutch travel: 3x finer than linear in the friction zone
  CHECK_NEAR((paddle_to_clutch(c, 35.0f, 60.0f) - paddle_to_clutch(c, 35.0f, 40.0f)) / 20.0f, 1.0 / 3.0, 1e-4);
  CHECK_NEAR(position_percent(k, 0.8f), 0.0, 1e-4);
  CHECK_NEAR(position_percent(k, 4.0f), 100.0, 1e-4);
}

TEST(paddle_range_fault_and_can_fallback) {
  Config c = default_config();
  Calibration k = cal0();
  PaddleInput pi(c);
  uint32_t t = 100;
  PaddleReading r = pi.update(t, k, 2.5f, 5.0f, true, 30.0f, t);
  CHECK(r.source == PaddleReading::Wired && r.wired_ok);
  CHECK_NEAR(r.paddle_pct, 50.0, 0.01);
  // open wiper: not used at once, fault after 20 ms, then the CAN copy
  ++t;
  r = pi.update(t, k, 0.0f, 5.0f, true, 30.0f, t);
  CHECK(r.source == PaddleReading::None && !r.range_fault);
  for (int i = 0; i < 25; i++) { ++t; r = pi.update(t, k, 0.0f, 5.0f, true, 30.0f, t); }
  CHECK(r.range_fault && r.source == PaddleReading::Can);
  CHECK_NEAR(r.paddle_pct, 30.0, 1e-4);
  // CAN stale as well -> none
  r = pi.update(t + 200, k, 0.0f, 5.0f, true, 30.0f, t);
  CHECK(r.source == PaddleReading::None);
  // short to the supply
  PaddleInput p2(c);
  for (int i = 0; i < 25; i++) r = p2.update(1000 + i, k, 4.95f, 5.0f, false, 0, 0);
  CHECK(r.range_fault);
  // supply out of range: wired paddle unusable
  PaddleInput p3(c);
  r = p3.update(5, k, 2.0f, 4.0f, false, 0, 0);
  CHECK(!r.supply_ok && !r.wired_ok);
  // disagreement wired vs CAN
  PaddleInput p4(c);
  for (int i = 0; i < 250; i++) r = p4.update(2000 + i, k, 2.5f, 5.0f, true, 80.0f, 2000 + i);
  CHECK(r.disagree && r.source == PaddleReading::Wired);
}

TEST(position_step_response) {
  // closed loop, 0 -> 50 % and 50 -> 90 % and back, measured on the plant
  Rig r;
  r.run(100);
  CHECK(r.out.state == State::Ready);
  r.paddle(50.0f);  // -> clutch 35 % (bite)
  int settle = -1;
  float peak = 0;
  for (int k = 0; k < 600; k++) {
    r.tick();
    const float p = r.pos_pct();
    if (p > peak) peak = p;
    if (settle < 0 && fabsf(p - 35.0f) < 2.0f) settle = k;
    if (settle >= 0 && fabsf(p - 35.0f) >= 2.0f && k < 300) settle = -1;
  }
  printf("    0->35 %%: settle (+-2 %%) %d ms, overshoot %.1f %%, steady %.2f %%\n", settle, (double)(peak - 35.0f), (double)r.pos_pct());
  CHECK(settle > 0 && settle < 100);
  CHECK(peak - 35.0f < 5.0f);
  CHECK_NEAR(r.pos_pct(), 35.0, 0.6);
  // full disengagement
  r.paddle(100.0f);
  int t90 = -1;
  for (int k = 0; k < 600; k++) { r.tick(); if (t90 < 0 && r.pos_pct() > 90.0f) t90 = k; }
  printf("    35->100 %%: 90 %% reached after %d ms, peak current %.1f A\n", t90, (double)r.max_abs_i);
  CHECK(t90 > 0 && t90 < 200);
  CHECK_NEAR(r.pos_pct(), 100.0, 1.0);
  CHECK(r.max_abs_i < r.cfg.i_limit_a + 3.0f);
  CHECK((r.out.faults & fault::OVER_CURRENT) == 0);
  // release: engaged and parked (motor off, no residual pull on the lever)
  r.paddle(0.0f);
  r.run(600);
  CHECK(r.pos_pct() < 3.0f);
  CHECK(r.sup.controller().parked() && r.out.duty == 0.0f);
  CHECK(r.plant.spring_n() < 50.0f);
}

TEST(disengage_time) {
  // Full disengagement from engaged (shift assist / paddle snap), the actuator's design target: < 80 ms.
  // Time from the request to 95 % of the travel, at 13 V (engine running) and 12 V (battery only).
  const float volts[2] = {13.0f, 12.0f};
  for (int n = 0; n < 2; n++) {
    Rig r;
    r.plant.v_bridge = volts[n];
    r.run(100);
    r.max_abs_i = 0;
    r.paddle(100.0f);
    int t90 = -1, t95 = -1;
    float i_sum = 0;
    for (int k = 0; k < 300; k++) {
      r.tick();
      if (t95 < 0) i_sum += r.plant.i;
      if (t90 < 0 && r.pos_pct() >= 90.0f) t90 = k + 1;
      if (t95 < 0 && r.pos_pct() >= 95.0f) t95 = k + 1;
    }
    printf("    0->100 %% at %.0f V: 90 %% in %d ms, 95 %% in %d ms, mean %.1f A, peak %.1f A, overshoot %.1f %%\n",
           (double)volts[n], t90, t95, (double)(t95 > 0 ? i_sum / (float)t95 : 0.0f), (double)r.max_abs_i,
           (double)(100.0f * r.max_pos / r.cfg.act.travel_mm - 100.0f));
    CHECK(t95 > 0 && t95 < (n == 0 ? 80 : 90));
    CHECK(r.max_abs_i < r.cfg.i_limit_a + 3.0f);
    CHECK(100.0f * r.max_pos / r.cfg.act.travel_mm < 103.0f);
    CHECK_NEAR(r.pos_pct(), 100.0, 1.0);
    CHECK((r.out.faults & fault::OVER_CURRENT) == 0);
    // holding disengaged: about 6.5-7.6 A (inside the friction band), no thermal trip
    r.run(3000);
    printf("    holding at 100 %%: %.1f A\n", (double)r.plant.i);
    CHECK(r.plant.i > 5.5f && r.plant.i < 9.5f);
    CHECK(r.out.state == State::Ready && (r.out.faults & fault::OVER_CURRENT) == 0);
  }
}

TEST(robust_to_spring_error) {
  Config c = default_config();
  Rig r(c);
  r.plant.spring_scale = 1.4f;  // clutch 40 % stiffer than the feed-forward model: the integrator takes it
  r.run(100);
  r.paddle(80.0f);
  r.run(800);
  printf("    spring +40 %%: position %.2f %% for target %.2f %%\n", (double)r.pos_pct(), (double)r.out.target_pct);
  CHECK_NEAR(r.out.target_pct, paddle_to_clutch(c, 35.0f, paddle_percent(c, r.cal, r.paddle_ratio)), 1e-3);
  CHECK_NEAR(r.pos_pct(), r.out.target_pct, 0.6);
}

TEST(current_limiter) {
  Config c = default_config();
  c.i_trip_a = 40.0f;     // keep the trips out of this test
  c.i_rms_trip_a = 40.0f;
  Rig r(c);
  r.run(100);
  r.plant.jam = true;      // seized: stall current would be 52 A (the board chops at 30 A)
  r.paddle(100.0f);
  r.run(300);
  CHECK(r.sup.controller().current_limited());
  CHECK(fabsf(r.plant.i) < c.i_limit_a + 1.0f);
  printf("    seized actuator: current held at %.1f A (limit %.0f A), peak %.1f A\n", (double)r.plant.i, (double)c.i_limit_a, (double)r.max_abs_i);
}

TEST(over_current_trip_latch_rearm) {
  Rig r;
  r.run(100);
  r.plant.short_motor = true;   // leads shorted: current rises far past the limiter's reach
  r.paddle(100.0f);
  r.run(100);
  CHECK(r.out.faults & fault::OVER_CURRENT);
  CHECK(r.out.state == State::Disabled && !r.out.bridge_en && r.out.duty == 0.0f);
  CHECK(r.out.oc_trips == 1);
  // fault removed, but the paddle is still pulled: stays latched
  r.plant.short_motor = false;
  r.run(1000);
  CHECK(r.out.state == State::Disabled);
  // paddle released -> re-arm after the delay
  r.paddle(0.0f);
  r.run(600);
  CHECK(r.out.state == State::Ready && (r.out.faults & fault::OVER_CURRENT) == 0);
  // three re-arms per power cycle, then it stays off
  for (int n = 0; n < 4; n++) {
    r.plant.short_motor = true;
    r.paddle(100.0f);
    r.run(100);
    r.plant.short_motor = false;
    r.paddle(0.0f);
    r.run(600);
  }
  CHECK(r.out.state == State::Disabled && (r.out.faults & fault::OVER_CURRENT));
}

TEST(rms_thermal_trip) {
  Config c = default_config();
  c.i_limit_a = 15.0f;  // limiter above the rms trip (10 A), below the instantaneous trip (25 A)
  Rig r(c);
  r.run(100);
  r.plant.jam = true;
  r.paddle(100.0f);
  int t_trip = -1;
  for (int k = 0; k < 5000 && t_trip < 0; k++) { r.tick(); if (r.out.faults & fault::OVER_CURRENT) t_trip = k; }
  printf("    stalled at ~15 A: I^2 filter trips after %d ms\n", t_trip);
  CHECK(t_trip > 500 && t_trip < 4000);
}

TEST(gate_driver_fault) {
  Rig r;
  r.run(100);
  r.in.gate_fault = true;
  r.run(10);
  CHECK(r.out.state == State::Disabled && (r.out.faults & fault::OVER_CURRENT));
}

TEST(position_sensor_fault_disables) {
  Rig r;
  r.run(100);
  r.paddle(60.0f);
  r.run(300);
  // the sensor wire breaks: the pin reads 0 V (the supervisor is stepped directly, the plant is not used)
  for (int k = 0; k < 20; k++) {
    r.in.now_ms = r.t++;
    r.in.v_pos = 0.0f;
    r.sup.step(r.in, r.out);
  }
  CHECK(r.out.faults & fault::POS_RANGE);
  CHECK(r.out.state == State::Disabled && !r.out.bridge_en);
  // sensor back: Ready again
  r.run(20);
  CHECK(r.out.state == State::Ready);
}

TEST(bridge_supply_window) {
  Rig r;
  r.run(100);
  r.plant.v_bridge = 8.0f;    // weak battery / cranking dip
  r.run(30);
  CHECK(r.out.state == State::Ready);  // 50 ms persistence
  r.run(30);
  CHECK((r.out.faults & fault::BRIDGE_SUPPLY) && r.out.state == State::Disabled && !r.out.bridge_en);
  r.plant.v_bridge = 9.2f;    // inside the window but not past the hysteresis
  r.run(20);
  CHECK(r.out.state == State::Disabled);
  r.plant.v_bridge = 13.0f;
  r.run(2);
  CHECK(r.out.state == State::Ready);
  r.plant.v_bridge = 17.0f;   // over-voltage (charger fault / load dump)
  r.run(60);
  CHECK((r.out.faults & fault::BRIDGE_SUPPLY) && r.out.state == State::Disabled);
  r.plant.v_bridge = 14.0f;
  r.run(2);
  CHECK(r.out.state == State::Ready);
}

TEST(over_temperature) {
  Rig r;
  r.run(100);
  r.in.t_bridge_c = 115.0f;
  r.run(2);
  CHECK((r.out.faults & fault::OVER_TEMP) && r.out.state == State::Disabled);
  r.in.t_bridge_c = 100.0f;
  r.run(2);
  CHECK(r.out.state == State::Disabled);
  r.in.t_bridge_c = 80.0f;
  r.run(2);
  CHECK(r.out.state == State::Ready);
}

TEST(wired_paddle_fails_can_takes_over) {
  Rig r;
  r.run(100);
  r.paddle(100.0f);
  r.can_paddle_pct = 100.0f;
  r.run(400);
  CHECK(r.pos_pct() > 95.0f);
  r.wired_broken = true;
  r.run(100);
  CHECK(r.out.faults & fault::PAD_RANGE);
  CHECK(r.out.source == Source::PaddleCan && r.out.state == State::Ready);
  CHECK(r.pos_pct() > 95.0f);  // no drop during the switch-over (target held for the 20 ms debounce)
  r.can_paddle_pct = 0.0f;
  r.run(500);
  CHECK(r.pos_pct() < 3.0f);
}

TEST(both_paddles_lost_degraded_engage) {
  Rig r;
  r.run(100);
  r.paddle(100.0f);
  r.can_paddle_pct = 100.0f;
  r.run(400);
  r.wired_broken = true;
  r.can_on = false;   // dash silent too
  r.run(300);
  CHECK(r.out.state == State::Degraded && r.out.source == Source::None);
  CHECK(r.out.faults & fault::GEAR_REQ_TIMEOUT);
  // engages at the limited rate (25 %/s): about 4 s from free to engaged, never a step
  float last = r.out.target_pct;
  bool monotonic = true;
  for (int k = 0; k < 4500; k++) {
    r.tick();
    if (r.out.target_pct > last + 1e-3f) monotonic = false;
    CHECK(last - r.out.target_pct < 0.05f);
    last = r.out.target_pct;
  }
  CHECK(monotonic);
  CHECK(r.pos_pct() < 3.0f);
}

TEST(can_loss_keeps_wired_paddle_drops_automatics) {
  Rig r;
  r.run(100);
  r.rpm = 1500;   // would trigger anti-stall in gear
  r.can_on = false;
  r.run(500);
  CHECK(r.out.faults & fault::RPM_STALE);
  CHECK(r.out.faults & fault::GEAR_REQ_TIMEOUT);
  CHECK(r.out.state == State::Ready);  // no anti-stall without fresh data
  r.paddle(100.0f);
  r.run(400);
  CHECK(r.out.source == Source::Paddle && r.pos_pct() > 95.0f);
}

TEST(gcu_assist_and_timeout) {
  Rig r;
  r.run(100);
  // GCU asks for a full disengagement with a 300 ms budget, sending at 100 Hz for 150 ms only
  for (int k = 0; k < 150; k++) {
    if (k % 10 == 0) {
      r.in.creq_seen = true;
      r.in.creq_rx_ms = r.t;
      r.in.creq = ClutchRequest::Disengage;
      r.in.creq_hold_ms = 300;
    }
    r.tick();
  }
  CHECK(r.out.state == State::Assist && r.out.source == Source::Gcu);
  CHECK(r.pos_pct() > 80.0f);
  r.run(40);   // frames stopped: dropped after 30 ms although the budget is not used up
  CHECK(r.out.faults & fault::CLUTCH_REQ_TIMEOUT);
  CHECK(r.out.state == State::Ready);
  r.run(400);
  CHECK(r.pos_pct() < 3.0f);
  // driver paddle wins when it asks for more: bite request, paddle fully pulled
  r.paddle(100.0f);
  for (int k = 0; k < 300; k++) {
    if (k % 10 == 0) { r.in.creq_rx_ms = r.t; r.in.creq = ClutchRequest::Bite; r.in.creq_hold_ms = 500; }
    r.tick();
  }
  CHECK(r.out.source == Source::Paddle && r.pos_pct() > 95.0f);
  CHECK((r.out.faults & fault::CLUTCH_REQ_TIMEOUT) == 0);
}

TEST(launch_sequence) {
  Rig r;
  r.rpm = 7000;
  r.gear = 1;
  r.speed = 0;
  r.in.launch_arm = true;
  r.run(200);
  CHECK(r.out.state == State::Ready);  // paddle not pulled yet
  r.paddle(100.0f);
  r.run(400);
  CHECK(r.out.state == State::LaunchArmed);
  CHECK(r.pos_pct() > 95.0f);
  // driver drops the paddle
  r.paddle(0.0f);
  r.run(5);
  CHECK(r.out.state == State::Launch && r.out.source == Source::Launch);
  r.run(55);
  CHECK_NEAR(r.out.target_pct, 40.0, 1.0);  // bite 35 + 5
  // the ramp: engaged after about 400 ms at full engine speed
  int t_end = -1;
  for (int k = 0; k < 1500 && t_end < 0; k++) { r.tick(); if (r.out.state == State::Ready) t_end = k; }
  printf("    launch: bite step then ramp to engaged in %d ms\n", t_end + 60);
  CHECK(t_end > 350 && t_end < 450);
  r.run(200);
  CHECK(r.pos_pct() < 3.0f);
}

TEST(launch_bog_slows_ramp_and_abort) {
  Rig r;
  r.rpm = 4000;   // between bog (3500) and min (5000): ramp at 1/3 speed
  r.in.launch_arm = true;
  r.run(100);
  r.paddle(100.0f);
  r.run(400);
  CHECK(r.out.state == State::LaunchArmed);
  r.paddle(0.0f);
  r.run(260);
  const float t_slow = r.out.target_pct;
  CHECK(t_slow > 40.0f - 200.0f / 400.0f * 40.0f / 3.0f - 2.0f && t_slow < 40.0f);
  r.rpm = 3000;   // bogging: ramp stops
  r.run(50);
  const float held = r.out.target_pct;
  r.run(100);
  CHECK_NEAR(r.out.target_pct, held, 0.01);
  // driver pulls the paddle again -> abort, paddle in control
  r.paddle(100.0f);
  r.run(20);
  CHECK(r.out.state != State::Launch);
  // launch never arms when moving, in another gear, or with launch switched off
  Rig m;
  m.in.launch_arm = true;
  m.speed = 10.0f;
  m.run(100);
  m.paddle(100.0f);
  m.run(300);
  CHECK(m.out.state == State::Ready);
  Rig g;
  g.in.launch_arm = true;
  g.gear = 2;
  g.run(100);
  g.paddle(100.0f);
  g.run(300);
  CHECK(g.out.state == State::Ready);
  Rig o;
  o.in.launch_arm = true;
  o.run(100);
  o.cmd(CalCommand::None, 0, 0, LaunchMode::Off);
  CHECK(!o.sup.launch_enabled());
  o.paddle(100.0f);
  o.run(300);
  CHECK(o.out.state == State::Ready);
}

TEST(anti_stall) {
  Rig r;
  r.gear = 2;
  r.rpm = 4000;
  r.run(200);
  CHECK(r.out.state == State::Ready && r.pos_pct() < 3.0f);
  // engine speed falls through 2000 rpm in gear
  for (int k = 0; k < 300; k++) { r.rpm -= 10.0f; r.tick(); }
  CHECK(r.out.state == State::AntiStall && r.out.source == Source::AntiStall);
  r.run(300);
  CHECK(r.pos_pct() > 95.0f);
  // driver blips the throttle: released after 200 ms above 3000 rpm, engaging at 100 %/s
  r.rpm = 3500;
  r.run(230);
  CHECK(r.out.target_pct < 100.0f);
  r.run(1200);
  CHECK(r.out.state == State::Ready && r.pos_pct() < 3.0f);
  // neutral: anti-stall ends (the clutch re-engages at the release rate), and does not start
  for (int k = 0; k < 300; k++) { r.rpm -= 10.0f; r.tick(); }
  CHECK(r.out.state == State::AntiStall);
  r.gear = 0;
  r.run(1100);
  CHECK(r.out.state == State::Ready);
  r.rpm = 1200;
  r.run(200);
  CHECK(r.out.state == State::Ready);
  // engine off: no anti-stall
  r.gear = 1;
  r.rpm = 0;
  r.run(200);
  CHECK(r.out.state == State::Ready);
  // nominal calibration only: automatics off
  Calibration k = cal0();
  k.valid = false;
  Rig n(default_config(), k);
  n.gear = 2;
  n.rpm = 1500;
  n.run(300);
  CHECK(n.out.state == State::Ready && (n.out.faults & fault::NO_CAL));
}

TEST(calibration_gating_and_store) {
  Rig r;
  r.gear = 0;     // neutral (in gear at 1500 rpm the anti-stall would hold the clutch open)
  r.rpm = 1500;   // engine running
  r.run(100);
  r.cmd(CalCommand::Enter);
  CHECK(r.out.state != State::Calibration);   // refused: engine running
  r.rpm = 0;
  r.run(20);
  r.cmd(CalCommand::Enter, 0x1234);
  CHECK(r.out.state != State::Calibration);   // refused: wrong key
  r.paddle(50.0f);
  r.run(20);
  r.cmd(CalCommand::Enter);
  CHECK(r.out.state != State::Calibration);   // refused: paddle pulled
  r.paddle(0.0f);
  r.run(20);
  r.cmd(CalCommand::Enter);
  CHECK(r.out.state == State::Calibration && r.out.source == Source::Calibration);
  // engaged end: paddle released, motor off
  r.run(200);
  r.cmd(CalCommand::StoreEngaged);
  // open loop: pull the paddle until the clutch is free, store, set the bite point, save
  r.paddle(100.0f);
  r.run(500);
  CHECK(r.out.duty > 0.0f && r.out.duty <= r.cfg.cal_duty_max + 1e-6f);
  r.cmd(CalCommand::StoreDisengaged);
  r.cmd(CalCommand::SetBite, 0xC1C7, 30.0f);
  r.cmd(CalCommand::Save);
  CHECK(r.out.cal_save);
  CHECK(r.sup.calibration().valid);
  CHECK_NEAR(r.sup.calibration().bite_pct, 30.0, 1e-4);
  CHECK(r.sup.calibration().pos_v_disengaged > r.sup.calibration().pos_v_engaged + 1.0f);
  r.paddle(0.0f);
  r.run(100);
  r.cmd(CalCommand::Exit);
  CHECK(r.out.state == State::Ready);
  // engine starts during calibration: aborted
  r.cmd(CalCommand::Enter);
  CHECK(r.out.state == State::Calibration);
  r.rpm = 1500;
  r.run(20);
  CHECK(r.out.state == State::Ready);
  // a bad calibration is not saved
  Rig b;
  b.gear = 0;
  b.rpm = 0;
  b.run(100);
  b.cmd(CalCommand::Enter);
  b.cmd(CalCommand::StoreEngaged);
  b.cmd(CalCommand::StoreDisengaged);  // actuator did not move: span 0
  b.cmd(CalCommand::Save);
  CHECK(!b.out.cal_save);
  b.cmd(CalCommand::Abort);
  CHECK(b.out.state == State::Ready);
}

TEST(tracking_fault) {
  Config c = default_config();
  c.i_trip_a = 30.0f;
  c.i_rms_trip_a = 30.0f;
  Rig r(c);
  r.run(100);
  r.plant.jam = true;
  r.paddle(60.0f);
  r.run(400);
  CHECK(r.out.faults & fault::TRACKING);
  CHECK(r.out.state != State::Disabled);
  r.run(2000);
  CHECK(r.out.state == State::Disabled);
}

TEST(init_and_watchdog_flag) {
  Rig r;
  r.in.watchdog_reset = true;
  r.tick();
  CHECK(r.out.state == State::Init && !r.out.bridge_en);
  r.run(60);
  CHECK(r.out.state == State::Ready && (r.out.faults & fault::WATCHDOG));
}

TEST(can_frames_roundtrip) {
  using namespace clutch::can;
  uint8_t d[8];
  CcuStatus s{42.5f, 50.0f, 3, 4, -3.4f, 0x2A55, 7, 35.0f}, s2{};
  pack(s, d);
  unpack(s2, d);
  CHECK_NEAR(s2.position_pct, 42.5, 1e-4);
  CHECK_NEAR(s2.target_pct, 50.0, 1e-4);
  CHECK(s2.state == 3 && s2.source == 4 && s2.faults == 0x2A55 && s2.counter == 7);
  CHECK_NEAR(s2.current_a, -3.4, 1e-4);
  CHECK_NEAR(s2.bite_pct, 35.0, 1e-4);
  s.current_a = 40.0f;  // saturates at +25.4 A instead of wrapping
  s.position_pct = 120.0f;
  pack(s, d);
  unpack(s2, d);
  CHECK_NEAR(s2.current_a, 25.4, 1e-4);
  CHECK_NEAR(s2.position_pct, 100.0, 1e-4);
  CcuDiag g{2.345f, 4.5f, 5.0f, 13.7f, -37.0f, 85.0f, 9}, g2{};
  pack(g, d);
  unpack(g2, d);
  CHECK_NEAR(g2.v_pos, 2.346, 0.0011);
  CHECK_NEAR(g2.v_pad, 4.5, 0.0011);
  CHECK_NEAR(g2.v_sens, 5.0, 0.013);
  CHECK_NEAR(g2.v_bridge, 13.7, 1e-4);
  CHECK_NEAR(g2.duty_pct, -37.0, 1e-4);
  CHECK_NEAR(g2.t_bridge_c, 85.0, 1e-4);
  g.v_bridge = 30.0f;  // clamps at 25.5 V
  pack(g, d);
  unpack(g2, d);
  CHECK_NEAR(g2.v_bridge, 25.5, 1e-4);
  ClutchReq q{1, 9, 300, 200}, q2{};
  pack(q, d);
  CHECK(unpack(q2, d, 4));
  CHECK(q2.request == 1 && q2.request_id == 9 && q2.hold_ms == 300 && q2.counter == 200);
  CHECK(!unpack(q2, d, 3));
  CcuCmd m{4, 2, 30.5f, 0xC1C7, 1}, m2{};
  pack(m, d);
  CHECK(unpack(m2, d, 5));
  CHECK(m2.cal_command == 4 && m2.launch_mode == 2 && m2.cal_key == 0xC1C7 && m2.counter == 1);
  CHECK_NEAR(m2.bite_pct, 30.5, 1e-4);
  // the generated code agrees on the IDs
  CHECK(CLUTCH_REQ_ID == 0x0A5 && CCU_STATUS_ID == 0x0A6 && CCU_DIAG_ID == 0x0A7 && CCU_CMD_ID == 0x0A8);
}

int main() {
  RUN(config_and_feedforward);
  RUN(paddle_mapping);
  RUN(paddle_range_fault_and_can_fallback);
  RUN(position_step_response);
  RUN(disengage_time);
  RUN(robust_to_spring_error);
  RUN(current_limiter);
  RUN(over_current_trip_latch_rearm);
  RUN(rms_thermal_trip);
  RUN(gate_driver_fault);
  RUN(position_sensor_fault_disables);
  RUN(bridge_supply_window);
  RUN(over_temperature);
  RUN(wired_paddle_fails_can_takes_over);
  RUN(both_paddles_lost_degraded_engage);
  RUN(can_loss_keeps_wired_paddle_drops_automatics);
  RUN(gcu_assist_and_timeout);
  RUN(launch_sequence);
  RUN(launch_bog_slows_ramp_and_abort);
  RUN(anti_stall);
  RUN(calibration_gating_and_store);
  RUN(tracking_fault);
  RUN(init_and_watchdog_flag);
  RUN(can_frames_roundtrip);
  printf("\n%d tests, %d failed; %d checks, %d failed\n", g_tests, g_tests_failed, g_checks, g_fail);
  return g_fail ? 1 : 0;
}
