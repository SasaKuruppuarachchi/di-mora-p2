#include "dash_config.h"

namespace dash {

const Config& default_config() {
  static const Config c = {
      // shift lights: 1st gear earlier (short gear, fast rise); MCB uses 8000-9800, limiter 10000 rpm
      {{7800, 7800, 8000, 8000, 8000, 8200, 8200},
       {9500, 9500, 9800, 9800, 9800, 9900, 9900},
       10000, 120, 32},
      // warnings: coolant 105 degC, oil < 1.0 bar above 3000 rpm, battery < 12.0 V (as the MCB)
      {105, 1.0f, 3000, 12.0f, 500, 30000},
      // brightness: TEPT4400 into 10k, 3.3 V full scale (~ 0.1 V indoor, > 2 V daylight)
      {0.05f, 2.0f, 20, 255, 1500},
      GearReqMode::Monitor,
      800,
      5,
  };
  return c;
}

}  // namespace dash
