// =====================================================================================
//  CAN1 frames first proposed in daq/spec/dbc_change_requests/gear.md, now in daq/spec/can_dbc.
//  Hand-written codecs, checked against the cantools-generated code by firmware/can_conformance (CI).
//  Intel (little-endian). The firmware could switch to the dimora_can functions; kept for the host tests.
// =====================================================================================
#pragma once
#include <stdint.h>

namespace gear {
namespace proposed {

constexpr uint32_t GEAR_TORQUE_REQ_ID = 0x0A2;  // GCU -> ETC, MCB   100 Hz in a shift, 10 Hz idle
constexpr uint32_t GCU_DIAG_ID = 0x0A3;         // GCU -> MCB        10 Hz
constexpr uint32_t ENGINE_FAST_ID = 0x0A4;      // MCB -> GCU, DASH  100 Hz (Haltech 0x360 forward)
constexpr uint32_t ETC_STATUS_ID = 0x0B0;       // ETC -> GCU, MCB   50 Hz

struct GearTorqueReq {
  uint8_t request;        // [0|2]  0 none, 1 cut, 2 blip
  uint8_t ign_cut_hw;     // [2|1]  hard-wired ignition-cut output active
  uint8_t shift_id;       // [4|4]  rolling id of the current shift
  float blip_target_pct;  // [8|8]  x0.5 %
  uint8_t blip_ms;        // [16|8] x2 ms remaining blip budget (0..510 ms)
  uint8_t counter;        // [24|8]
};
constexpr uint8_t GEAR_TORQUE_REQ_DLC = 4;

struct GcuDiag {
  float i_up_a, i_dn_a;     // [0|8] [8|8] x0.1 A
  float t_up_c, t_dn_c;     // [16|8] [24|8] offset -40 C, 1 C
  float v48;                // [32|8] x0.25 V (0..63.75 V)
  uint16_t last_shift_ms;   // [40|8] x2 ms (0..510)
  uint8_t last_reject;      // [48|4] Reject enum
  uint8_t coils_disabled;   // [52|4] bit per coil
  uint8_t counter;          // [56|8]
};
constexpr uint8_t GCU_DIAG_DLC = 8;

struct EngineFast {
  uint16_t rpm;           // [0|16] 1 rpm
  float throttle_pct;     // [16|8] x0.5 %
  uint8_t counter;        // [24|8]
};
constexpr uint8_t ENGINE_FAST_DLC = 4;

struct EtcStatus {
  uint8_t intervention;   // [0|2] torque request currently applied (0 none, 1 cut, 2 blip)
  uint8_t bspd_ok;        // [2|1]
  float throttle_pct;     // [8|8] x0.5 % actual (TPS)
  uint8_t counter;        // [24|8]
};
constexpr uint8_t ETC_STATUS_DLC = 4;

inline uint8_t u8_scale(float v, float factor, float offset = 0.0f) {
  const float raw = (v - offset) / factor + 0.5f;
  if (raw <= 0.0f) return 0;
  if (raw >= 255.0f) return 255;
  return (uint8_t)raw;
}

inline void pack(const GearTorqueReq& m, uint8_t* d) {
  d[0] = (uint8_t)((m.request & 0x3u) | ((m.ign_cut_hw & 0x1u) << 2) | ((m.shift_id & 0xFu) << 4));
  d[1] = u8_scale(m.blip_target_pct, 0.5f);
  d[2] = m.blip_ms;
  d[3] = m.counter;
}
inline void unpack(GearTorqueReq& m, const uint8_t* d) {
  m.request = d[0] & 0x3u;
  m.ign_cut_hw = (d[0] >> 2) & 0x1u;
  m.shift_id = (d[0] >> 4) & 0xFu;
  m.blip_target_pct = d[1] * 0.5f;
  m.blip_ms = d[2];
  m.counter = d[3];
}

inline void pack(const GcuDiag& m, uint8_t* d) {
  d[0] = u8_scale(m.i_up_a, 0.1f);
  d[1] = u8_scale(m.i_dn_a, 0.1f);
  d[2] = u8_scale(m.t_up_c, 1.0f, -40.0f);
  d[3] = u8_scale(m.t_dn_c, 1.0f, -40.0f);
  d[4] = u8_scale(m.v48, 0.25f);
  d[5] = u8_scale((float)m.last_shift_ms, 2.0f);
  d[6] = (uint8_t)((m.last_reject & 0xFu) | ((m.coils_disabled & 0xFu) << 4));
  d[7] = m.counter;
}
inline void unpack(GcuDiag& m, const uint8_t* d) {
  m.i_up_a = d[0] * 0.1f;
  m.i_dn_a = d[1] * 0.1f;
  m.t_up_c = d[2] - 40.0f;
  m.t_dn_c = d[3] - 40.0f;
  m.v48 = d[4] * 0.25f;
  m.last_shift_ms = (uint16_t)(d[5] * 2u);
  m.last_reject = d[6] & 0xFu;
  m.coils_disabled = (d[6] >> 4) & 0xFu;
  m.counter = d[7];
}

inline void pack(const EngineFast& m, uint8_t* d) {
  d[0] = (uint8_t)(m.rpm & 0xFFu);
  d[1] = (uint8_t)(m.rpm >> 8);
  d[2] = u8_scale(m.throttle_pct, 0.5f);
  d[3] = m.counter;
}
inline void unpack(EngineFast& m, const uint8_t* d) {
  m.rpm = (uint16_t)(d[0] | (d[1] << 8));
  m.throttle_pct = d[2] * 0.5f;
  m.counter = d[3];
}

inline void pack(const EtcStatus& m, uint8_t* d) {
  d[0] = (uint8_t)((m.intervention & 0x3u) | ((m.bspd_ok & 0x1u) << 2));
  d[1] = u8_scale(m.throttle_pct, 0.5f);
  d[2] = 0;
  d[3] = m.counter;
}
inline void unpack(EtcStatus& m, const uint8_t* d) {
  m.intervention = d[0] & 0x3u;
  m.bspd_ok = (d[0] >> 2) & 0x1u;
  m.throttle_pct = d[1] * 0.5f;
  m.counter = d[3];
}

}  // namespace proposed
}  // namespace gear
