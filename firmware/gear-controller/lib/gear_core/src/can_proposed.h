// =====================================================================================
//  CAN1 frames first proposed in daq/spec/dbc_change_requests/gear.md, now in daq/spec/can_dbc.
//  App-level structs packed/unpacked with the cantools-generated dimora_can code
//  (daq/firmware/lib/dimora_can); firmware/can_conformance (CI) round-trips the struct <-> signal mapping.
// =====================================================================================
#pragma once
#include <stdint.h>
#include <string.h>

#include "di_mora_p2_can1.h"

namespace gear {
namespace proposed {

constexpr uint32_t GEAR_TORQUE_REQ_ID = DI_MORA_P2_CAN1_GEAR_TORQUE_REQ_FRAME_ID;  // 0x0A2 GCU -> ETC, MCB  100 Hz in a shift, 10 Hz idle
constexpr uint32_t GCU_DIAG_ID = DI_MORA_P2_CAN1_GCU_DIAG_FRAME_ID;              // 0x0A3 GCU -> MCB  10 Hz
constexpr uint32_t ENGINE_FAST_ID = DI_MORA_P2_CAN1_ENGINE_FAST_FRAME_ID;        // 0x0A4 MCB -> GCU, DASH  100 Hz (Haltech 0x360 forward)
constexpr uint32_t ETC_STATUS_ID = DI_MORA_P2_CAN1_ETC_STATUS_FRAME_ID;          // 0x0B0 ETC -> GCU, MCB  50 Hz

struct GearTorqueReq {
  uint8_t request;        // [0|2]  0 none, 1 cut, 2 blip
  uint8_t ign_cut_hw;     // [2|1]  hard-wired ignition-cut output active
  uint8_t shift_id;       // [4|4]  rolling id of the current shift
  float blip_target_pct;  // [8|8]  x0.5 %
  uint8_t blip_ms;        // [16|8] x2 ms remaining blip budget (0..510 ms)
  uint8_t counter;        // [24|8]
};
constexpr uint8_t GEAR_TORQUE_REQ_DLC = DI_MORA_P2_CAN1_GEAR_TORQUE_REQ_LENGTH;  // 4

struct GcuDiag {
  float i_up_a, i_dn_a;     // [0|8] [8|8] x0.1 A
  float t_up_c, t_dn_c;     // [16|8] [24|8] offset -40 C, 1 C
  float v48;                // [32|8] x0.25 V (0..63.75 V)
  uint16_t last_shift_ms;   // [40|8] x2 ms (0..510)
  uint8_t last_reject;      // [48|4] Reject enum
  uint8_t coils_disabled;   // [52|4] bit per coil
  uint8_t counter;          // [56|8]
};
constexpr uint8_t GCU_DIAG_DLC = DI_MORA_P2_CAN1_GCU_DIAG_LENGTH;  // 8

struct EngineFast {
  uint16_t rpm;           // [0|16] 1 rpm
  float throttle_pct;     // [16|8] x0.5 %
  uint8_t counter;        // [24|8]
};
constexpr uint8_t ENGINE_FAST_DLC = DI_MORA_P2_CAN1_ENGINE_FAST_LENGTH;  // 4

struct EtcStatus {
  uint8_t intervention;   // [0|2] torque request currently applied (0 none, 1 cut, 2 blip)
  uint8_t bspd_ok;        // [2|1]
  float throttle_pct;     // [8|8] x0.5 % actual (TPS)
  uint8_t counter;        // [24|8]
};
constexpr uint8_t ETC_STATUS_DLC = 4;  // bytes the GCU parses (the frame is DI_MORA_P2_CAN1_ETC_STATUS_LENGTH = 8)

inline uint8_t u8_scale(float v, float factor, float offset = 0.0f) {
  const float raw = (v - offset) / factor + 0.5f;
  if (raw <= 0.0f) return 0;
  if (raw >= 255.0f) return 255;
  return (uint8_t)raw;
}

// The bit layout is the cantools-generated dimora_can code (di_mora_p2_can1_*_pack/unpack); these wrappers
// only map the app structs to raw signals (physical -> raw rounds and saturates via u8_scale, e.g. the
// 48 V supply clamps at 63.75 V). unpack() expects at least the frame's DLC bytes (callers check m.len).

inline void pack(const GearTorqueReq& m, uint8_t* d) {
  di_mora_p2_can1_gear_torque_req_t r;
  r.request = m.request;
  r.ign_cut_hw = m.ign_cut_hw;
  r.shift_id = m.shift_id;
  r.blip_target = u8_scale(m.blip_target_pct, 0.5f);
  r.blip_duration = m.blip_ms;
  r.counter = m.counter;
  di_mora_p2_can1_gear_torque_req_pack(d, &r, GEAR_TORQUE_REQ_DLC);
}
inline void unpack(GearTorqueReq& m, const uint8_t* d) {
  di_mora_p2_can1_gear_torque_req_t r;
  di_mora_p2_can1_gear_torque_req_unpack(&r, d, GEAR_TORQUE_REQ_DLC);
  m.request = r.request;
  m.ign_cut_hw = r.ign_cut_hw;
  m.shift_id = r.shift_id;
  m.blip_target_pct = r.blip_target * 0.5f;
  m.blip_ms = r.blip_duration;
  m.counter = r.counter;
}

inline void pack(const GcuDiag& m, uint8_t* d) {
  di_mora_p2_can1_gcu_diag_t r;
  r.coil_current_up = u8_scale(m.i_up_a, 0.1f);
  r.coil_current_dn = u8_scale(m.i_dn_a, 0.1f);
  r.coil_temp_up = u8_scale(m.t_up_c, 1.0f, -40.0f);
  r.coil_temp_dn = u8_scale(m.t_dn_c, 1.0f, -40.0f);
  r.supply_voltage48 = u8_scale(m.v48, 0.25f);  // 0..63.75 V, saturating
  r.last_shift_time = u8_scale((float)m.last_shift_ms, 2.0f);
  r.last_reject = m.last_reject;
  r.coils_disabled = m.coils_disabled;
  r.counter = m.counter;
  di_mora_p2_can1_gcu_diag_pack(d, &r, GCU_DIAG_DLC);
}
inline void unpack(GcuDiag& m, const uint8_t* d) {
  di_mora_p2_can1_gcu_diag_t r;
  di_mora_p2_can1_gcu_diag_unpack(&r, d, GCU_DIAG_DLC);
  m.i_up_a = r.coil_current_up * 0.1f;
  m.i_dn_a = r.coil_current_dn * 0.1f;
  m.t_up_c = r.coil_temp_up - 40.0f;
  m.t_dn_c = r.coil_temp_dn - 40.0f;
  m.v48 = r.supply_voltage48 * 0.25f;
  m.last_shift_ms = (uint16_t)(r.last_shift_time * 2u);
  m.last_reject = r.last_reject;
  m.coils_disabled = r.coils_disabled;
  m.counter = r.counter;
}

inline void pack(const EngineFast& m, uint8_t* d) {
  di_mora_p2_can1_engine_fast_t r;
  r.engine_speed = m.rpm;
  r.throttle_position = u8_scale(m.throttle_pct, 0.5f);
  r.counter = m.counter;
  di_mora_p2_can1_engine_fast_pack(d, &r, ENGINE_FAST_DLC);
}
inline void unpack(EngineFast& m, const uint8_t* d) {
  di_mora_p2_can1_engine_fast_t r;
  di_mora_p2_can1_engine_fast_unpack(&r, d, ENGINE_FAST_DLC);
  m.rpm = r.engine_speed;
  m.throttle_pct = r.throttle_position * 0.5f;
  m.counter = r.counter;
}

// ETC_STATUS is 8 bytes; the GCU only uses bytes 0-3 (ETC_STATUS_DLC), so it accepts a 4-byte frame:
// those bytes are copied into a zero-padded 8-byte buffer for the generated code.
inline void pack(const EtcStatus& m, uint8_t* d) {  // writes bytes 0-3 only
  di_mora_p2_can1_etc_status_t r;
  di_mora_p2_can1_etc_status_init(&r);
  r.torque_intervention = m.intervention;
  r.bspd_ok = m.bspd_ok;
  r.throttle_actual = u8_scale(m.throttle_pct, 0.5f);
  r.counter = m.counter;
  uint8_t f[DI_MORA_P2_CAN1_ETC_STATUS_LENGTH];
  di_mora_p2_can1_etc_status_pack(f, &r, sizeof f);
  memcpy(d, f, ETC_STATUS_DLC);
}
inline void unpack(EtcStatus& m, const uint8_t* d) {
  uint8_t f[DI_MORA_P2_CAN1_ETC_STATUS_LENGTH] = {0};
  memcpy(f, d, ETC_STATUS_DLC);
  di_mora_p2_can1_etc_status_t r;
  di_mora_p2_can1_etc_status_unpack(&r, f, sizeof f);
  m.intervention = r.torque_intervention;
  m.bspd_ok = r.bspd_ok;
  m.throttle_pct = r.throttle_actual * 0.5f;
  m.counter = r.counter;
}

}  // namespace proposed
}  // namespace gear
