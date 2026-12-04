// DI-MORA P2 DAQ -- minimal NMEA 0183 parser (2026 reconstruction). See dimora_nmea.h.
#include "dimora_nmea.h"

#include <stdlib.h>
#include <string.h>

namespace dimora {

static int hexval(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

NmeaParser::Sentence NmeaParser::feed(char c, GpsFix& fix) {
  if (c == '$') {
    in_sentence_ = true;
    len_ = 0;
    return NONE;
  }
  if (!in_sentence_) return NONE;
  if (c == '\r' || c == '\n') {
    in_sentence_ = false;
    buf_[len_] = 0;
    return parse(fix);
  }
  if (len_ >= MAXLEN) {  // overlong: drop
    in_sentence_ = false;
    return NONE;
  }
  buf_[len_++] = c;
  return NONE;
}

bool NmeaParser::parseLatLon(const char* f, const char* hemi, double* out) {
  // ddmm.mmmm or dddmm.mmmm
  if (!f[0] || !hemi[0]) return false;
  const char* dot = strchr(f, '.');
  int intlen = dot ? (int)(dot - f) : (int)strlen(f);
  if (intlen < 3) return false;
  int deglen = intlen - 2;
  double deg = 0;
  for (int i = 0; i < deglen; ++i) {
    if (f[i] < '0' || f[i] > '9') return false;
    deg = deg * 10 + (f[i] - '0');
  }
  double minutes = atof(f + deglen);
  double v = deg + minutes / 60.0;
  if (hemi[0] == 'S' || hemi[0] == 'W') v = -v;
  *out = v;
  return true;
}

uint32_t NmeaParser::parseTimeMs(const char* f) {
  // hhmmss.sss
  if (strlen(f) < 6) return 0;
  uint32_t hh = (f[0] - '0') * 10 + (f[1] - '0');
  uint32_t mm = (f[2] - '0') * 10 + (f[3] - '0');
  double ss = atof(f + 4);
  return (hh * 3600u + mm * 60u) * 1000u + (uint32_t)(ss * 1000.0 + 0.5);
}

uint16_t NmeaParser::daysSince2000(int d, int m, int yy) {
  static const int cum[12] = {0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334};
  if (m < 1 || m > 12) return 0;
  int y = 2000 + yy;
  int days = 0;
  for (int yr = 2000; yr < y; ++yr) days += ((yr % 4 == 0 && yr % 100 != 0) || yr % 400 == 0) ? 366 : 365;
  days += cum[m - 1] + (d - 1);
  if (m > 2 && ((y % 4 == 0 && y % 100 != 0) || y % 400 == 0)) days += 1;
  return (uint16_t)days;
}

NmeaParser::Sentence NmeaParser::parse(GpsFix& fix) {
  // Checksum: XOR of everything between '$' and '*'.
  char* star = strchr(buf_, '*');
  if (!star || strlen(star) < 3) return NONE;
  uint8_t cs = 0;
  for (char* p = buf_; p < star; ++p) cs ^= (uint8_t)*p;
  int h = hexval(star[1]), l = hexval(star[2]);
  if (h < 0 || l < 0 || cs != (uint8_t)(h * 16 + l)) {
    fix.checksum_errors++;
    return NONE;
  }
  *star = 0;
  // Split into fields in place (empty fields preserved).
  const char* fld[MAXFIELDS];
  int n = 0;
  char* p = buf_;
  fld[n++] = p;
  while (*p && n < MAXFIELDS) {
    if (*p == ',') {
      *p = 0;
      fld[n++] = p + 1;
    }
    ++p;
  }
  static const char empty[] = "";
  for (int i = n; i < MAXFIELDS; ++i) fld[i] = empty;
  const char* type = fld[0];
  if (strlen(type) != 5) return NONE;

  if (strcmp(type + 2, "GGA") == 0) {
    // 1 time, 2 lat, 3 N/S, 4 lon, 5 E/W, 6 quality, 7 sats, 8 hdop, 9 alt
    fix.quality = (uint8_t)atoi(fld[6]);
    fix.num_sats = (uint8_t)atoi(fld[7]);
    if (fld[8][0]) fix.hdop = (float)atof(fld[8]);
    if (fld[9][0]) fix.alt_msl_m = (float)atof(fld[9]);
    double lat, lon;
    if (fix.quality > 0 && parseLatLon(fld[2], fld[3], &lat) && parseLatLon(fld[4], fld[5], &lon)) {
      fix.lat_deg = lat;
      fix.lon_deg = lon;
    }
    if (fld[1][0]) fix.utc_ms_of_day = parseTimeMs(fld[1]);
    fix.gga_count++;
    return GGA;
  }
  if (strcmp(type + 2, "RMC") == 0) {
    // 1 time, 2 status, 3 lat, 4 N/S, 5 lon, 6 E/W, 7 speed kn, 8 course, 9 date ddmmyy
    fix.rmc_valid = fld[2][0] == 'A';
    if (fld[1][0]) fix.utc_ms_of_day = parseTimeMs(fld[1]);
    if (fld[7][0]) fix.speed_mps = (float)(atof(fld[7]) * 0.514444);
    if (fld[8][0]) fix.course_deg = (float)atof(fld[8]);
    const char* d = fld[9];
    if (strlen(d) == 6) {
      int dd = (d[0] - '0') * 10 + (d[1] - '0');
      int mo = (d[2] - '0') * 10 + (d[3] - '0');
      int yy = (d[4] - '0') * 10 + (d[5] - '0');
      fix.days_since_2000 = daysSince2000(dd, mo, yy);
    }
    fix.rmc_count++;
    return RMC;
  }
  return NONE;
}

}  // namespace dimora
