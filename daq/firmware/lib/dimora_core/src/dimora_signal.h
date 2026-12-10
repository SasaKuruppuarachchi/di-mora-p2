// DI-MORA P2 DAQ -- small signal-processing helpers shared by the nodes (2026 reconstruction).
//
// Plain C++11, no Arduino dependency, host-testable. Mirrored in
// daq/software/src/dimora_daq/signal.py where the PC side needs the same maths.
#pragma once
#include <math.h>
#include <stdint.h>

namespace dimora {

static const double PI_D = 3.14159265358979323846;

// ---------------------------------------------------------------- geo
// Equirectangular projection about an origin. Good to a few mm over a 2 km site.
struct LocalFrame {
  double lat0 = 0, lon0 = 0, coslat0 = 1;
  bool valid = false;
  static constexpr double R_EARTH = 6378137.0;
  void setOrigin(double lat, double lon) {
    lat0 = lat; lon0 = lon; coslat0 = cos(lat * PI_D / 180.0); valid = true;
  }
  void toLocal(double lat, double lon, double* x_east, double* y_north) const {
    *x_east = (lon - lon0) * PI_D / 180.0 * R_EARTH * coslat0;
    *y_north = (lat - lat0) * PI_D / 180.0 * R_EARTH;
  }
};

// GPS course / compass heading (deg, clockwise from north) -> yaw (rad, CCW from east).
inline double courseToYaw(double course_deg) {
  double y = PI_D / 2.0 - course_deg * PI_D / 180.0;
  while (y > PI_D) y -= 2 * PI_D;
  while (y <= -PI_D) y += 2 * PI_D;
  return y;
}

// ---------------------------------------------------------------- biquad
// 2nd-order Butterworth low-pass (bilinear transform, prewarped), direct form I.
class Biquad {
 public:
  Biquad() {}
  Biquad(float fc, float fs) { design(fc, fs); }
  void design(float fc, float fs) {
    const float K = tanf((float)PI_D * fc / fs);
    const float Q = 0.70710678f;
    const float norm = 1.0f / (1.0f + K / Q + K * K);
    b0_ = K * K * norm; b1_ = 2.0f * b0_; b2_ = b0_;
    a1_ = 2.0f * (K * K - 1.0f) * norm;
    a2_ = (1.0f - K / Q + K * K) * norm;
  }
  void prime(float x) { x1_ = x2_ = y1_ = y2_ = x; primed_ = true; }
  float step(float x) {
    if (!primed_) prime(x);
    const float y = b0_ * x + b1_ * x1_ + b2_ * x2_ - a1_ * y1_ - a2_ * y2_;
    x2_ = x1_; x1_ = x; y2_ = y1_; y1_ = y;
    return y;
  }
 private:
  float b0_ = 1, b1_ = 0, b2_ = 0, a1_ = 0, a2_ = 0;
  float x1_ = 0, x2_ = 0, y1_ = 0, y2_ = 0;
  bool primed_ = false;
};

// ---------------------------------------------------------------- wheel speed
// Period-based speed from Hall-sensor edges on a trigger wheel with `teeth` teeth.
// edge() is called from the ISR (with the edge time in us); speed() from the loop
// with interrupts briefly disabled around the call.
class HallSpeed {
 public:
  explicit HallSpeed(uint8_t teeth = 12, uint32_t window_us = 20000, uint32_t timeout_us = 500000,
                     uint32_t min_period_us = 150)
      : teeth_(teeth), window_us_(window_us), timeout_us_(timeout_us), min_period_us_(min_period_us) {}

  void edge(uint32_t t_us) {
    if (count_ > 0 && (uint32_t)(t_us - ring_[(head_ + N - 1) % N]) < min_period_us_) {
      ++glitches_;  // faster than physically possible: noise
      return;
    }
    ring_[head_] = t_us;
    head_ = (head_ + 1) % N;
    if (count_ < N) ++count_;
  }

  // Wheel angular speed in rad/s at time now_us. Returns 0 after the timeout.
  float speed(uint32_t now_us) const {
    if (count_ < 2) return 0.0f;
    const uint32_t t_last = ring_[(head_ + N - 1) % N];
    const uint32_t since = now_us - t_last;
    if (since > timeout_us_) return 0.0f;
    // Oldest edge still inside the averaging window (at least the previous edge).
    uint8_t k = 1;
    uint32_t span = t_last - ring_[(head_ + N - 2) % N];
    while (k + 1 < count_) {
      const uint32_t s = t_last - ring_[(head_ + N - 2 - k) % N];
      if (s > window_us_) break;
      ++k;
      span = s;
    }
    const float rad_per_edge = 2.0f * (float)PI_D / (float)teeth_;
    float w = rad_per_edge * (float)k / ((float)span * 1e-6f);
    // Decelerating with no new edge: the true speed is at most one tooth per `since`.
    const float bound = rad_per_edge / ((float)since * 1e-6f);
    if (since > span / k && bound < w) w = bound;
    return w;
  }

  uint32_t glitches() const { return glitches_; }

 private:
  static const uint8_t N = 32;
  uint8_t teeth_;
  uint32_t window_us_, timeout_us_, min_period_us_;
  uint32_t ring_[N] = {0};
  uint8_t head_ = 0, count_ = 0;
  uint32_t glitches_ = 0;
};

// ---------------------------------------------------------------- tyre bands
// AMG88 Grid-EYE 8x8 grid (row-major, pixels[row*8 + col], deg C; AMG8834 on the 2026 build, object
// range -20..100 C, so saturated at 99.5 C; the 2018 AMG8833 read 0..80 C: pass 79.5f for it). Columns span the tread
// laterally; rows run around the circumference. The tread is split into thirds.
struct TyreBands {
  float inner, middle, outer, max;
  bool saturated;
};

// inboard_is_col0: true when column 0 looks at the inboard shoulder (right-hand
// corners with the 2026 mirror-image bracket), false for left-hand corners.
inline TyreBands tyreBands(const float* px, bool inboard_is_col0, int row_first = 2, int row_last = 5,
                           int col_first = 0, int col_last = 7, float saturation_c = 99.5f) {
  float colmean[8] = {0};
  TyreBands b;
  b.max = -100.0f;
  b.saturated = false;
  const int nrows = row_last - row_first + 1;
  for (int c = col_first; c <= col_last; ++c) {
    float acc = 0;
    for (int r = row_first; r <= row_last; ++r) {
      const float t = px[r * 8 + c];
      acc += t;
      if (t > b.max) b.max = t;
      if (t >= saturation_c) b.saturated = true;
    }
    colmean[c] = acc / (float)nrows;
  }
  const int ncol = col_last - col_first + 1;
  const int edge = (ncol + 1) / 3;  // 8 cols -> 3 | 2 | 3
  float a = 0, m = 0, z = 0;
  int na = 0, nm = 0, nz = 0;
  for (int i = 0; i < ncol; ++i) {
    const float v = colmean[col_first + i];
    if (i < edge) { a += v; ++na; }
    else if (i >= ncol - edge) { z += v; ++nz; }
    else { m += v; ++nm; }
  }
  a /= (float)na; z /= (float)nz; m = nm ? m / (float)nm : 0.5f * (a + z);
  b.inner = inboard_is_col0 ? a : z;
  b.outer = inboard_is_col0 ? z : a;
  b.middle = m;
  return b;
}

// ---------------------------------------------------------------- power sensing
// ACS713-30A (5 V supply, 0.5 V at 0 A, 133 mV/A) through a 10k/20k divider
// (V_pin = 2/3 V_sensor). See pinmap.yaml ADC_ALT_CURRENT.
inline float acs713Amps(float v_pin) { return (v_pin * 1.5f - 0.5f) / 0.133f; }
// 12 V battery through 47k/10k.
inline float batteryVolts(float v_pin) { return v_pin * 5.7f; }

}  // namespace dimora
