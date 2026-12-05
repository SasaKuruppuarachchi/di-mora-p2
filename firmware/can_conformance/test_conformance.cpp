// CAN1 conformance test: the hand-written frame codecs in the ETC and gear-controller firmware against the
// cantools-generated code from daq/spec/can_dbc (the single source of truth). 2026 reconstruction.
//
// For every message the firmware handles by hand:
//   * random frame -> generated unpack and hand unpack -> same raw fields;
//   * hand pack of those values -> generated unpack -> same raw fields.
// The dashboard and the gear controller's GEAR_STATUS already use the generated code directly.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include <random>

extern "C" {
#include "di_mora_p2_can1.h"
}
#include "can_proposed.h"  // gear-controller
#include "etc_can.h"       // ETC

static int g_fail = 0, g_checks = 0;
#define CHECK(c)                                                              \
  do {                                                                        \
    ++g_checks;                                                               \
    if (!(c)) {                                                               \
      ++g_fail;                                                               \
      if (g_fail < 20) fprintf(stderr, "%s:%d CHECK(%s) failed\n", __FILE__, __LINE__, #c); \
    }                                                                         \
  } while (0)

static std::mt19937 rng(20181205);
static void randFrame(uint8_t* d, size_t n) {
  for (size_t i = 0; i < n; ++i) d[i] = (uint8_t)(rng() & 0xFF);
}
static int r8(float v, float f, float off = 0.0f) { return (int)((v - off) / f + 0.5f); }

static void gear_torque_req() {
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8] = {0};
    randFrame(d, 4);
    d[0] &= ~0x08;                       // bit 3 is unused
    if ((d[0] & 3) == 3) d[0] &= ~1;     // Request range 0..2
    if (d[1] > 200) d[1] = (uint8_t)(d[1] - 56);  // BlipTarget 0..100 % (the ETC clamps above)
    di_mora_p2_can1_gear_torque_req_t g;
    CHECK(di_mora_p2_can1_gear_torque_req_unpack(&g, d, 4) == 0);
    // gear-controller codec
    gear::proposed::GearTorqueReq h;
    gear::proposed::unpack(h, d);
    CHECK(h.request == g.request && h.ign_cut_hw == g.ign_cut_hw && h.shift_id == g.shift_id);
    CHECK(r8(h.blip_target_pct, 0.5f) == g.blip_target && h.blip_ms == g.blip_duration && h.counter == g.counter);
    uint8_t e[8] = {0};
    gear::proposed::pack(h, e);
    CHECK(memcmp(d, e, 4) == 0);
    // ETC codec
    etc::can::TorqueReq t;
    CHECK(etc::can::unpackTorqueReq(d, 4, &t));
    CHECK(t.kind == g.request && t.ign_cut_hw == g.ign_cut_hw && t.shift_id == g.shift_id && t.counter == g.counter);
    CHECK(r8(t.blip_pct, 0.5f) == g.blip_target && t.remaining_ms == g.blip_duration * 2u);
    uint8_t f[8];
    etc::can::packTorqueReq(t, f);
    CHECK(memcmp(d, f, 4) == 0);
  }
}

static void gcu_diag() {
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8];
    randFrame(d, 8);
    d[6] = (uint8_t)((d[6] & 0xF0) | ((d[6] & 0x0F) % 12));  // LastReject 0..11
    d[5] &= 0xFF;
    di_mora_p2_can1_gcu_diag_t g;
    CHECK(di_mora_p2_can1_gcu_diag_unpack(&g, d, 8) == 0);
    gear::proposed::GcuDiag h;
    gear::proposed::unpack(h, d);
    CHECK(r8(h.i_up_a, 0.1f) == g.coil_current_up && r8(h.i_dn_a, 0.1f) == g.coil_current_dn);
    CHECK(r8(h.t_up_c, 1, -40) == g.coil_temp_up && r8(h.t_dn_c, 1, -40) == g.coil_temp_dn);
    CHECK(r8(h.v48, 0.25f) == g.supply_voltage48 && h.last_shift_ms == g.last_shift_time * 2u);
    CHECK(h.last_reject == g.last_reject && h.coils_disabled == g.coils_disabled && h.counter == g.counter);
    uint8_t e[8];
    gear::proposed::pack(h, e);
    CHECK(memcmp(d, e, 8) == 0);
  }
}

static void engine_fast() {
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8];
    randFrame(d, 4);
    if (d[2] > 200) d[2] = (uint8_t)(d[2] - 56);  // 0..100 %
    di_mora_p2_can1_engine_fast_t g;
    CHECK(di_mora_p2_can1_engine_fast_unpack(&g, d, 4) == 0);
    gear::proposed::EngineFast h;
    gear::proposed::unpack(h, d);
    CHECK(h.rpm == g.engine_speed && r8(h.throttle_pct, 0.5f) == g.throttle_position && h.counter == g.counter);
    uint8_t e[8];
    gear::proposed::pack(h, e);
    CHECK(memcmp(d, e, 4) == 0);
  }
}

static void etc_status_first4() {
  // The GCU parses bytes 0-3 of the 8-byte ETC_STATUS.
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8];
    randFrame(d, 8);
    di_mora_p2_can1_etc_status_t g;
    CHECK(di_mora_p2_can1_etc_status_unpack(&g, d, 8) == 0);
    gear::proposed::EtcStatus h;
    gear::proposed::unpack(h, d);
    CHECK(h.intervention == g.torque_intervention && h.bspd_ok == g.bspd_ok);
    CHECK(r8(h.throttle_pct, 0.5f) == g.throttle_actual && h.counter == g.counter);
  }
}

static void etc_cmd() {
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8] = {0};
    randFrame(d, 4);
    di_mora_p2_can1_etc_cmd_t g;
    CHECK(di_mora_p2_can1_etc_cmd_unpack(&g, d, 4) == 0);
    etc::can::EtcCmd h;
    CHECK(etc::can::unpackEtcCmd(d, 4, &h));
    CHECK(h.map_select == g.map_select && h.cal_cmd == g.cal_command && h.key == g.cal_key && h.counter == g.counter);
    uint8_t e[8];
    etc::can::packEtcCmd(h, e);
    CHECK(memcmp(d, e, 4) == 0);
  }
}

static void etc_sensors_diag() {
  // packSensors / packDiag take physical values; decode with the generated code and compare.
  std::uniform_real_distribution<float> v5(0.0f, 5.0f), vb(8.0f, 16.0f), ia(-8.0f, 8.0f), du(-1.0f, 1.0f);
  for (int k = 0; k < 2000; ++k) {
    etc::Inputs in;
    memset(&in, 0, sizeof in);
    in.apps1_v = v5(rng); in.apps2_v = v5(rng); in.tps1_v = v5(rng); in.tps2_v = v5(rng); in.bse_v = v5(rng);
    in.supply_a_v = v5(rng); in.supply_b_v = v5(rng); in.battery_v = vb(rng); in.motor_current_a = ia(rng);
    const float duty = du(rng);
    const uint8_t cnt = (uint8_t)(rng() & 0xFF), step = (uint8_t)(rng() % 9);
    uint8_t d[8];
    etc::can::packSensors(in, duty, cnt, d);
    di_mora_p2_can1_etc_sensors_t s;
    CHECK(di_mora_p2_can1_etc_sensors_unpack(&s, d, 8) == 0);
    CHECK(s.apps1_voltage == r8(in.apps1_v, 0.002f) && s.apps2_voltage == r8(in.apps2_v, 0.002f));
    CHECK(s.tps1_voltage == r8(in.tps1_v, 0.002f) && s.tps2_voltage == r8(in.tps2_v, 0.002f));
    const int dp = (int)(duty * 100.0f + (duty >= 0 ? 0.5f : -0.5f));
    CHECK(s.motor_duty == dp && s.counter == cnt);
    etc::can::packDiag(in, step, cnt, d);
    di_mora_p2_can1_etc_diag_t g;
    CHECK(di_mora_p2_can1_etc_diag_unpack(&g, d, 8) == 0);
    const float ma = in.motor_current_a < 0 ? -in.motor_current_a : in.motor_current_a;
    CHECK(g.bse_voltage == r8(in.bse_v, 0.002f) && g.motor_current == r8(ma, 0.01f));
    CHECK(g.supply_a == r8(in.supply_a_v, 0.025f) && g.supply_b == r8(in.supply_b_v, 0.025f));
    CHECK(g.battery_voltage == r8(in.battery_v, 0.1f) && g.cal_step == step && g.counter == cnt);
  }
}

static void ids() {
  CHECK(gear::proposed::GEAR_TORQUE_REQ_ID == DI_MORA_P2_CAN1_GEAR_TORQUE_REQ_FRAME_ID);
  CHECK(gear::proposed::GCU_DIAG_ID == DI_MORA_P2_CAN1_GCU_DIAG_FRAME_ID);
  CHECK(gear::proposed::ENGINE_FAST_ID == DI_MORA_P2_CAN1_ENGINE_FAST_FRAME_ID);
  CHECK(gear::proposed::ETC_STATUS_ID == DI_MORA_P2_CAN1_ETC_STATUS_FRAME_ID);
  CHECK(gear::proposed::GEAR_TORQUE_REQ_DLC == DI_MORA_P2_CAN1_GEAR_TORQUE_REQ_LENGTH);
  CHECK(gear::proposed::GCU_DIAG_DLC == DI_MORA_P2_CAN1_GCU_DIAG_LENGTH);
  CHECK(gear::proposed::ENGINE_FAST_DLC == DI_MORA_P2_CAN1_ENGINE_FAST_LENGTH);
  CHECK(etc::can::ID_GEAR_TORQUE_REQ == DI_MORA_P2_CAN1_GEAR_TORQUE_REQ_FRAME_ID);
  CHECK(etc::can::ID_ETC_STATUS == DI_MORA_P2_CAN1_ETC_STATUS_FRAME_ID);
  CHECK(etc::can::ID_ETC_SENSORS == DI_MORA_P2_CAN1_ETC_SENSORS_FRAME_ID);
  CHECK(etc::can::ID_ETC_DIAG == DI_MORA_P2_CAN1_ETC_DIAG_FRAME_ID);
  CHECK(etc::can::ID_ETC_CMD == DI_MORA_P2_CAN1_ETC_CMD_FRAME_ID);
  CHECK(etc::can::PERIOD_STATUS_MS == DI_MORA_P2_CAN1_ETC_STATUS_CYCLE_TIME_MS);
  CHECK(etc::can::PERIOD_SENSORS_MS == DI_MORA_P2_CAN1_ETC_SENSORS_CYCLE_TIME_MS);
  CHECK(etc::can::PERIOD_DIAG_MS == DI_MORA_P2_CAN1_ETC_DIAG_CYCLE_TIME_MS);
}

int main() {
  ids();
  gear_torque_req();
  gcu_diag();
  engine_fast();
  etc_status_first4();
  etc_cmd();
  etc_sensors_diag();
  printf("%d checks, %d failed\n", g_checks, g_fail);
  return g_fail ? 1 : 0;
}
