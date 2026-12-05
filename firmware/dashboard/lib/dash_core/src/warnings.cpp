#include "warnings.h"

namespace dash {

static const char* const kText4[] = {"    ", "OIL ", "H2O ", "BSPD", "ECU ", "GEAR", "BATT",
                                     "SDC ", "LOG ", "UHL ", "GPS "};
static const char* const kText[] = {"",
                                    "OIL PRESSURE LOW",
                                    "COOLANT HOT",
                                    "ETC / BSPD FAULT",
                                    "ECU DATA LOST",
                                    "GEARBOX FAULT",
                                    "BATTERY LOW",
                                    "SHUTDOWN OPEN",
                                    "NOT LOGGING",
                                    "WHEEL NODE LOST",
                                    "NO GPS"};

const char* warn_text4(Warn w) { return kText4[(int)w < (int)Warn::Count ? (int)w : 0]; }
const char* warn_text(Warn w) { return kText[(int)w < (int)Warn::Count ? (int)w : 0]; }
bool warn_critical(Warn w) { return w == Warn::OilPressure || w == Warn::CoolantTemp || w == Warn::EtcBspd; }

bool WarningManager::any_critical() const {
  return active(Warn::OilPressure) || active(Warn::CoolantTemp) || active(Warn::EtcBspd);
}

Warn WarningManager::update(const DashState& s, const LocalInputs& in, uint32_t now_ms) {
  const bool disp = fresh(s.disp_ms, s.disp_seen, now_ms, c_.stale_ms);
  const bool etc = fresh(s.etc_ms, s.etc_seen, now_ms, c_.stale_ms);
  const bool gs = fresh(s.gs_ms, s.gs_seen, now_ms, c_.stale_ms);
  uint32_t a = 0;
  auto set = [&a](Warn w, bool on) { if (on) a |= 1u << (uint8_t)w; };

  // oil: MCB flag, or the local rule on the same data (redundant on purpose)
  set(Warn::OilPressure, disp && ((s.warn_flags & wflag::OIL_LOW) ||
                                  (s.rpm >= c_.oil_check_rpm && s.oil_bar < c_.oil_low_bar)));
  set(Warn::CoolantTemp, disp && ((s.warn_flags & wflag::COOLANT_HOT) || s.coolant_c >= c_.coolant_hot_c));
  // ETC/BSPD: only from ETC_STATUS (proposed 0x0B0). Silence counts once the ETC has been seen, or with the
  // engine running (an electronic-throttle car should never run without it).
  bool etc_fault = false;
  if (etc) {
    etc_fault = !s.bspd_ok || s.etc_state == etc_state::MOTOR_OFF || s.etc_state == etc_state::SDC_OPEN ||
                s.etc_state == etc_state::BSPD_TRIPPED || (s.etc_faults & 0x37FFu) != 0;  // not bit11/14/15
  } else {
    etc_fault = s.etc_seen || in.engine_running;
  }
  set(Warn::EtcBspd, etc_fault);
  set(Warn::EcuSilent, !disp || (s.warn_flags & wflag::ECU_SILENT));
  set(Warn::GearFault, (gs && (s.gs_faults & 0x0F)) || (disp && (s.warn_flags & wflag::GEAR_FAULT)));
  set(Warn::BatteryLow, disp && ((s.warn_flags & wflag::BATT_LOW) || (s.batt_v > 1.0f && s.batt_v < c_.batt_low_v)));
  set(Warn::SdcOpen, !in.sdc_closed && in.engine_running);
  set(Warn::NotLogging, disp && (s.warn_flags & wflag::NOT_LOGGING));
  set(Warn::WheelNode, disp && (s.warn_flags & wflag::WHEEL_NODE));
  set(Warn::NoGps, disp && (s.warn_flags & wflag::NO_GPS));

  // a warning that clears and comes back is new: forget its acknowledgement
  for (int w = 1; w < (int)Warn::Count; w++) {
    const bool on = (a >> w) & 1u;
    if (!on) acked_[w] = false;
  }
  active_ = a;
  shown_ = Warn::None;
  for (int w = 1; w < (int)Warn::Count; w++) {
    if (!((a >> w) & 1u)) continue;
    if (acked_[w] && (int32_t)(acked_until_[w] - now_ms) > 0) continue;
    acked_[w] = false;
    shown_ = (Warn)w;
    break;
  }
  return shown_;
}

void WarningManager::acknowledge(uint32_t now_ms) {
  if (shown_ == Warn::None) return;
  acked_[(int)shown_] = true;
  acked_until_[(int)shown_] = now_ms + c_.ack_hold_ms;
}

}  // namespace dash
