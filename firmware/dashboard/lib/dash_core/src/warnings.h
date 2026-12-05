// Warning priority. Highest first: oil pressure, coolant temperature, ETC/BSPD fault, then the others.
// One warning is shown at a time (full-screen OLED page + 4-digit text + red LED). A higher-priority warning
// always replaces a lower one. Acknowledge hides the shown warning for ack_hold_ms; critical ones
// (oil, coolant, ETC/BSPD) keep the red LED lit even when acknowledged.
#pragma once
#include <stdint.h>
#include "dash_config.h"
#include "dash_model.h"

namespace dash {

enum class Warn : uint8_t {
  None = 0,
  OilPressure,   // 1 (highest)
  CoolantTemp,   // 2
  EtcBspd,       // 3 BSPD tripped / ETC motor off / SDC opened by the ETC / ETC frame missing while running
  EcuSilent,     // 4 no DASH_DISPLAY or MCB says the ECU is silent
  GearFault,     // 5 GCU fault flags / MCB gear fault
  BatteryLow,    // 6
  SdcOpen,       // 7 shutdown circuit open (local sense)
  NotLogging,    // 8
  WheelNode,     // 9
  NoGps,         // 10
  Count
};

const char* warn_text4(Warn w);    // 4 characters for the 7-segment display
const char* warn_text(Warn w);     // OLED text
bool warn_critical(Warn w);

struct LocalInputs {
  bool sdc_closed;   // SDC sense pin
  bool engine_running;  // rpm > 500 with fresh data (used for the ETC-missing and SDC checks)
};

class WarningManager {
 public:
  explicit WarningManager(const WarnConfig& c) : c_(c) {}
  // Re-evaluate all conditions. Returns the warning to show (None if all clear or all acknowledged).
  Warn update(const DashState& s, const LocalInputs& in, uint32_t now_ms);
  void acknowledge(uint32_t now_ms);   // hide the shown warning
  bool active(Warn w) const { return (active_ >> (uint8_t)w) & 1u; }
  uint32_t active_mask() const { return active_; }
  Warn shown() const { return shown_; }
  bool any_critical() const;

 private:
  const WarnConfig& c_;
  uint32_t active_ = 0;
  uint32_t acked_until_[(int)Warn::Count] = {};
  bool acked_[(int)Warn::Count] = {};
  Warn shown_ = Warn::None;
};

}  // namespace dash
