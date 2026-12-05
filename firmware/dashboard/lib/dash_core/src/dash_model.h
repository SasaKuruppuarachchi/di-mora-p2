// CAN1 receive side: decodes the frames the dash shows into one state struct, with per-frame timestamps.
// Uses the cantools-generated code in daq/firmware/lib/dimora_can, except ETC_STATUS (0x0B0), which is
// not in the DBC yet: it is decoded by hand per daq/spec/dbc_change_requests/etc.md (see dashboard.md).
#pragma once
#include <stdint.h>

namespace dash {

constexpr uint32_t ETC_STATUS_ID = 0x0B0;  // proposed (etc.md / gear.md), not yet in gen_dbc.py
constexpr uint8_t GEAR_UNKNOWN = 15;

struct DashState {
  // DASH_DISPLAY 0x400 (MCB bridge of the Haltech stream, 20 Hz)
  uint32_t disp_ms = 0; bool disp_seen = false;
  uint16_t rpm = 0; uint8_t gear = GEAR_UNKNOWN; uint8_t mcb_shift_lights = 0;
  int16_t coolant_c = 0; float oil_bar = 0; float batt_v = 0; uint8_t warn_flags = 0;
  // DASH_DISPLAY2 0x401 (10 Hz)
  uint32_t disp2_ms = 0; bool disp2_seen = false;
  float speed_kmh = 0, lambda = 0, tps_pct = 0; int16_t air_c = 0, oil_c = 0, tyre_c = 0;
  // GEAR_STATUS 0x0A1 (GCU, 50 Hz)
  uint32_t gs_ms = 0; bool gs_seen = false;
  uint8_t gs_gear = GEAR_UNKNOWN, gs_shift_state = 0, gs_faults = 0;
  // ETC_STATUS 0x0B0 (proposed)
  uint32_t etc_ms = 0; bool etc_seen = false;
  bool bspd_ok = true; uint8_t etc_state = 0; uint8_t etc_map = 0; uint16_t etc_faults = 0;
  // any frame at all (CAN LED, bus-silent detection)
  uint32_t any_ms = 0; uint32_t rx_count = 0;
};

// MCB WarningFlags bits (DASH_DISPLAY)
namespace wflag {
constexpr uint8_t COOLANT_HOT = 1u << 0, OIL_LOW = 1u << 1, BATT_LOW = 1u << 2, NOT_LOGGING = 1u << 3,
                  WHEEL_NODE = 1u << 4, NO_GPS = 1u << 5, ECU_SILENT = 1u << 6, GEAR_FAULT = 1u << 7;
}
// ETC_STATUS.State (etc.md)
namespace etc_state {
constexpr uint8_t INIT = 0, RUN = 1, MOTOR_OFF = 2, SDC_OPEN = 3, CALIBRATION = 4, BSPD_TRIPPED = 5;
}

// Feed one received frame. Returns true if the id is one the dash uses and the frame decoded.
bool dash_rx(DashState& s, uint32_t id, const uint8_t* data, uint8_t len, uint32_t now_ms);

inline bool fresh(uint32_t seen_ms, bool seen, uint32_t now_ms, uint32_t max_age_ms) {
  return seen && (uint32_t)(now_ms - seen_ms) <= max_age_ms;
}

// Gear to show: the GCU's own GEAR_STATUS when fresh, else the MCB copy in DASH_DISPLAY, else unknown.
uint8_t display_gear(const DashState& s, uint32_t now_ms, uint32_t max_age_ms);

// 7-segment pattern (bit0 = a ... bit6 = g, bit7 = dp) for the gear digit: N -> 'n', 1-6, unknown -> '-'.
uint8_t gear_segments(uint8_t gear);

}  // namespace dash
