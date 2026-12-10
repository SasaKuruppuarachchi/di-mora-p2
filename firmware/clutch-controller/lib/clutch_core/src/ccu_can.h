// =====================================================================================
//  CCU CAN1 frames (daq/spec/can_dbc, 0x0A5-0x0A8; daq/spec/dbc_change_requests/clutch.md).
//  App-level structs packed/unpacked with the cantools-generated dimora_can code
//  (daq/firmware/lib/dimora_can); firmware/can_conformance (CI) round-trips the struct <-> signal mapping.
// =====================================================================================
#pragma once
#include <stdint.h>
#include <string.h>

#include "di_mora_p2_can1.h"

namespace clutch {
namespace can {

constexpr uint32_t GEAR_REQ_ID = DI_MORA_P2_CAN1_GEAR_REQ_FRAME_ID;        // 0x0A0 DASH -> GCU, CCU   50 Hz
constexpr uint32_t GEAR_STATUS_ID = DI_MORA_P2_CAN1_GEAR_STATUS_FRAME_ID;  // 0x0A1 GCU -> CCU        20 Hz
constexpr uint32_t ENGINE_FAST_ID = DI_MORA_P2_CAN1_ENGINE_FAST_FRAME_ID;  // 0x0A4 MCB -> CCU        100 Hz
constexpr uint32_t CLUTCH_REQ_ID = DI_MORA_P2_CAN1_CLUTCH_REQ_FRAME_ID;    // 0x0A5 GCU -> CCU        100/10 Hz
constexpr uint32_t CCU_STATUS_ID = DI_MORA_P2_CAN1_CCU_STATUS_FRAME_ID;    // 0x0A6 CCU -> GCU, DASH, MCB  50 Hz
constexpr uint32_t CCU_DIAG_ID = DI_MORA_P2_CAN1_CCU_DIAG_FRAME_ID;        // 0x0A7 CCU -> MCB        10 Hz
constexpr uint32_t CCU_CMD_ID = DI_MORA_P2_CAN1_CCU_CMD_FRAME_ID;          // 0x0A8 DASH/MCB -> CCU   event
constexpr uint32_t DASH_DISPLAY_ID = DI_MORA_P2_CAN1_DASH_DISPLAY_FRAME_ID;    // 0x400 rpm fallback
constexpr uint32_t DASH_DISPLAY2_ID = DI_MORA_P2_CAN1_DASH_DISPLAY2_FRAME_ID;  // 0x401 vehicle speed

constexpr uint8_t CCU_STATUS_DLC = DI_MORA_P2_CAN1_CCU_STATUS_LENGTH;  // 8
constexpr uint8_t CCU_DIAG_DLC = DI_MORA_P2_CAN1_CCU_DIAG_LENGTH;      // 8
constexpr uint8_t CLUTCH_REQ_DLC = DI_MORA_P2_CAN1_CLUTCH_REQ_LENGTH;  // 4
constexpr uint8_t CCU_CMD_DLC = DI_MORA_P2_CAN1_CCU_CMD_LENGTH;        // 5

struct CcuStatus {
  float position_pct;   // [0|8]  x0.5 %
  float target_pct;     // [8|8]  x0.5 %
  uint8_t state;        // [16|4] State
  uint8_t source;       // [20|4] Source
  float current_a;      // [24|8s] x0.2 A (-25.6..25.4 A), positive = disengaging
  uint16_t faults;      // [32|16]
  uint8_t counter;      // [48|8]
  float bite_pct;       // [56|8] x0.5 %
};

struct CcuDiag {
  float v_pos;          // [0|12]  x0.002 V
  float v_pad;          // [12|12] x0.002 V
  float v_sens;         // [24|8]  x0.025 V
  float v_bridge;       // [32|8]  x0.1 V BridgeSupply (12 V, F17), 0..25.5 V
  float duty_pct;       // [40|8s] 1 %, positive = disengage
  float t_bridge_c;     // [48|8]  offset -40 C
  uint8_t counter;      // [56|8]
};

struct ClutchReq {
  uint8_t request;      // [0|2] 0 none, 1 disengage, 2 bite
  uint8_t request_id;   // [4|4]
  uint16_t hold_ms;     // [8|8] x2 ms
  uint8_t counter;      // [24|8]
};

struct CcuCmd {
  uint8_t cal_command;  // [0|4]
  uint8_t launch_mode;  // [4|2]
  float bite_pct;       // [8|8] x0.5 %
  uint16_t cal_key;     // [16|16]
  uint8_t counter;      // [32|8]
};

// physical -> raw, rounded and saturated
inline uint8_t u8_scale(float v, float factor, float offset = 0.0f) {
  const float raw = (v - offset) / factor + 0.5f;
  if (raw <= 0.0f) return 0;
  if (raw >= 255.0f) return 255;
  return (uint8_t)raw;
}
inline uint16_t u12_scale(float v, float factor) {
  const float raw = v / factor + 0.5f;
  if (raw <= 0.0f) return 0;
  if (raw >= 4095.0f) return 4095;
  return (uint16_t)raw;
}
inline int8_t s8_scale(float v, float factor) {
  float raw = v / factor;
  raw += raw >= 0.0f ? 0.5f : -0.5f;
  if (raw <= -128.0f) return -128;
  if (raw >= 127.0f) return 127;
  return (int8_t)raw;
}
// percent signals: 0..100 % at 0.5 %/bit (raw 0..200)
inline uint8_t pct_raw(float v) {
  const uint8_t r = u8_scale(v, 0.5f);
  return r > 200 ? 200 : r;
}

inline void pack(const CcuStatus& m, uint8_t* d) {
  di_mora_p2_can1_ccu_status_t r;
  di_mora_p2_can1_ccu_status_init(&r);
  r.clutch_position = pct_raw(m.position_pct);
  r.clutch_target = pct_raw(m.target_pct);
  r.state = (uint8_t)(m.state & 0x0F);
  r.source = (uint8_t)(m.source & 0x0F);
  r.motor_current = s8_scale(m.current_a, 0.2f);
  r.fault_flags = m.faults;
  r.counter = m.counter;
  r.bite_point = pct_raw(m.bite_pct);
  di_mora_p2_can1_ccu_status_pack(d, &r, CCU_STATUS_DLC);
}
inline void unpack(CcuStatus& m, const uint8_t* d) {
  di_mora_p2_can1_ccu_status_t r;
  di_mora_p2_can1_ccu_status_unpack(&r, d, CCU_STATUS_DLC);
  m.position_pct = r.clutch_position * 0.5f;
  m.target_pct = r.clutch_target * 0.5f;
  m.state = r.state;
  m.source = r.source;
  m.current_a = r.motor_current * 0.2f;
  m.faults = r.fault_flags;
  m.counter = r.counter;
  m.bite_pct = r.bite_point * 0.5f;
}

inline void pack(const CcuDiag& m, uint8_t* d) {
  di_mora_p2_can1_ccu_diag_t r;
  di_mora_p2_can1_ccu_diag_init(&r);
  r.position_voltage = u12_scale(m.v_pos, 0.002f);
  r.paddle_voltage = u12_scale(m.v_pad, 0.002f);
  r.sensor_supply = u8_scale(m.v_sens, 0.025f);
  r.bridge_supply = u8_scale(m.v_bridge, 0.1f);  // 0..25.5 V, saturating
  r.motor_duty = s8_scale(m.duty_pct, 1.0f);
  r.bridge_temp = u8_scale(m.t_bridge_c, 1.0f, -40.0f);
  r.counter = m.counter;
  di_mora_p2_can1_ccu_diag_pack(d, &r, CCU_DIAG_DLC);
}
inline void unpack(CcuDiag& m, const uint8_t* d) {
  di_mora_p2_can1_ccu_diag_t r;
  di_mora_p2_can1_ccu_diag_unpack(&r, d, CCU_DIAG_DLC);
  m.v_pos = r.position_voltage * 0.002f;
  m.v_pad = r.paddle_voltage * 0.002f;
  m.v_sens = r.sensor_supply * 0.025f;
  m.v_bridge = r.bridge_supply * 0.1f;
  m.duty_pct = (float)r.motor_duty;
  m.t_bridge_c = r.bridge_temp - 40.0f;
  m.counter = r.counter;
}

inline void pack(const ClutchReq& m, uint8_t* d) {
  di_mora_p2_can1_clutch_req_t r;
  di_mora_p2_can1_clutch_req_init(&r);
  r.request = (uint8_t)(m.request > 2 ? 0 : m.request);
  r.request_id = (uint8_t)(m.request_id & 0x0F);
  r.hold_time = u8_scale((float)m.hold_ms, 2.0f);
  r.counter = m.counter;
  di_mora_p2_can1_clutch_req_pack(d, &r, CLUTCH_REQ_DLC);
}
inline bool unpack(ClutchReq& m, const uint8_t* d, uint8_t len) {
  di_mora_p2_can1_clutch_req_t r;
  if (len < CLUTCH_REQ_DLC || di_mora_p2_can1_clutch_req_unpack(&r, d, len) != 0) return false;
  m.request = r.request > 2 ? 0 : r.request;  // 3 is not defined: treat as none
  m.request_id = r.request_id;
  m.hold_ms = (uint16_t)(r.hold_time * 2u);
  m.counter = r.counter;
  return true;
}

inline void pack(const CcuCmd& m, uint8_t* d) {
  di_mora_p2_can1_ccu_cmd_t r;
  di_mora_p2_can1_ccu_cmd_init(&r);
  r.cal_command = (uint8_t)(m.cal_command & 0x0F);
  r.launch_mode = (uint8_t)(m.launch_mode > 2 ? 0 : m.launch_mode);
  r.bite_point = pct_raw(m.bite_pct);
  r.cal_key = m.cal_key;
  r.counter = m.counter;
  di_mora_p2_can1_ccu_cmd_pack(d, &r, CCU_CMD_DLC);
}
inline bool unpack(CcuCmd& m, const uint8_t* d, uint8_t len) {
  di_mora_p2_can1_ccu_cmd_t r;
  if (len < CCU_CMD_DLC || di_mora_p2_can1_ccu_cmd_unpack(&r, d, len) != 0) return false;
  m.cal_command = r.cal_command > 7 ? 0 : r.cal_command;
  m.launch_mode = r.launch_mode > 2 ? 0 : r.launch_mode;
  m.bite_pct = (r.bite_point > 200 ? 200 : r.bite_point) * 0.5f;
  m.cal_key = r.cal_key;
  m.counter = r.counter;
  return true;
}

}  // namespace can
}  // namespace clutch
