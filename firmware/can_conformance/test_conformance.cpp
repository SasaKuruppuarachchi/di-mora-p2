// CAN1 conformance test: the ETC, gear-controller and clutch-controller app-level frame structs against the cantools-generated
// code from daq/spec/can_dbc (the single source of truth). 2026 reconstruction.
//
// Both firmwares pack/unpack with the generated di_mora_p2_can1_* functions; what is still firmware code is
// the mapping between their app structs (physical units, own field names) and the raw DBC signals. For every
// such message this test round-trips that mapping:
//   * random frame -> generated unpack (raw) and app unpack (physical) -> physical == raw * factor + offset;
//   * app pack of those values -> the identical frame;
//   * app pack of random / out-of-range physical values -> generated unpack -> rounded, saturated raw.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include <random>

extern "C" {
#include "di_mora_p2_can1.h"
}
#include "can_proposed.h"  // gear-controller
#include "ccu_can.h"       // clutch-controller (2026 addition)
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

static int clampRaw(float v, float f, float off, int maxraw) {
  const float r = (v - off) / f + 0.5f;
  return r <= 0.0f ? 0 : r >= (float)maxraw ? maxraw : (int)r;
}

static int clampRawC(float v, float f, float off, int maxraw) { return clampRaw(v, f, off, maxraw); }

static void gcu_diag_physical() {
  // gear pack from physical values, including out-of-range ones -> generated unpack: rounded and saturated
  // (e.g. the 48 V rail clamps at 63.75 V instead of wrapping).
  std::uniform_real_distribution<float> cur(-2.0f, 30.0f), tc(-60.0f, 230.0f), v(-5.0f, 80.0f);
  for (int k = 0; k < 2000; ++k) {
    gear::proposed::GcuDiag h;
    h.i_up_a = cur(rng); h.i_dn_a = cur(rng); h.t_up_c = tc(rng); h.t_dn_c = tc(rng); h.v48 = v(rng);
    h.last_shift_ms = (uint16_t)(rng() % 700); h.last_reject = (uint8_t)(rng() % 12);
    h.coils_disabled = (uint8_t)(rng() & 0xF); h.counter = (uint8_t)(rng() & 0xFF);
    uint8_t d[8];
    gear::proposed::pack(h, d);
    di_mora_p2_can1_gcu_diag_t g;
    CHECK(di_mora_p2_can1_gcu_diag_unpack(&g, d, 8) == 0);
    CHECK(g.coil_current_up == clampRaw(h.i_up_a, 0.1f, 0, 255) && g.coil_current_dn == clampRaw(h.i_dn_a, 0.1f, 0, 255));
    CHECK(g.coil_temp_up == clampRaw(h.t_up_c, 1, -40, 255) && g.coil_temp_dn == clampRaw(h.t_dn_c, 1, -40, 255));
    CHECK(g.supply_voltage48 == clampRaw(h.v48, 0.25f, 0, 255));
    CHECK(g.last_shift_time == clampRaw((float)h.last_shift_ms, 2, 0, 255));
    CHECK(g.last_reject == h.last_reject && g.coils_disabled == h.coils_disabled && g.counter == h.counter);
  }
  gear::proposed::GcuDiag h = {0, 0, 0, 0, 70.0f, 0, 0, 0, 0};
  uint8_t d[8];
  gear::proposed::pack(h, d);
  CHECK(d[4] == 255);  // 63.75 V
}

static void torque_req_physical() {
  // Both ends of GEAR_TORQUE_REQ: GCU pack -> ETC unpack, and ETC pack saturation (BlipTarget <= 100 %).
  std::uniform_real_distribution<float> pct(-10.0f, 130.0f);
  for (int k = 0; k < 2000; ++k) {
    gear::proposed::GearTorqueReq q;
    q.request = (uint8_t)(rng() % 3); q.ign_cut_hw = (uint8_t)(rng() & 1); q.shift_id = (uint8_t)(rng() & 0xF);
    q.blip_target_pct = pct(rng); q.blip_ms = (uint8_t)(rng() & 0xFF); q.counter = (uint8_t)(rng() & 0xFF);
    uint8_t d[8] = {0};
    gear::proposed::pack(q, d);
    etc::can::TorqueReq t;
    CHECK(etc::can::unpackTorqueReq(d, 4, &t));
    CHECK(t.kind == q.request && t.ign_cut_hw == q.ign_cut_hw && t.shift_id == q.shift_id && t.counter == q.counter);
    CHECK(t.remaining_ms == q.blip_ms * 2u && r8(t.blip_pct, 0.5f) == clampRaw(q.blip_target_pct, 0.5f, 0, 255));
    etc::can::TorqueReq e = t;
    e.blip_pct = q.blip_target_pct;
    uint8_t f[8];
    etc::can::packTorqueReq(e, f);
    di_mora_p2_can1_gear_torque_req_t g;
    CHECK(di_mora_p2_can1_gear_torque_req_unpack(&g, f, 4) == 0);
    CHECK(g.blip_target == clampRaw(q.blip_target_pct, 0.5f, 0, 200) && g.blip_duration == q.blip_ms);
  }
}

// ---------------------------------------------------------------- clutch control unit (0x0A5-0x0A8)
static void ccu_status() {
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8];
    randFrame(d, 8);
    d[0] = (uint8_t)(d[0] % 201); d[1] = (uint8_t)(d[1] % 201); d[7] = (uint8_t)(d[7] % 201);  // 0..100 %
    di_mora_p2_can1_ccu_status_t g;
    CHECK(di_mora_p2_can1_ccu_status_unpack(&g, d, 8) == 0);
    clutch::can::CcuStatus h;
    clutch::can::unpack(h, d);
    CHECK(r8(h.position_pct, 0.5f) == g.clutch_position && r8(h.target_pct, 0.5f) == g.clutch_target);
    CHECK(h.state == g.state && h.source == g.source && h.faults == g.fault_flags && h.counter == g.counter);
    const float ci = h.current_a * 5.0f;  // 0.2 A/bit
    CHECK((int)(ci + (ci >= 0 ? 0.5f : -0.5f)) == g.motor_current && r8(h.bite_pct, 0.5f) == g.bite_point);
    uint8_t e[8];
    clutch::can::pack(h, e);
    CHECK(memcmp(d, e, 8) == 0);
  }
  // physical, out of range: percent saturates at 100 %, current at +25.4/-25.6 A (ACS724 range +-30 A)
  std::uniform_real_distribution<float> pct(-20.0f, 140.0f), ia(-40.0f, 40.0f);
  for (int k = 0; k < 2000; ++k) {
    clutch::can::CcuStatus h{pct(rng), pct(rng), (uint8_t)(rng() % 9), (uint8_t)(rng() % 7), ia(rng),
                             (uint16_t)(rng() & 0x3FFF), (uint8_t)(rng() & 0xFF), pct(rng)};
    uint8_t d[8];
    clutch::can::pack(h, d);
    di_mora_p2_can1_ccu_status_t g;
    CHECK(di_mora_p2_can1_ccu_status_unpack(&g, d, 8) == 0);
    CHECK(g.clutch_position == clampRawC(h.position_pct, 0.5f, 0, 200) && g.clutch_target == clampRawC(h.target_pct, 0.5f, 0, 200));
    CHECK(g.bite_point == clampRawC(h.bite_pct, 0.5f, 0, 200));
    const float ci = h.current_a * 5.0f;
    const int raw = ci >= 127.0f ? 127 : ci <= -128.0f ? -128 : (int)(ci + (ci >= 0 ? 0.5f : -0.5f));
    CHECK(g.motor_current == raw && g.state == h.state && g.source == h.source && g.fault_flags == h.faults);
  }
}

static void ccu_diag() {
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8];
    randFrame(d, 8);
    di_mora_p2_can1_ccu_diag_t g;
    CHECK(di_mora_p2_can1_ccu_diag_unpack(&g, d, 8) == 0);
    clutch::can::CcuDiag h;
    clutch::can::unpack(h, d);
    CHECK(r8(h.v_pos, 0.002f) == g.position_voltage && r8(h.v_pad, 0.002f) == g.paddle_voltage);
    CHECK(r8(h.v_sens, 0.025f) == g.sensor_supply && r8(h.v_bridge, 0.1f) == g.bridge_supply);
    CHECK((int)h.duty_pct == g.motor_duty && r8(h.t_bridge_c, 1, -40) == g.bridge_temp && h.counter == g.counter);
    uint8_t e[8];
    clutch::can::pack(h, e);
    CHECK(memcmp(d, e, 8) == 0);
  }
  {
    clutch::can::CcuDiag n{2.0f, 2.0f, 5.0f, 13.7f, 10.0f, 60.0f, 0};
    uint8_t dn[8];
    clutch::can::pack(n, dn);
    di_mora_p2_can1_ccu_diag_t gn;
    CHECK(di_mora_p2_can1_ccu_diag_unpack(&gn, dn, 8) == 0);
    CHECK(gn.bridge_supply == 137);
    CHECK(di_mora_p2_can1_ccu_diag_bridge_supply_decode(gn.bridge_supply) > 13.69f &&
          di_mora_p2_can1_ccu_diag_bridge_supply_decode(gn.bridge_supply) < 13.71f);
  }
  clutch::can::CcuDiag h{9.0f, -1.0f, 5.0f, 30.0f, 150.0f, 300.0f, 0};  // 30 V bridge supply clamps at 25.5 V
  uint8_t d[8];
  clutch::can::pack(h, d);
  di_mora_p2_can1_ccu_diag_t g;
  CHECK(di_mora_p2_can1_ccu_diag_unpack(&g, d, 8) == 0);
  CHECK(g.position_voltage == 4095 && g.paddle_voltage == 0 && g.bridge_supply == 255 && g.motor_duty == 127 &&
        g.bridge_temp == 255);
}

static void clutch_req() {
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8] = {0};
    randFrame(d, 4);
    d[0] &= ~0x0C;                     // bits 2-3 unused
    d[2] = 0;                          // byte 2 unused
    if ((d[0] & 3) == 3) d[0] &= ~1;   // Request 0..2
    di_mora_p2_can1_clutch_req_t g;
    CHECK(di_mora_p2_can1_clutch_req_unpack(&g, d, 4) == 0);
    clutch::can::ClutchReq h;
    CHECK(clutch::can::unpack(h, d, 4));
    CHECK(h.request == g.request && h.request_id == g.request_id && h.hold_ms == g.hold_time * 2u && h.counter == g.counter);
    uint8_t e[8] = {0};
    clutch::can::pack(h, e);
    CHECK(memcmp(d, e, 4) == 0);
  }
}

static void ccu_cmd() {
  for (int k = 0; k < 2000; ++k) {
    uint8_t d[8] = {0};
    randFrame(d, 5);
    d[0] = (uint8_t)((d[0] & 0x07) | ((d[0] >> 4) % 3) << 4);  // CalCommand 0..7, LaunchMode 0..2, bits 6-7 unused
    d[1] = (uint8_t)(d[1] % 201);
    di_mora_p2_can1_ccu_cmd_t g;
    CHECK(di_mora_p2_can1_ccu_cmd_unpack(&g, d, 5) == 0);
    clutch::can::CcuCmd h;
    CHECK(clutch::can::unpack(h, d, 5));
    CHECK(h.cal_command == g.cal_command && h.launch_mode == g.launch_mode && r8(h.bite_pct, 0.5f) == g.bite_point);
    CHECK(h.cal_key == g.cal_key && h.counter == g.counter);
    uint8_t e[8] = {0};
    clutch::can::pack(h, e);
    CHECK(memcmp(d, e, 5) == 0);
  }
}

static void sizes() {
  // the GCU parses the first bytes of ETC_STATUS; the IDs/DLCs/periods themselves come from the generated header
  CHECK(gear::proposed::ETC_STATUS_DLC <= DI_MORA_P2_CAN1_ETC_STATUS_LENGTH);
  CHECK(DI_MORA_P2_CAN1_GEAR_TORQUE_REQ_LENGTH <= 8 && DI_MORA_P2_CAN1_ETC_CMD_LENGTH <= 8);
  CHECK(clutch::can::CCU_STATUS_DLC == 8 && clutch::can::CCU_DIAG_DLC == 8 && clutch::can::CLUTCH_REQ_DLC == 4 &&
        clutch::can::CCU_CMD_DLC == 5);
}

int main() {
  sizes();
  gear_torque_req();
  torque_req_physical();
  gcu_diag_physical();
  gcu_diag();
  engine_fast();
  etc_status_first4();
  etc_cmd();
  etc_sensors_diag();
  ccu_status();
  ccu_diag();
  clutch_req();
  ccu_cmd();
  printf("%d checks, %d failed\n", g_checks, g_fail);
  return g_fail ? 1 : 0;
}
