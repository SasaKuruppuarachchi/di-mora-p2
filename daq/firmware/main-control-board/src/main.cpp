// DI-MORA P2 main control board (Teensy 3.6) -- 2026 RECONSTRUCTION.
//
// The 2018 main-board firmware is lost. This implements the documented intent
// (TSR report p.20-23; owner's summary deck): the board is the hub between
//   CAN0 -- Haltech Elite 1500 ECU (listen; decoded for the dash and telemetry)
//   CAN1 -- dashboard, gear control, ETC, four wheel nodes, and this board's
//           IMU / GPS / state-estimate / power frames
// and it carries the GPS, an absolute-orientation IMU (BNO055 assumed), SD
// logging of both buses, the 900 MHz XTend telemetry link, power management
// (2x ACS713 + alternator cut) and an EKF fusing GPS + IMU + wheel speed.
//
// Byte layouts: daq/spec/protocol.md. Pins: include/pins.h (= daq/spec/pinmap.yaml).
#include <Arduino.h>
#include <Wire.h>
#include <FlexCAN_T4.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BNO055.h>

#include "pins.h"
#include "dimora_proto.h"
#include "dimora_ekf.h"
#include "dimora_nmea.h"
#include "dimora_signal.h"
#include "di_mora_p2_can1.h"
#include "di_mora_p2_can0_haltech.h"
#include "sd_logger.h"
#include "telemetry.h"

#define FW_VERSION "mcb-2026.0.1"

// ---------------------------------------------------------------- configuration (2026 assumptions)
static const float SHIFT_LIGHT_START_RPM = 8000.0f;  // Yamaha MT-07 engine; first LED
static const float SHIFT_LIGHT_FULL_RPM = 9800.0f;   // all 8 LEDs
static const float LIMITER_FLASH_RPM = 10000.0f;     // flash all
static const float COOLANT_HOT_C = 105.0f;
static const float OIL_PRESSURE_LOW_KPA = 100.0f;    // warning above 3000 rpm only
static const float BATTERY_LOW_V = 12.0f;
// Alternator load shed ("cut alternator load at high power demand", TSR p.43):
static const float ALT_CUT_TPS_ON = 90.0f, ALT_CUT_TPS_OFF = 80.0f;
static const float ALT_CUT_MIN_VBAT = 12.6f, ALT_CUT_ABORT_VBAT = 12.2f;
static const uint32_t ALT_CUT_MAX_MS = 10000;        // never shed for more than 10 s at a time
// IMU mounting: BNO055 axes -> vehicle axes (x forward, y left, z up).
static const int8_t IMU_AXIS[3] = {0, 1, 2};
static const int8_t IMU_SIGN[3] = {+1, +1, +1};

// ---------------------------------------------------------------- objects
FlexCAN_T4<CAN0, RX_SIZE_256, TX_SIZE_16> can0;  // ECU bus, pins 29/30 (ALT)
FlexCAN_T4<CAN1, RX_SIZE_256, TX_SIZE_64> can1;  // aux bus, pins 33/34
Adafruit_BNO055 bno(55, CFG_IMU_I2C_ADDR, &Wire);
SdLogger logger;
Telemetry tlm;
dimora::Micros64 clk;
dimora::NmeaParser nmea;
dimora::GpsFix fix;
dimora::LocalFrame localFrame;
dimora::Ekf ekf;

static bool imuOk = false;

struct {
  float rpm = 0, tps = 0, oilKpa = 0, lambda = 0, coolantC = 0, airC = 0, oilC = 0, battV = 0;
  uint32_t lastMs = 0;
} ecu;

struct Wheel {
  float omega = 0;
  float tyreMax = -40;
  uint32_t lastFastMs = 0;
};
static Wheel wheels[4];

static uint8_t gear = 15, gearFault = 0;
static uint32_t gearLastMs = 0, dashLastMs = 0, etcLastMs = 0, lastGpsMs = 0;
static bool markerPrev = false;
static uint16_t markerCount = 0;

static float imuHeadingDeg = 0, imuRollDeg = 0, imuPitchDeg = 0;
static float axLin = 0, gzRad = 0;
static uint32_t ggaUtc = 0xFFFFFFFF, rmcUtc = 0xFFFFFFFE, publishedUtc = 0xFFFFFFFD;
static uint32_t rejectsAtLastQual = 0;

static float battV = 0, altA = 0, totA = 0;
static bool altCut = false;
static uint32_t altCutSinceMs = 0;
static uint8_t powerMode = 0;

static uint8_t cEngineFast = 0;
static uint8_t cStatus = 0, cAccel = 0, cGyro = 0, cGps = 0, cPower = 0, cDash = 0, cDash2 = 0;

static inline uint64_t nowUs() { return clk.update(micros()); }

// ---------------------------------------------------------------- CAN output
static void sendCan1(uint16_t id, const uint8_t* buf, uint8_t len, bool logIt = true) {
  CAN_message_t m;
  m.id = id;
  m.len = len;
  m.flags.extended = 0;
  memcpy(m.buf, buf, len);
  can1.write(m);
  if (logIt) logger.log(nowUs(), dimora::BUS_CAN1, id, buf, len);
  tlm.offer(dimora::BUS_CAN1, id, buf, len);
}

static void writeMarker(uint8_t source) {
  di_mora_p2_can1_log_marker_t mk = {};
  mk.marker_count = ++markerCount;
  mk.source = source;
  uint8_t buf[4];
  di_mora_p2_can1_log_marker_pack(buf, &mk, sizeof(buf));
  logger.log(nowUs(), dimora::BUS_INTERNAL, DI_MORA_P2_CAN1_LOG_MARKER_FRAME_ID, buf, 4);
  sendCan1(DI_MORA_P2_CAN1_LOG_MARKER_FRAME_ID, buf, 4, false);
}

// ---------------------------------------------------------------- CAN input
static void decodeEcu(const CAN_message_t& m) {
  ecu.lastMs = millis();
  switch (m.id) {
    case DI_MORA_P2_CAN0_HALTECH_HT_RPM_MAP_TPS_FRAME_ID: {
      di_mora_p2_can0_haltech_ht_rpm_map_tps_t s;
      di_mora_p2_can0_haltech_ht_rpm_map_tps_unpack(&s, m.buf, m.len);
      ecu.rpm = di_mora_p2_can0_haltech_ht_rpm_map_tps_engine_speed_decode(s.engine_speed);
      ecu.tps = di_mora_p2_can0_haltech_ht_rpm_map_tps_throttle_position_decode(s.throttle_position);
      // Forward at once to CAN1 as ENGINE_FAST for the gear controller's over-rev checks (one frame per
      // Haltech 0x360, so it runs at the ECU's rate; DASH_DISPLAY carries RPM only at 20 Hz).
      di_mora_p2_can1_engine_fast_t ef = {};
      const float rpm = ecu.rpm < 0 ? 0.0f : (ecu.rpm > 65535.0f ? 65535.0f : (float)ecu.rpm);
      const float tps = ecu.tps < 0 ? 0.0f : (ecu.tps > 100.0f ? 100.0f : (float)ecu.tps);
      ef.engine_speed = di_mora_p2_can1_engine_fast_engine_speed_encode(rpm);
      ef.throttle_position = di_mora_p2_can1_engine_fast_throttle_position_encode(tps);
      ef.counter = cEngineFast++;
      uint8_t buf[4];
      di_mora_p2_can1_engine_fast_pack(buf, &ef, sizeof(buf));
      sendCan1(DI_MORA_P2_CAN1_ENGINE_FAST_FRAME_ID, buf, 4, false);  // the 0x360 source frame is logged already
      break;
    }
    case DI_MORA_P2_CAN0_HALTECH_HT_PRESSURES_FRAME_ID: {
      di_mora_p2_can0_haltech_ht_pressures_t s;
      di_mora_p2_can0_haltech_ht_pressures_unpack(&s, m.buf, m.len);
      ecu.oilKpa = di_mora_p2_can0_haltech_ht_pressures_oil_pressure_decode(s.oil_pressure);
      break;
    }
    case DI_MORA_P2_CAN0_HALTECH_HT_WIDEBAND_FRAME_ID: {
      di_mora_p2_can0_haltech_ht_wideband_t s;
      di_mora_p2_can0_haltech_ht_wideband_unpack(&s, m.buf, m.len);
      ecu.lambda = di_mora_p2_can0_haltech_ht_wideband_wideband1_decode(s.wideband1);
      break;
    }
    case DI_MORA_P2_CAN0_HALTECH_HT_BATTERY_BARO_FRAME_ID: {
      di_mora_p2_can0_haltech_ht_battery_baro_t s;
      di_mora_p2_can0_haltech_ht_battery_baro_unpack(&s, m.buf, m.len);
      ecu.battV = di_mora_p2_can0_haltech_ht_battery_baro_battery_voltage_decode(s.battery_voltage);
      break;
    }
    case DI_MORA_P2_CAN0_HALTECH_HT_TEMPS_FRAME_ID: {
      di_mora_p2_can0_haltech_ht_temps_t s;
      di_mora_p2_can0_haltech_ht_temps_unpack(&s, m.buf, m.len);
      ecu.coolantC = di_mora_p2_can0_haltech_ht_temps_coolant_temp_decode(s.coolant_temp);
      ecu.airC = di_mora_p2_can0_haltech_ht_temps_air_temp_decode(s.air_temp);
      ecu.oilC = di_mora_p2_can0_haltech_ht_temps_oil_temp_decode(s.oil_temp);
      break;
    }
    default:
      break;
  }
}

static void decodeCan1(const CAN_message_t& m) {
  const uint32_t now = millis();
  if (m.id >= DI_MORA_P2_CAN1_WHEEL_FAST_FL_FRAME_ID && m.id <= DI_MORA_P2_CAN1_WHEEL_FAST_RR_FRAME_ID) {
    // Same layout for all corners: use the FL unpacker.
    di_mora_p2_can1_wheel_fast_fl_t s;
    di_mora_p2_can1_wheel_fast_fl_unpack(&s, m.buf, m.len);
    Wheel& w = wheels[m.id - DI_MORA_P2_CAN1_WHEEL_FAST_FL_FRAME_ID];
    w.omega = di_mora_p2_can1_wheel_fast_fl_wheel_speed_decode(s.wheel_speed);
    w.lastFastMs = now;
  } else if (m.id >= DI_MORA_P2_CAN1_WHEEL_TYRE_FL_FRAME_ID && m.id <= DI_MORA_P2_CAN1_WHEEL_TYRE_RR_FRAME_ID) {
    di_mora_p2_can1_wheel_tyre_fl_t s;
    di_mora_p2_can1_wheel_tyre_fl_unpack(&s, m.buf, m.len);
    wheels[m.id - DI_MORA_P2_CAN1_WHEEL_TYRE_FL_FRAME_ID].tyreMax =
        di_mora_p2_can1_wheel_tyre_fl_tyre_max_decode(s.tyre_max);
  } else if (m.id == DI_MORA_P2_CAN1_GEAR_STATUS_FRAME_ID) {
    di_mora_p2_can1_gear_status_t s;
    di_mora_p2_can1_gear_status_unpack(&s, m.buf, m.len);
    gear = s.gear;
    gearFault = s.fault_flags;
    gearLastMs = now;
  } else if (m.id == DI_MORA_P2_CAN1_DASH_INPUTS_FRAME_ID) {
    di_mora_p2_can1_dash_inputs_t s;
    di_mora_p2_can1_dash_inputs_unpack(&s, m.buf, m.len);
    dashLastMs = now;
    const bool mark = s.log_marker_request != 0;
    if (mark && !markerPrev) writeMarker(0);
    markerPrev = mark;
  } else if (m.id == DI_MORA_P2_CAN1_GEAR_REQ_FRAME_ID) {
    dashLastMs = now;
  } else if (m.id >= 0x0B0 && m.id <= 0x0BF) {  // reserved ETC range
    etcLastMs = now;
  }
}

static void onCan0(const CAN_message_t& m) {
  logger.log(nowUs(), dimora::BUS_CAN0, m.id, m.buf, m.len);
  tlm.offer(dimora::BUS_CAN0, m.id, m.buf, m.len);
  decodeEcu(m);
  digitalToggleFast(PIN_LED_CAN0);
}

static void onCan1(const CAN_message_t& m) {
  logger.log(nowUs(), dimora::BUS_CAN1, m.id, m.buf, m.len);
  tlm.offer(dimora::BUS_CAN1, m.id, m.buf, m.len);
  decodeCan1(m);
  digitalToggleFast(PIN_LED_CAN1);
}

// ---------------------------------------------------------------- GPS
static void gpsSend(const char* body) {  // body without '$' and checksum
  uint8_t cs = 0;
  for (const char* p = body; *p; ++p) cs ^= (uint8_t)*p;
  char tail[6];
  snprintf(tail, sizeof(tail), "*%02X\r\n", cs);
  Serial2.print('$');
  Serial2.print(body);
  Serial2.print(tail);
}

static void gpsBegin() {
  static uint8_t rxExtra[2048];
  Serial2.addMemoryForRead(rxExtra, sizeof(rxExtra));
  Serial2.begin(CFG_GPS_BAUD);
  pinMode(PIN_GPS_FIX, INPUT);
  pinMode(PIN_GPS_PPS, INPUT);
  delay(100);
  gpsSend("PMTK251,115200");  // MTK3339: switch to 115200 baud
  Serial2.flush();
  delay(100);
  Serial2.begin(115200);
  gpsSend("PMTK314,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0");  // RMC + GGA only
  gpsSend("PMTK220,100");                                     // 10 Hz
}

static float frontWheelSpeedMps() {
  return 0.5f * (wheels[0].omega + wheels[1].omega) * ekf.p.wheel_radius;
}

static void publishGpsEpoch() {
  uint8_t buf[8];
  di_mora_p2_can1_gps_pos_t pos;
  pos.latitude = (int32_t)lround(fix.lat_deg * 1e7);
  pos.longitude = (int32_t)lround(fix.lon_deg * 1e7);
  di_mora_p2_can1_gps_pos_pack(buf, &pos, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_GPS_POS_FRAME_ID, buf, 8);

  di_mora_p2_can1_gps_vel_t vel;
  vel.speed_over_ground = di_mora_p2_can1_gps_vel_speed_over_ground_encode(fix.speed_mps);
  vel.course_over_ground = di_mora_p2_can1_gps_vel_course_over_ground_encode(fix.course_deg);
  vel.fix_quality = fix.quality;
  vel.num_satellites = fix.num_sats;
  vel.hdop = di_mora_p2_can1_gps_vel_hdop_encode(fix.hdop > 25.5f ? 25.5f : fix.hdop);
  vel.counter = cGps++;
  di_mora_p2_can1_gps_vel_pack(buf, &vel, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_GPS_VEL_FRAME_ID, buf, 8);

  if (fix.quality == 0 || !fix.rmc_valid) return;
  if (!localFrame.valid) localFrame.setOrigin(fix.lat_deg, fix.lon_deg);
  double gx, gy;
  localFrame.toLocal(fix.lat_deg, fix.lon_deg, &gx, &gy);
  if (!ekf.initialised) {
    if (fix.hdop > 5.0f) return;
    const double yaw = (fix.speed_mps > ekf.p.min_course_speed) ? dimora::courseToYaw(fix.course_deg)
                                                                 : dimora::courseToYaw(imuHeadingDeg);
    ekf.init((float)gx, (float)gy, (float)yaw, frontWheelSpeedMps());
  } else {
    // Same order as dimora_daq.ekf / sim.py: position, speed, course.
    ekf.updateGpsPosition((float)gx, (float)gy, fix.hdop);
    ekf.updateGpsSpeed(fix.speed_mps);
    ekf.updateGpsCourse((float)dimora::courseToYaw(fix.course_deg), fix.speed_mps);
  }
  lastGpsMs = millis();
}

static void serviceGps() {
  while (Serial2.available()) {
    const dimora::NmeaParser::Sentence s = nmea.feed((char)Serial2.read(), fix);
    if (s == dimora::NmeaParser::GGA) ggaUtc = fix.utc_ms_of_day;
    if (s == dimora::NmeaParser::RMC) rmcUtc = fix.utc_ms_of_day;
    // One epoch = GGA and RMC with the same UTC time.
    if (s != dimora::NmeaParser::NONE && ggaUtc == rmcUtc && ggaUtc != publishedUtc) {
      publishedUtc = ggaUtc;
      publishGpsEpoch();
    }
  }
}

// ---------------------------------------------------------------- IMU + EKF (100 Hz)
static void imuTick(float dt) {
  if (!imuOk) return;
  const imu::Vector<3> acc = bno.getVector(Adafruit_BNO055::VECTOR_ACCELEROMETER);  // m/s^2
  const imu::Vector<3> lin = bno.getVector(Adafruit_BNO055::VECTOR_LINEARACCEL);    // gravity removed
  const imu::Vector<3> gyr = bno.getVector(Adafruit_BNO055::VECTOR_GYROSCOPE);      // deg/s
  const float d2r = (float)(dimora::PI_D / 180.0);
  float a[3], l[3], g[3];
  for (int i = 0; i < 3; ++i) {
    a[i] = IMU_SIGN[i] * (float)acc[IMU_AXIS[i]];
    l[i] = IMU_SIGN[i] * (float)lin[IMU_AXIS[i]];
    g[i] = IMU_SIGN[i] * (float)gyr[IMU_AXIS[i]] * d2r;
  }
  axLin = l[0];
  gzRad = g[2];

  uint8_t buf[8];
  di_mora_p2_can1_imu_accel_t ma;
  ma.accel_x = di_mora_p2_can1_imu_accel_accel_x_encode(a[0]);
  ma.accel_y = di_mora_p2_can1_imu_accel_accel_y_encode(a[1]);
  ma.accel_z = di_mora_p2_can1_imu_accel_accel_z_encode(a[2]);
  ma.counter = cAccel++;
  uint8_t sys, gc, ac, mc;
  bno.getCalibration(&sys, &gc, &ac, &mc);
  ma.calib_status = (uint8_t)((sys << 6) | (gc << 4) | (ac << 2) | mc);
  di_mora_p2_can1_imu_accel_pack(buf, &ma, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_IMU_ACCEL_FRAME_ID, buf, 8);

  di_mora_p2_can1_imu_gyro_t mg = {};
  mg.gyro_x = di_mora_p2_can1_imu_gyro_gyro_x_encode(g[0]);
  mg.gyro_y = di_mora_p2_can1_imu_gyro_gyro_y_encode(g[1]);
  mg.gyro_z = di_mora_p2_can1_imu_gyro_gyro_z_encode(g[2]);
  mg.counter = cGyro++;
  di_mora_p2_can1_imu_gyro_pack(buf, &mg, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_IMU_GYRO_FRAME_ID, buf, 8);

  // EKF: predict with IMU, then front wheel speed if both nodes are fresh.
  ekf.predict(axLin, gzRad, dt);
  const uint32_t now = millis();
  if (now - wheels[0].lastFastMs < 50 && now - wheels[1].lastFastMs < 50)
    ekf.updateWheelSpeed(wheels[0].omega, wheels[1].omega);
}

static void eulerTick() {
  if (!imuOk) return;
  const imu::Vector<3> e = bno.getVector(Adafruit_BNO055::VECTOR_EULER);  // heading, roll, pitch (deg)
  imuHeadingDeg = (float)e.x();
  imuRollDeg = (float)e.y();
  imuPitchDeg = (float)e.z();
  di_mora_p2_can1_imu_euler_t m;
  m.heading = di_mora_p2_can1_imu_euler_heading_encode(imuHeadingDeg);
  m.roll = di_mora_p2_can1_imu_euler_roll_encode(imuRollDeg);
  m.pitch = di_mora_p2_can1_imu_euler_pitch_encode(imuPitchDeg);
  uint8_t buf[8];
  di_mora_p2_can1_imu_euler_pack(buf, &m, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_IMU_EULER_FRAME_ID, buf, 6);
}

static uint8_t ekfStatus() {
  if (!ekf.initialised) return 0;
  return (millis() - lastGpsMs > 2000) ? 2 : 1;
}

static void sendState() {
  uint8_t buf[8];
  di_mora_p2_can1_state_pos_t p;
  p.pos_x = (int32_t)lroundf(ekf.x[dimora::Ekf::PX] * 1000.0f);
  p.pos_y = (int32_t)lroundf(ekf.x[dimora::Ekf::PY] * 1000.0f);
  di_mora_p2_can1_state_pos_pack(buf, &p, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_STATE_POS_FRAME_ID, buf, 8);

  di_mora_p2_can1_state_vel_t v;
  v.speed = di_mora_p2_can1_state_vel_speed_encode(ekf.x[dimora::Ekf::V]);
  v.yaw = di_mora_p2_can1_state_vel_yaw_encode(ekf.x[dimora::Ekf::PSI]);
  v.yaw_rate = di_mora_p2_can1_state_vel_yaw_rate_encode(gzRad - ekf.x[dimora::Ekf::BG]);
  v.accel_long = di_mora_p2_can1_state_vel_accel_long_encode(axLin - ekf.x[dimora::Ekf::BA]);
  di_mora_p2_can1_state_vel_pack(buf, &v, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_STATE_VEL_FRAME_ID, buf, 8);
}

static void sendStateQual() {
  di_mora_p2_can1_state_qual_t q;
  const float ps = ekf.posStd();
  q.pos_std = di_mora_p2_can1_state_qual_pos_std_encode(ps > 65.0f ? 65.0f : ps);
  const float ys = sqrtf(ekf.P[dimora::Ekf::PSI][dimora::Ekf::PSI]);
  q.yaw_std = di_mora_p2_can1_state_qual_yaw_std_encode(ys > 6.5f ? 6.5f : ys);
  q.gyro_bias = di_mora_p2_can1_state_qual_gyro_bias_encode(ekf.x[dimora::Ekf::BG]);
  q.accel_bias = di_mora_p2_can1_state_qual_accel_bias_encode(constrain(ekf.x[dimora::Ekf::BA], -1.27f, 1.27f));
  q.ekf_status = ekfStatus();
  const uint32_t r = ekf.rejects - rejectsAtLastQual;
  rejectsAtLastQual = ekf.rejects;
  q.reject_count = (uint8_t)(r > 15 ? 15 : r);
  uint8_t buf[8];
  di_mora_p2_can1_state_qual_pack(buf, &q, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_STATE_QUAL_FRAME_ID, buf, 8);
}

// ---------------------------------------------------------------- status, power, dash
static uint8_t nodesAlive() {
  const uint32_t now = millis();
  uint8_t b = 0;
  for (int i = 0; i < 4; ++i)
    if (now - wheels[i].lastFastMs < 500) b |= (uint8_t)(1 << i);
  if (now - dashLastMs < 500) b |= 0x10;
  if (now - gearLastMs < 500) b |= 0x20;
  if (now - etcLastMs < 500) b |= 0x40;
  if (now - ecu.lastMs < 500) b |= 0x80;
  return b;
}

static void sendStatus() {
  di_mora_p2_can1_mcb_status_t s = {};
  s.uptime = millis();
  s.log_state = (uint8_t)logger.state();
  s.ekf_status = ekfStatus();
  s.telemetry_on = tlm.enabled();
  s.gps_fix_quality = fix.quality > 15 ? 15 : fix.quality;
  s.nodes_alive = nodesAlive();
  s.counter = cStatus++;
  uint8_t buf[8];
  di_mora_p2_can1_mcb_status_pack(buf, &s, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_MCB_STATUS_FRAME_ID, buf, 8);
}

static float adcVolts(uint8_t pin) { return (float)analogRead(pin) * 3.3f / 4095.0f; }

static void powerTick() {
  // 20 Hz with a light IIR; the ADC already averages 8 samples in hardware.
  const float k = 0.3f;
  battV += k * (dimora::batteryVolts(adcVolts(PIN_ADC_VBAT)) - battV);
  altA += k * (dimora::acs713Amps(adcVolts(PIN_ADC_ALT_CURRENT)) - altA);
  totA += k * (dimora::acs713Amps(adcVolts(PIN_ADC_TOT_CURRENT)) - totA);

  const uint32_t now = millis();
  const bool ecuFresh = now - ecu.lastMs < 500;
  if (!altCut) {
    if (ecuFresh && ecu.tps > ALT_CUT_TPS_ON && battV > ALT_CUT_MIN_VBAT) {
      altCut = true;
      altCutSinceMs = now;
    }
  } else if (!ecuFresh || ecu.tps < ALT_CUT_TPS_OFF || battV < ALT_CUT_ABORT_VBAT ||
             now - altCutSinceMs > ALT_CUT_MAX_MS) {
    altCut = false;
  }
  digitalWrite(PIN_ALT_CUT, altCut ? HIGH : LOW);
  powerMode = altCut ? 1 : (battV < BATTERY_LOW_V ? 2 : 0);

  di_mora_p2_can1_power_status_t p = {};
  p.battery_voltage = di_mora_p2_can1_power_status_battery_voltage_encode(battV);
  p.alternator_current = di_mora_p2_can1_power_status_alternator_current_encode(altA);
  p.total_current = di_mora_p2_can1_power_status_total_current_encode(totA);
  p.power_mode = powerMode;
  p.counter = cPower++;
  uint8_t buf[8];
  di_mora_p2_can1_power_status_pack(buf, &p, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_POWER_STATUS_FRAME_ID, buf, 8);
}

static uint8_t shiftLights(float rpm) {
  if (rpm >= LIMITER_FLASH_RPM) return 15;
  if (rpm < SHIFT_LIGHT_START_RPM) return 0;
  const float f = (rpm - SHIFT_LIGHT_START_RPM) / (SHIFT_LIGHT_FULL_RPM - SHIFT_LIGHT_START_RPM);
  const int n = 1 + (int)(f * 7.0f);
  return (uint8_t)(n > 8 ? 8 : n);
}

static void dashTick() {
  const uint32_t now = millis();
  const bool ecuFresh = now - ecu.lastMs < 500;
  uint8_t warn = 0;
  if (ecuFresh && ecu.coolantC > COOLANT_HOT_C) warn |= 0x01;
  if (ecuFresh && ecu.rpm > 3000 && ecu.oilKpa < OIL_PRESSURE_LOW_KPA) warn |= 0x02;
  if (battV < BATTERY_LOW_V) warn |= 0x04;
  if (logger.state() != SdLogger::LOGGING) warn |= 0x08;
  if ((nodesAlive() & 0x0F) != 0x0F) warn |= 0x10;
  if (fix.quality == 0) warn |= 0x20;
  if (!ecuFresh) warn |= 0x40;
  if (gearFault) warn |= 0x80;

  di_mora_p2_can1_dash_display_t d = {};
  d.engine_speed = (uint16_t)constrain(ecu.rpm, 0.0f, 65535.0f);
  d.gear = gear;
  d.shift_lights = shiftLights(ecu.rpm);
  d.coolant_temp = di_mora_p2_can1_dash_display_coolant_temp_encode(constrain(ecu.coolantC, -40.0f, 215.0f));
  d.oil_pressure = di_mora_p2_can1_dash_display_oil_pressure_encode(constrain(ecu.oilKpa / 100.0f, 0.0f, 12.75f));
  d.battery_voltage = di_mora_p2_can1_dash_display_battery_voltage_encode(constrain(battV, 0.0f, 25.5f));
  d.warning_flags = warn;
  d.counter = cDash++;
  uint8_t buf[8];
  di_mora_p2_can1_dash_display_pack(buf, &d, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_DASH_DISPLAY_FRAME_ID, buf, 8);
}

static void dash2Tick() {
  float tmax = -40;
  for (int i = 0; i < 4; ++i) tmax = max(tmax, wheels[i].tyreMax);
  di_mora_p2_can1_dash_display2_t d = {};
  d.vehicle_speed = di_mora_p2_can1_dash_display2_vehicle_speed_encode(max(0.0f, ekf.x[dimora::Ekf::V] * 3.6f));
  d.lambda = di_mora_p2_can1_dash_display2_lambda_encode(constrain(ecu.lambda, 0.0f, 2.55f));
  d.throttle_position = di_mora_p2_can1_dash_display2_throttle_position_encode(constrain(ecu.tps, 0.0f, 100.0f));
  d.air_temp = di_mora_p2_can1_dash_display2_air_temp_encode(constrain(ecu.airC, -40.0f, 215.0f));
  d.oil_temp = di_mora_p2_can1_dash_display2_oil_temp_encode(constrain(ecu.oilC, -40.0f, 215.0f));
  d.tyre_temp_max = di_mora_p2_can1_dash_display2_tyre_temp_max_encode(constrain(tmax, -40.0f, 215.0f));
  d.counter = cDash2++;
  uint8_t buf[8];
  di_mora_p2_can1_dash_display2_pack(buf, &d, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_DASH_DISPLAY2_FRAME_ID, buf, 8);
}

static void gpsTimeTick() {
  if (fix.gga_count == 0) return;
  di_mora_p2_can1_gps_time_t t = {};
  t.utc_time_of_day = fix.utc_ms_of_day;
  t.days_since2000 = fix.days_since_2000;
  t.altitude_msl = di_mora_p2_can1_gps_time_altitude_msl_encode(fix.alt_msl_m);
  uint8_t buf[8];
  di_mora_p2_can1_gps_time_pack(buf, &t, sizeof(buf));
  sendCan1(DI_MORA_P2_CAN1_GPS_TIME_FRAME_ID, buf, 8);
}

// ---------------------------------------------------------------- setup / loop
void setup() {
  pinMode(PIN_LED_HEARTBEAT, OUTPUT);
  pinMode(PIN_LED_CAN0, OUTPUT);
  pinMode(PIN_LED_CAN1, OUTPUT);
  pinMode(PIN_LED_LOG, OUTPUT);
  pinMode(PIN_ALT_CUT, OUTPUT);
  digitalWrite(PIN_ALT_CUT, LOW);
  pinMode(PIN_CAN0_RS, OUTPUT);
  pinMode(PIN_CAN1_RS, OUTPUT);
  digitalWrite(PIN_CAN0_RS, LOW);  // transceivers in high-speed mode
  digitalWrite(PIN_CAN1_RS, LOW);
  pinMode(PIN_IMU_RST, OUTPUT);
  digitalWrite(PIN_IMU_RST, HIGH);
  pinMode(PIN_IMU_INT, INPUT);
  Serial.begin(115200);

  analogReadResolution(CFG_ADC_BITS);
  analogReadAveraging(8);

  can0.begin();
  can0.setBaudRate(CFG_CAN0_BITRATE);
  can0.setTX(ALT);  // pins 29/30
  can0.setRX(ALT);
  can0.enableFIFO();
  can0.enableFIFOInterrupt();
  can0.onReceive(onCan0);

  can1.begin();
  can1.setBaudRate(CFG_CAN1_BITRATE);  // pins 33/34 are FlexCAN1's default
  can1.enableFIFO();
  can1.enableFIFOInterrupt();
  can1.onReceive(onCan1);

  Wire.setSDA(PIN_IMU_SDA);
  Wire.setSCL(PIN_IMU_SCL);
  Wire.begin();
  imuOk = bno.begin(OPERATION_MODE_NDOF);
  if (imuOk) bno.setExtCrystalUse(true);
  Wire.setClock(400000);

  gpsBegin();
  logger.begin(FW_VERSION);
  tlm.begin(Serial1, CFG_XTEND_BAUD, PIN_XTEND_SHDN);
  tlm.text("DI-MORA P2 MCB " FW_VERSION " (2026 reconstruction)");
  writeMarker(2);

  battV = dimora::batteryVolts(adcVolts(PIN_ADC_VBAT));
  Serial.printf("DI-MORA P2 main board %s: IMU=%d SD=%d log=%u\n", FW_VERSION, imuOk, (int)logger.state(),
                logger.fileIndex());
}

void loop() {
  static uint32_t lastImuUs = micros();
  static elapsedMillis tEuler, tState, tQual, tStatus, tPower, tDash, tDash2, tGpsTime, tLed;

  can0.events();
  can1.events();
  serviceGps();

  const uint32_t nowU = micros();
  if (nowU - lastImuUs >= 10000) {  // 100 Hz
    const float dt = (float)(nowU - lastImuUs) * 1e-6f;
    lastImuUs = nowU;
    imuTick(dt > 0.05f ? 0.05f : dt);
  }
  if (tEuler >= 20) { tEuler = 0; eulerTick(); }
  if (tState >= 20) { tState = 0; if (ekf.initialised) sendState(); }
  if (tQual >= 100) { tQual = 0; sendStateQual(); }
  if (tStatus >= 100) { tStatus = 0; sendStatus(); }
  if (tPower >= 50) { tPower = 0; powerTick(); }
  if (tDash >= 50) { tDash = 0; dashTick(); }
  if (tDash2 >= 100) { tDash2 = 0; dash2Tick(); }
  if (tGpsTime >= 1000) { tGpsTime = 0; gpsTimeTick(); }

  logger.service();
  tlm.service(millis());

  if (tLed >= 500) {
    tLed = 0;
    digitalToggleFast(PIN_LED_HEARTBEAT);
    digitalWrite(PIN_LED_LOG, logger.state() == SdLogger::LOGGING ? HIGH : LOW);
  }
}
