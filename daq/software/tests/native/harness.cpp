// Host-side test harness for the firmware's shared core (daq/firmware/lib/dimora_core).
// Built and driven by tests/test_native.py with the system g++; not part of the firmware.
//
//   harness ekf <events.txt>   run the EKF over an event list (format: see sim.ekf_events)
//   harness nmea               parse NMEA lines from stdin
//   harness tyre               64 floats + inboard flag on stdin -> bands
//   harness tlm                pack a fixed set of CAN records -> hex on stdout
//   harness log                write a 2-record SD log to stdout (binary)
//   harness hall               "e <t_us>" edges / "q <t_us>" queries on stdin -> speeds
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "dimora_ekf.h"
#include "dimora_nmea.h"
#include "dimora_proto.h"
#include "dimora_signal.h"

#ifndef EKF_REAL
#define EKF_REAL double
#endif

using namespace dimora;

static int runEkf(const char* path) {
  FILE* f = fopen(path, "r");
  if (!f) return 2;
  EkfT<EKF_REAL> ekf;
  char line[256];
  long step = -1;
  // Rows are buffered so a 'G' event can overwrite the row of its IMU tick.
  bool pending = false;
  double row[9];
  auto take = [&]() {
    row[0] = (double)step;
    for (int i = 0; i < 6; ++i) row[1 + i] = (double)ekf.x[i];
    row[7] = (double)ekf.posStd();
    row[8] = (double)ekf.rejects;
    pending = true;
  };
  auto flush = [&]() {
    if (!pending) return;
    printf("%.0f %.12g %.12g %.12g %.12g %.12g %.12g %.12g %.0f\n", row[0], row[1], row[2], row[3], row[4],
           row[5], row[6], row[7], row[8]);
    pending = false;
  };
  while (fgets(line, sizeof(line), f)) {
    double a = 0, b = 0, c = 0, d = 0, e = 0;
    switch (line[0]) {
      case 'N':
        sscanf(line + 1, "%lf %lf %lf %lf", &a, &b, &c, &d);
        flush();
        ekf.init((EKF_REAL)a, (EKF_REAL)b, (EKF_REAL)c, (EKF_REAL)d);
        ++step;
        take();
        break;
      case 'I':
        sscanf(line + 1, "%lf %lf %lf", &a, &b, &c);
        ekf.predict((EKF_REAL)a, (EKF_REAL)b, (EKF_REAL)c);
        ++step;
        break;
      case 'W':
        sscanf(line + 1, "%lf %lf", &a, &b);
        flush();
        ekf.updateWheelSpeed((EKF_REAL)a, (EKF_REAL)b);
        take();
        break;
      case 'G':
        sscanf(line + 1, "%lf %lf %lf %lf %lf", &a, &b, &c, &d, &e);
        ekf.updateGpsPosition((EKF_REAL)a, (EKF_REAL)b, (EKF_REAL)c);
        ekf.updateGpsSpeed((EKF_REAL)d);
        ekf.updateGpsCourse((EKF_REAL)e, (EKF_REAL)d);
        take();
        break;
    }
  }
  flush();
  fclose(f);
  return 0;
}

static int runNmea() {
  NmeaParser p;
  GpsFix fix;
  int c;
  while ((c = getchar()) != EOF) {
    NmeaParser::Sentence s = p.feed((char)c, fix);
    if (s == NmeaParser::GGA)
      printf("GGA %.9f %.9f %d %d %.2f %.2f %u\n", fix.lat_deg, fix.lon_deg, fix.quality, fix.num_sats, fix.hdop,
             fix.alt_msl_m, fix.utc_ms_of_day);
    else if (s == NmeaParser::RMC)
      printf("RMC %d %.4f %.2f %u %u\n", fix.rmc_valid, fix.speed_mps, fix.course_deg, fix.utc_ms_of_day,
             fix.days_since_2000);
  }
  printf("ERR %u\n", fix.checksum_errors);
  return 0;
}

static int runTyre() {
  float px[64];
  int flag = 0;
  for (int i = 0; i < 64; ++i)
    if (scanf("%f", &px[i]) != 1) return 2;
  if (scanf("%d", &flag) != 1) return 2;
  TyreBands b = tyreBands(px, flag != 0);
  printf("%.5f %.5f %.5f %.5f %d\n", b.inner, b.middle, b.outer, b.max, b.saturated);
  return 0;
}

static int runTlm() {
  TelemetryPacker pk;
  uint8_t out[TLM_MAX_PAYLOAD + TLM_OVERHEAD];
  const uint8_t d1[8] = {1, 2, 3, 4, 5, 6, 7, 8};
  const uint8_t d2[6] = {0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0xFF};
  pk.begin(123456);
  pk.add(BUS_CAN1, 0x200, d1, 8);
  pk.add(BUS_CAN0, 0x360, d2, 6);
  uint16_t n = pk.finish(out);
  for (uint16_t i = 0; i < n; ++i) printf("%02x", out[i]);
  printf("\n%04x\n", crc16_ccitt((const uint8_t*)"123456789", 9));
  return 0;
}

static int runLog() {
  LogHeader h;
  make_log_header(&h, 7, 1000, "harness");
  fwrite(&h, sizeof(h), 1, stdout);
  LogRecord r;
  const uint8_t d[3] = {9, 8, 7};
  make_log_record(&r, 5000000000ULL, BUS_CAN0, 0x3E0, d, 3);  // > 2^32 us
  fwrite(&r, sizeof(r), 1, stdout);
  make_log_record(&r, 1234, BUS_INTERNAL, 0x7F0, d, 2);
  fwrite(&r, sizeof(r), 1, stdout);
  return 0;
}

static int runHall() {
  HallSpeed h(12);
  char op;
  unsigned long t;
  while (scanf(" %c %lu", &op, &t) == 2) {
    if (op == 'e') h.edge((uint32_t)t);
    else printf("%.6f\n", h.speed((uint32_t)t));
  }
  return 0;
}

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  if (!strcmp(argv[1], "ekf") && argc > 2) return runEkf(argv[2]);
  if (!strcmp(argv[1], "nmea")) return runNmea();
  if (!strcmp(argv[1], "tyre")) return runTyre();
  if (!strcmp(argv[1], "tlm")) return runTlm();
  if (!strcmp(argv[1], "log")) return runLog();
  if (!strcmp(argv[1], "hall")) return runHall();
  return 2;
}
