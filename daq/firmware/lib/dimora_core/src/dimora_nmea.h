// DI-MORA P2 DAQ -- minimal NMEA 0183 parser for GGA and RMC (2026 reconstruction).
//
// Feed it bytes one at a time; it validates the checksum and fills GpsFix.
// No heap, no sscanf, no Arduino dependency. Talker IDs GP/GN/GL are accepted.
#pragma once
#include <stdint.h>

namespace dimora {

struct GpsFix {
  // From GGA
  double lat_deg = 0, lon_deg = 0;  // + north / + east
  float alt_msl_m = 0;
  float hdop = 99.9f;
  uint8_t quality = 0;              // 0 invalid, 1 GPS, 2 DGPS, 4 RTK fixed, 5 RTK float
  uint8_t num_sats = 0;
  // From RMC
  float speed_mps = 0;
  float course_deg = 0;             // clockwise from true north
  bool rmc_valid = false;           // RMC status 'A'
  uint32_t utc_ms_of_day = 0;
  uint16_t days_since_2000 = 0;
  // Bookkeeping
  uint32_t gga_count = 0, rmc_count = 0, checksum_errors = 0;
};

class NmeaParser {
 public:
  enum Sentence { NONE = 0, GGA = 1, RMC = 2 };

  // Returns GGA or RMC when a complete, valid sentence of that type was parsed.
  Sentence feed(char c, GpsFix& fix);

  // Helpers exposed for tests.
  static bool parseLatLon(const char* field, const char* hemi, double* out);
  static uint32_t parseTimeMs(const char* field);
  static uint16_t daysSince2000(int day, int month, int year2);

 private:
  static const int MAXLEN = 96;
  static const int MAXFIELDS = 20;
  char buf_[MAXLEN + 1];
  int len_ = 0;
  bool in_sentence_ = false;
  Sentence parse(GpsFix& fix);
};

}  // namespace dimora
