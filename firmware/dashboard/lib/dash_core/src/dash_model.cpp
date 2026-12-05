#include "dash_model.h"
#include "di_mora_p2_can1.h"

namespace dash {

bool dash_rx(DashState& s, uint32_t id, const uint8_t* d, uint8_t len, uint32_t now_ms) {
  s.any_ms = now_ms;
  s.rx_count++;
  switch (id) {
    case DI_MORA_P2_CAN1_DASH_DISPLAY_FRAME_ID: {
      di_mora_p2_can1_dash_display_t m;
      if (di_mora_p2_can1_dash_display_unpack(&m, d, len) != 0) return false;
      s.rpm = m.engine_speed;
      s.gear = m.gear;
      s.mcb_shift_lights = m.shift_lights;
      s.coolant_c = (int16_t)m.coolant_temp - 40;
      s.oil_bar = m.oil_pressure * 0.05f;
      s.batt_v = m.battery_voltage * 0.1f;
      s.warn_flags = m.warning_flags;
      s.disp_ms = now_ms; s.disp_seen = true;
      return true;
    }
    case DI_MORA_P2_CAN1_DASH_DISPLAY2_FRAME_ID: {
      di_mora_p2_can1_dash_display2_t m;
      if (di_mora_p2_can1_dash_display2_unpack(&m, d, len) != 0) return false;
      s.speed_kmh = m.vehicle_speed * 0.1f;
      s.lambda = m.lambda * 0.01f;
      s.tps_pct = m.throttle_position * 0.5f;
      s.air_c = (int16_t)m.air_temp - 40;
      s.oil_c = (int16_t)m.oil_temp - 40;
      s.tyre_c = (int16_t)m.tyre_temp_max - 40;
      s.disp2_ms = now_ms; s.disp2_seen = true;
      return true;
    }
    case DI_MORA_P2_CAN1_GEAR_STATUS_FRAME_ID: {
      di_mora_p2_can1_gear_status_t m;
      if (di_mora_p2_can1_gear_status_unpack(&m, d, len) != 0) return false;
      s.gs_gear = m.gear;
      s.gs_shift_state = m.shift_state;
      s.gs_faults = m.fault_flags;
      s.gs_ms = now_ms; s.gs_seen = true;
      return true;
    }
    case DI_MORA_P2_CAN1_ETC_STATUS_FRAME_ID: {
      if (len >= DI_MORA_P2_CAN1_ETC_STATUS_LENGTH) {
        di_mora_p2_can1_etc_status_t m;
        if (di_mora_p2_can1_etc_status_unpack(&m, d, len) != 0) return false;
        s.bspd_ok = m.bspd_ok;
        s.etc_state = m.state;
        s.etc_map = m.map;
        s.etc_faults = m.fault_flags;
      } else if (len >= 4) {
        // Short 4-byte form (first proposal in gear.md): BspdOk only.
        s.bspd_ok = (d[0] >> 2) & 1u;
        s.etc_state = s.bspd_ok ? etc_state::RUN : etc_state::BSPD_TRIPPED;
        s.etc_faults = 0;
      } else {
        return false;
      }
      s.etc_ms = now_ms; s.etc_seen = true;
      return true;
    }
    default:
      return false;
  }
}

uint8_t display_gear(const DashState& s, uint32_t now_ms, uint32_t max_age_ms) {
  if (fresh(s.gs_ms, s.gs_seen, now_ms, max_age_ms) && s.gs_gear <= 6) return s.gs_gear;
  if (fresh(s.disp_ms, s.disp_seen, now_ms, max_age_ms) && s.gear <= 6) return s.gear;
  return GEAR_UNKNOWN;
}

uint8_t gear_segments(uint8_t gear) {
  //                       a b c d e f g
  static const uint8_t digit[7] = {
      0x54,  // n  = c e g
      0x06,  // 1  = b c
      0x5B,  // 2  = a b d e g
      0x4F,  // 3  = a b c d g
      0x66,  // 4  = b c f g
      0x6D,  // 5  = a c d f g
      0x7D,  // 6  = a c d e f g
  };
  return gear <= 6 ? digit[gear] : 0x40;  // '-'
}

}  // namespace dash
