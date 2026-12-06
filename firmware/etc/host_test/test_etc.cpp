// Host unit tests for the ETC core (2026 reconstruction). Build with
//   cmake -S firmware/etc/host_test -B build && cmake --build build && ctest --test-dir build
// (links the cantools-generated CAN1 code from daq/firmware/lib/dimora_can).
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "etc_can.h"
#include "etc_core.h"

using namespace etc;

static int g_fail = 0, g_checks = 0;
#define CHECK(c)                                                              \
  do {                                                                        \
    ++g_checks;                                                               \
    if (!(c)) { ++g_fail; printf("  FAIL %s:%d  %s\n", __FILE__, __LINE__, #c); } \
  } while (0)
#define CHECK_NEAR(a, b, tol) CHECK(fabs((double)(a) - (double)(b)) <= (tol))

// ------------------------------------------------------------------ simulated car
static Calibration testCal() {
  Calibration c = defaultCalibration();
  c.valid = true;
  return c;
}

struct Sim {
  EtcController ctl;
  Calibration cal = testCal();
  uint32_t t = 0;
  float pedal = 0;           // driver pedal %
  float apps2_offset = 0;    // % disagreement injected on APPS2
  float tps2_offset = 0;     // % disagreement injected on TPS2
  float pos = 8.0f;          // plate position % (plant state)
  bool plant = true;         // integrate the throttle-body model
  bool stuck = false;        // plate stuck (target-deviation test)
  float bse_v = 0.5f;
  bool bspd_ok = true;
  bool button = false;
  float apps1_override = -1;
  Outputs last = {0, false, false, false};

  void begin(bool cal_valid = true, bool enter_cal = false) { ctl.begin(cal, cal_valid, false, enter_cal); }

  static float v(float pct, float v0, float v100) { return v0 + (v100 - v0) * pct / 100.0f; }

  Inputs inputs() const {
    Inputs in;
    in.now_ms = t;
    in.apps1_v = apps1_override >= 0 ? apps1_override : v(pedal, cal.apps1_v0, cal.apps1_v100);
    in.apps2_v = v(pedal + apps2_offset, cal.apps2_v0, cal.apps2_v100);
    in.tps1_v = v(pos, cal.tps1_v0, cal.tps1_v100);
    in.tps2_v = v(pos + tps2_offset, cal.tps2_v0, cal.tps2_v100);
    in.bse_v = bse_v;
    in.supply_a_v = 5.0f;
    in.supply_b_v = 5.0f;
    in.battery_v = 13.5f;
    in.motor_current_a = fabsf(last.duty) * 3.0f;
    in.bspd_ok = bspd_ok;
    in.cal_button = button;
    return in;
  }

  // DV-E5-like plant: velocity proportional to (motor torque - spring torque), plate stops at 0/100 %
  void plantStep(const Outputs& o) {
    if (!plant || stuck) return;
    const float limp = 8.0f;
    const float e = pos - limp;
    const float spring = (fabsf(e) < 0.2f ? 0.0f : (e > 0 ? 0.09f : -0.09f)) + 0.0022f * e;
    const float drive = o.motor_enable ? o.duty : 0.0f;
    float vel = 900.0f * (drive - spring);   // %/s
    if (!o.motor_enable) vel = -e * 25.0f;   // unpowered: spring returns the plate (~0.15 s)
    pos += vel * 0.001f;
    if (pos < 0) pos = 0;
    if (pos > 100) pos = 100;
  }

  void run(uint32_t ms) {
    for (uint32_t i = 0; i < ms; ++i) {
      last = ctl.step(inputs());
      plantStep(last);
      ++t;
    }
  }
};

// ------------------------------------------------------------------ tests
static void test_maps_and_scaling() {
  CHECK_NEAR(toPct(2.4f, 0.6f, 4.2f), 50.0f, 1e-3);
  CHECK_NEAR(toPct(2.5f, 4.5f, 0.5f), 50.0f, 1e-3);   // falling track
  for (int m = 0; m < NUM_MAPS; ++m) {
    CHECK_NEAR(mapPedal(m, 0), 0.0f, 1e-6);
    float prev = -1;
    for (int p = 0; p <= 100; ++p) {
      const float t = mapPedal(m, (float)p);
      CHECK(t >= prev);
      prev = t;
    }
  }
  CHECK_NEAR(mapPedal(0, 37), 37.0f, 1e-4);
  CHECK_NEAR(mapPedal(0, 150), 100.0f, 1e-4);
  CHECK_NEAR(mapPedal(3, 100), 70.0f, 1e-4);           // wet map caps the opening
  CHECK(mapPedal(1, 30) < 30.0f && mapPedal(2, 30) > 30.0f);
}

static void test_persist() {
  Persist p(100);
  CHECK(!p.update(true, 0));
  CHECK(!p.update(true, 100));    // exactly 100 ms is not "more than 100 ms"
  CHECK(p.update(true, 101));
  CHECK(!p.update(false, 102));
  CHECK(!p.update(true, 150));
  CHECK(!p.update(true, 250));
  CHECK(p.update(true, 251));
}

static void test_cal_blob() {
  Calibration c = testCal();
  c.limp_pct = 7.25f;
  c.spring_return_ms = 123;
  uint8_t b[CAL_BLOB_SIZE];
  calToBlob(c, b);
  Calibration r = defaultCalibration();
  CHECK(calFromBlob(b, &r));
  CHECK(r.valid);
  CHECK_NEAR(r.limp_pct, 7.25f, 1e-6);
  CHECK(r.spring_return_ms == 123);
  b[10] ^= 0x40;
  CHECK(!calFromBlob(b, &r));
  uint8_t erased[CAL_BLOB_SIZE];
  memset(erased, 0xFF, sizeof(erased));
  CHECK(!calFromBlob(erased, &r));
  CHECK(crc16((const uint8_t*)"123456789", 9) == 0x29B1);
}

static void test_startup_and_run() {
  Sim s;
  s.begin();
  s.run(100);
  CHECK(s.ctl.state() == ST_INIT);
  CHECK(!s.last.motor_enable);
  CHECK(!s.last.sdc_ok);
  s.run(150);
  CHECK(s.ctl.state() == ST_RUN);
  CHECK(s.last.sdc_ok && s.last.motor_enable);
  CHECK(s.ctl.faults() == 0);
  s.pedal = 50;
  s.run(400);
  CHECK_NEAR(s.ctl.target(), 50.0f, 0.01);
  CHECK_NEAR(s.pos, 50.0f, 2.0);
  CHECK(s.ctl.state() == ST_RUN);
}

static void test_pid_step_response() {
  Sim s;
  s.begin();
  s.run(300);
  s.pedal = 60;
  float peak = 0;
  uint32_t settle = 0;
  for (uint32_t i = 0; i < 600; ++i) {
    s.run(1);
    if (s.pos > peak) peak = s.pos;
    if (settle == 0 && fabsf(s.pos - 60.0f) < 2.0f) settle = i;
  }
  CHECK(settle > 0 && settle < 200);   // within 2 % in < 200 ms
  CHECK(peak < 66.0f);                 // overshoot < 6 pp
  CHECK_NEAR(s.pos, 60.0f, 1.0);
  // closing below the limp position needs negative duty (feed-forward sign)
  s.pedal = 0;
  s.run(400);
  CHECK(s.pos < 2.0f);
  CHECK(s.last.duty < 0);
  PositionController pc;
  CHECK(pc.feedForward(50, 8) > 0);
  CHECK(pc.feedForward(0, 8) < 0);
  CHECK(pc.feedForward(8.1f, 8) == 0);
}

static void test_apps_implausibility() {
  Sim s;
  s.begin();
  s.run(300);
  s.pedal = 40;
  s.run(200);
  s.apps2_offset = 15;           // 15 pp disagreement
  s.run(100);
  CHECK(s.ctl.state() == ST_RUN);   // not yet: must persist > 100 ms
  s.run(5);
  CHECK(s.ctl.state() == ST_MOTOR_OFF);
  CHECK(s.ctl.faults() & F_APPS_DEV);
  CHECK(!s.last.motor_enable);
  CHECK(s.last.sdc_ok);          // only ETC power is cut
  s.run(300);
  CHECK(s.pos < 10.0f);          // spring closed the plate
  // 9 pp is plausible
  s.apps2_offset = 9;
  s.run(50);
  CHECK(!(s.ctl.faults() & F_APPS_DEV));
  CHECK(s.ctl.state() == ST_MOTOR_OFF);   // pedal still pressed: no recovery
  s.apps2_offset = 0;
  s.pedal = 0;
  s.run(900);
  CHECK(s.ctl.state() == ST_MOTOR_OFF);
  s.run(200);
  CHECK(s.ctl.state() == ST_RUN);
}

static void test_sensor_open_wire() {
  Sim s;
  s.begin();
  s.run(300);
  s.pedal = 30;
  s.run(100);
  s.apps1_override = 0.0f;       // open wire, 470k pull-down
  s.run(100);
  CHECK(s.ctl.state() == ST_RUN);
  s.run(5);
  CHECK(s.ctl.faults() & F_APPS1_RANGE);
  CHECK(s.ctl.state() == ST_MOTOR_OFF);
  // BSE open (pull-up -> 5 V)
  Sim b;
  b.begin();
  b.run(300);
  b.bse_v = 4.95f;
  b.run(105);
  CHECK(b.ctl.faults() & F_BSE_RANGE);
  CHECK(b.ctl.state() == ST_MOTOR_OFF);
}

static void test_tps_disagreement() {
  Sim s;
  s.begin();
  s.run(300);
  s.pedal = 20;
  s.run(200);
  s.tps2_offset = 12;
  s.run(110);
  CHECK(s.ctl.faults() & F_TPS_DEV);
  CHECK(s.ctl.state() == ST_MOTOR_OFF);
}

static void test_target_deviation_opens_sdc() {
  Sim s;
  s.begin();
  s.run(300);
  s.stuck = true;                // plate stuck at limp
  s.pedal = 60;
  s.run(480);
  CHECK(s.ctl.state() == ST_RUN);
  s.run(60);
  CHECK(s.ctl.state() == ST_SDC_OPEN);
  CHECK(s.ctl.faults() & F_TARGET_DEV);
  CHECK(!s.last.sdc_ok && !s.last.motor_enable);
  s.stuck = false;
  s.pedal = 0;
  s.run(3000);
  CHECK(s.ctl.state() == ST_SDC_OPEN);   // latched until power cycle
}

static void test_brake_apps_plausibility() {
  Sim s;
  s.begin();
  s.run(300);
  s.bse_v = 2.5f;                // braking
  s.pedal = 20;
  s.run(50);
  CHECK(s.ctl.state() == ST_RUN);   // below 25 %
  s.pedal = 30;
  s.run(2);
  CHECK(s.ctl.state() == ST_MOTOR_OFF);
  CHECK(s.ctl.faults() & F_BRAKE_APPS);
  s.bse_v = 0.5f;                // brake released, pedal still at 30 %: stays off
  s.run(500);
  CHECK(s.ctl.state() == ST_MOTOR_OFF);
  s.pedal = 3;
  s.run(1100);
  CHECK(s.ctl.state() == ST_RUN);
}

static void test_bspd_readback_latches() {
  Sim s;
  s.begin();
  s.run(300);
  s.bspd_ok = false;
  s.run(25);
  CHECK(s.ctl.state() == ST_BSPD);
  CHECK(!s.last.sdc_ok && !s.last.motor_enable);
  s.bspd_ok = true;
  s.run(2000);
  CHECK(s.ctl.state() == ST_BSPD);
}

// GCU streams GEAR_TORQUE_REQ every 10 ms during a shift (daq/spec/dbc_change_requests/gear.md)
struct Gcu {
  uint8_t counter = 0;
  void send(Sim& s, uint8_t kind, float blip, uint16_t remaining, uint8_t id) {
    s.ctl.shiftRequest(kind, blip, remaining, id, ++counter, s.t);
  }
  // stream for `ms` milliseconds (one frame per 10 ms), remaining budget counting down
  void stream(Sim& s, uint8_t kind, float blip, uint16_t budget, uint8_t id, uint32_t ms) {
    for (uint32_t i = 0; i < ms; ++i) {
      if (i % 10 == 0) send(s, kind, blip, budget > i ? (uint16_t)(budget - i) : 0, id);
      s.run(1);
    }
  }
};

static void test_shift_blip_and_cut() {
  Sim s;
  Gcu g;
  s.begin();
  s.run(300);
  s.pedal = 10;
  s.run(200);
  g.send(s, SHIFT_BLIP, 18.0f, 120, 1);
  s.run(1);
  CHECK(s.ctl.shiftActive() == SHIFT_BLIP);
  CHECK_NEAR(s.ctl.target(), 18.0f, 0.01);
  g.stream(s, SHIFT_BLIP, 18.0f, 119, 1, 100);
  CHECK(s.ctl.shiftActive() == SHIFT_BLIP);
  g.stream(s, SHIFT_BLIP, 18.0f, 19, 1, 25);
  CHECK(s.ctl.shiftActive() == SHIFT_NONE);           // budget used up
  CHECK_NEAR(s.ctl.target(), 10.0f, 0.01);
  // a huge budget is capped at BLIP_MAX_MS from the start of the blip, target at BLIP_MAX_PCT
  s.run(400);
  uint32_t t0 = s.t;
  g.send(s, SHIFT_BLIP, 90.0f, 510, 2);
  s.run(1);
  CHECK_NEAR(s.ctl.target(), BLIP_MAX_PCT, 0.01);
  uint32_t ended = 0;
  for (int i = 0; i < 400 && !ended; ++i) {
    if (i % 10 == 9) g.send(s, SHIFT_BLIP, 90.0f, 510, 2);
    s.run(1);
    if (s.ctl.shiftActive() == SHIFT_NONE) ended = s.t - t0;
  }
  CHECK(ended > 0 && ended <= BLIP_MAX_MS + 1);
  // a new blip within the minimum gap is ignored
  g.send(s, SHIFT_BLIP, 15.0f, 100, 3);
  s.run(1);
  CHECK(s.ctl.shiftActive() == SHIFT_NONE);
  // the GCU going silent drops the intervention after 30 ms
  s.run(400);
  g.send(s, SHIFT_BLIP, 15.0f, 200, 4);
  s.run(25);
  CHECK(s.ctl.shiftActive() == SHIFT_BLIP);
  s.run(10);
  CHECK(s.ctl.shiftActive() == SHIFT_NONE);
  // a repeated counter is ignored
  s.run(400);
  s.ctl.shiftRequest(SHIFT_BLIP, 15.0f, 100, 5, g.counter, s.t);
  s.run(1);
  CHECK(s.ctl.shiftActive() == SHIFT_NONE);
  // upshift cut closes the throttle while requested, and Request = none ends it at once
  s.pedal = 80;
  s.run(300);
  g.stream(s, SHIFT_CUT, 0, 0, 6, 60);
  CHECK(s.ctl.shiftActive() == SHIFT_CUT);
  CHECK_NEAR(s.ctl.target(), 0.0f, 0.01);
  g.send(s, SHIFT_NONE, 0, 0, 6);
  s.run(1);
  CHECK(s.ctl.shiftActive() == SHIFT_NONE);
  CHECK_NEAR(s.ctl.target(), 80.0f, 0.01);
  // a cut is capped even if the GCU keeps asking
  g.stream(s, SHIFT_CUT, 0, 0, 7, CUT_MAX_MS + 20);
  CHECK(s.ctl.shiftActive() == SHIFT_NONE);
  s.run(300);
  CHECK(s.ctl.state() == ST_RUN);   // transients did not trip the 500 ms target check
  // no interventions unless running
  Sim m;
  Gcu g2;
  m.begin();
  m.run(100);
  g2.send(m, SHIFT_BLIP, 15, 100, 1);
  m.run(1);
  CHECK(m.ctl.shiftActive() == SHIFT_NONE);
}

static void test_map_select() {
  Sim s;
  s.begin();
  s.run(300);
  s.pedal = 50;
  s.run(10);
  s.ctl.command(3, CAL_NONE, 0, s.t);
  s.run(10);
  CHECK(s.ctl.mapIndex() == 0);     // not while the pedal is pressed
  s.pedal = 0;
  s.run(10);
  CHECK(s.ctl.mapIndex() == 3);
  s.pedal = 100;
  s.run(10);
  CHECK_NEAR(s.ctl.target(), 70.0f, 0.01);
  s.ctl.command(15, CAL_NONE, 0, s.t);  // 15 = keep
  s.pedal = 0;
  s.run(10);
  CHECK(s.ctl.mapIndex() == 3);
}

static void test_calibration_flow() {
  Sim s;
  s.begin(false /* no valid calibration */);
  s.run(300);
  CHECK(s.ctl.state() == ST_MOTOR_OFF);
  CHECK(s.ctl.faults() & F_CAL_INVALID);
  // wrong key is ignored
  s.ctl.command(15, CAL_ENTER, 0x1234, s.t);
  s.run(2);
  CHECK(s.ctl.state() == ST_MOTOR_OFF);
  s.ctl.command(15, CAL_ENTER, CAL_KEY, s.t);
  s.run(2);
  CHECK(s.ctl.state() == ST_CAL);
  s.pedal = 0;
  s.ctl.command(15, CAL_PEDAL_RELEASED, CAL_KEY, s.t);
  s.run(2);
  CHECK(s.ctl.calStep() == CS_PEDAL_RELEASED_OK);
  s.pedal = 100;
  s.button = true;               // the CAL button does the next step
  s.run(20);
  s.button = false;
  s.run(20);
  CHECK(s.ctl.calStep() == CS_PEDAL_FULL_OK);
  s.pedal = 0;
  s.ctl.command(15, CAL_THROTTLE_SWEEP, CAL_KEY, s.t);
  s.run(3000);
  CHECK(s.ctl.calStep() == CS_SWEEP_OK);
  const Calibration& w = s.ctl.calibration();
  (void)w;
  s.ctl.command(15, CAL_SAVE, CAL_KEY, s.t);
  s.run(2);
  CHECK(s.ctl.calStep() == CS_SAVED);
  CHECK(s.ctl.calibrationDirty());
  const Calibration c = s.ctl.calibration();
  CHECK(c.valid);
  CHECK_NEAR(c.tps1_v0, s.cal.tps1_v0, 0.05);
  CHECK_NEAR(c.tps1_v100, s.cal.tps1_v100, 0.05);
  CHECK_NEAR(c.tps2_v0, s.cal.tps2_v0, 0.05);
  CHECK_NEAR(c.limp_pct, 8.0f, 1.0);
  CHECK(c.spring_return_ms > 0 && c.spring_return_ms <= SPRING_RETURN_MAX_MS);
  CHECK_NEAR(c.apps1_v100, s.cal.apps1_v100, 0.01);
  s.ctl.command(15, CAL_EXIT, CAL_KEY, s.t);
  s.run(400);
  CHECK(s.ctl.state() == ST_RUN);
  CHECK(!(s.ctl.faults() & F_CAL_INVALID));
}

static void test_calibration_rejects_slow_spring() {
  Sim s;
  s.begin(true, true /* CAL button held at power-up */);
  s.run(300);
  CHECK(s.ctl.state() == ST_CAL);
  s.ctl.command(15, CAL_PEDAL_RELEASED, CAL_KEY, s.t);
  s.run(2);
  s.pedal = 100;
  s.ctl.command(15, CAL_PEDAL_FULL, CAL_KEY, s.t);
  s.run(2);
  s.pedal = 0;
  s.ctl.command(15, CAL_THROTTLE_SWEEP, CAL_KEY, s.t);
  s.run(3 * CAL_PHASE_MS + 5);   // through rest/close/open
  s.stuck = true;                // spring broken: plate stays open
  s.run(1500);
  CHECK(s.ctl.calStep() == CS_ERROR);
  s.ctl.command(15, CAL_SAVE, CAL_KEY, s.t);
  s.run(2);
  CHECK(!s.ctl.calibrationDirty());
}

static void test_can_frames() {
  uint8_t d[8];
  can::TorqueReq tq = {SHIFT_BLIP, 1, 9, 17.5f, 150, 77};
  can::packTorqueReq(tq, d);
  CHECK(d[0] == (2 | (1 << 2) | (9 << 4)) && d[1] == 35 && d[2] == 75 && d[3] == 77);   // = gear_core pack()
  can::TorqueReq r;
  CHECK(can::unpackTorqueReq(d, 4, &r));
  CHECK(r.kind == SHIFT_BLIP && r.remaining_ms == 150 && r.counter == 77 && r.shift_id == 9 && r.ign_cut_hw == 1);
  CHECK_NEAR(r.blip_pct, 17.5f, 1e-6);
  CHECK(!can::unpackTorqueReq(d, 3, &r));
  can::EtcCmd ec = {2, CAL_SAVE, CAL_KEY, 5};
  can::packEtcCmd(ec, d);
  CHECK(d[0] == (2 | (CAL_SAVE << 4)) && d[1] == 0x1B && d[2] == 0xCA && d[3] == 5);
  can::EtcCmd er;
  CHECK(can::unpackEtcCmd(d, 4, &er));
  CHECK(er.map_select == 2 && er.cal_cmd == CAL_SAVE && er.key == CAL_KEY);
  Sim s;
  s.begin();
  s.pedal = 40;
  s.run(400);
  can::packStatus(s.ctl, 9, d);
  CHECK((d[0] & 0x03) == 0);           // no intervention
  CHECK((d[0] & 0x34) == 0x34);        // BSPD ok, motor enabled, SDC closed (gear controller reads bits 0-2)
  CHECK_NEAR(d[1] * 0.5f, s.ctl.position(), 0.5);
  CHECK(d[2] == 80);                   // target 40 % / 0.5
  CHECK(d[3] == 9);                    // counter at byte 3, as in gear.md
  CHECK(d[4] == 80);                   // pedal
  CHECK((d[5] & 0x0F) == ST_RUN);
  CHECK(d[6] == 0 && d[7] == 0);       // no faults
  Inputs in = s.inputs();
  can::packSensors(in, -0.42f, 1, d);
  di_mora_p2_can1_etc_sensors_t sn;
  CHECK(di_mora_p2_can1_etc_sensors_unpack(&sn, d, 8) == 0);
  CHECK_NEAR(sn.apps1_voltage * 0.002f, in.apps1_v, 0.002);
  CHECK((int8_t)d[6] == -42 && sn.motor_duty == -42 && sn.counter == 1);
  can::packSensors(in, 1.7f, 2, d);    // duty saturates at +100 %
  CHECK((int8_t)d[6] == 100);
  can::packDiag(in, CS_SAVED, 3, d);
  di_mora_p2_can1_etc_diag_t dg;
  CHECK(di_mora_p2_can1_etc_diag_unpack(&dg, d, 8) == 0);
  CHECK_NEAR(dg.battery_voltage * 0.1f, 13.5f, 0.05);
  CHECK(dg.cal_step == CS_SAVED && dg.counter == 3);
  in.battery_v = 30.0f;                // 8 bit x 0.1 V: saturates at 25.5 V instead of wrapping
  can::packDiag(in, CS_SAVED, 3, d);
  CHECK(d[5] == 255);
  tq.blip_pct = 150.0f;                // BlipTarget saturates at 100 %
  can::packTorqueReq(tq, d);
  CHECK(d[1] == 200);
}

int main() {
  struct { const char* name; void (*fn)(); } tests[] = {
      {"maps_and_scaling", test_maps_and_scaling},
      {"persist", test_persist},
      {"cal_blob", test_cal_blob},
      {"startup_and_run", test_startup_and_run},
      {"pid_step_response", test_pid_step_response},
      {"apps_implausibility", test_apps_implausibility},
      {"sensor_open_wire", test_sensor_open_wire},
      {"tps_disagreement", test_tps_disagreement},
      {"target_deviation_opens_sdc", test_target_deviation_opens_sdc},
      {"brake_apps_plausibility", test_brake_apps_plausibility},
      {"bspd_readback_latches", test_bspd_readback_latches},
      {"shift_blip_and_cut", test_shift_blip_and_cut},
      {"map_select", test_map_select},
      {"calibration_flow", test_calibration_flow},
      {"calibration_rejects_slow_spring", test_calibration_rejects_slow_spring},
      {"can_frames", test_can_frames},
  };
  for (auto& t : tests) {
    const int before = g_fail;
    t.fn();
    printf("%-34s %s\n", t.name, g_fail == before ? "ok" : "FAILED");
  }
  printf("%d checks, %d failed\n", g_checks, g_fail);
  return g_fail ? 1 : 0;
}
