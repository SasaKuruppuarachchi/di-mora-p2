// DI-MORA P2 DAQ -- planar vehicle EKF: GPS + IMU + wheel speed (2026 reconstruction).
//
// The 2018 main-board code is lost. This filter reconstructs the *intent* stated
// by the owner ("EKF-based state estimation from GPS + IMU + wheel speed"). It is
// mirrored line-for-line by daq/software/src/dimora_daq/ekf.py, and a pytest test
// compiles this header with g++ and checks both give the same answer.
//
// Frame: local tangent plane, x = east, y = north (metres), yaw psi measured
// counter-clockwise from east (radians, wrapped to (-pi, pi]).
//
// State  x = [px, py, psi, v, bg, ba]
//   px, py  position (m)          v   longitudinal speed (m/s)
//   psi     yaw (rad)             bg  gyro-z bias (rad/s)    ba  accel-x bias (m/s^2)
// Inputs u = [ax, wz] from the IMU (vehicle-frame longitudinal accel, yaw rate).
// Measurements: GPS position (x, y), GPS speed, GPS course, front wheel speed.
//
// Plain C++11 (no Arduino), templated on the scalar type: float on the Teensy
// 3.6 (single-precision FPU), double in the host equivalence test.
#pragma once
#include <math.h>
#include <stdint.h>

namespace dimora {

template <typename T>
struct EkfParamsT {
  // Process noise (continuous-time densities; Q = diag(q) * dt).
  T q_pos = (T)0.05;      // m^2/s     unmodelled lateral motion / slip
  T sigma_gyro = (T)0.005;   // rad/s/sqrt(Hz)
  T sigma_accel = (T)0.2;    // m/s^2/sqrt(Hz) (includes pitch/grade effects)
  T sigma_bg = (T)1e-4;      // rad/s^2/sqrt(Hz) gyro bias random walk
  T sigma_ba = (T)2e-3;      // m/s^3/sqrt(Hz)  accel bias random walk
  // Measurement noise.
  T gps_uere = (T)1.2;       // m; GPS position sigma = max(gps_min_sigma, uere * HDOP)
  T gps_min_sigma = (T)0.3;  // m
  T sigma_gps_speed = (T)0.15;   // m/s
  T sigma_gps_course = (T)0.05;  // rad (used only above min_course_speed)
  T min_course_speed = (T)5.0;   // m/s
  T sigma_wheel_speed = (T)0.15; // m/s
  T wheel_radius = (T)0.2286;    // m, 10" FS wheel with ~18" tyre (2026 assumption)
  T wheel_mismatch = (T)0.08;    // reject wheel speed if |vFL - vFR| > 0.08 v + 1.0 (lock-up / air)
  // Innovation gates (chi-square, 99.9 %).
  T gate_1dof = (T)10.83;
  T gate_2dof = (T)13.82;
  // Initial covariance.
  T p0_pos = (T)4.0, p0_psi = (T)0.3, p0_v = (T)1.0, p0_bg = (T)4e-4, p0_ba = (T)0.04;
};

template <typename T>
class EkfT {
 public:
  enum { N = 6, PX = 0, PY = 1, PSI = 2, V = 3, BG = 4, BA = 5 };
  typedef EkfParamsT<T> Params;

  Params p;
  T x[N];
  T P[N][N];
  bool initialised = false;
  uint32_t rejects = 0;  // total measurements rejected by the gates

  EkfT() { reset(); }

  void reset() {
    for (int i = 0; i < N; ++i) {
      x[i] = 0;
      for (int j = 0; j < N; ++j) P[i][j] = 0;
    }
    initialised = false;
    rejects = 0;
  }

  void init(T px, T py, T psi, T v) {
    reset();
    x[PX] = px; x[PY] = py; x[PSI] = wrap(psi); x[V] = v;
    P[PX][PX] = p.p0_pos; P[PY][PY] = p.p0_pos; P[PSI][PSI] = p.p0_psi;
    P[V][V] = p.p0_v; P[BG][BG] = p.p0_bg; P[BA][BA] = p.p0_ba;
    initialised = true;
  }

  static T wrap(T a) {
    const T pi = (T)3.14159265358979323846;
    while (a > pi) a -= 2 * pi;
    while (a <= -pi) a += 2 * pi;
    return a;
  }

  // Time update with IMU longitudinal acceleration ax (m/s^2) and yaw rate wz (rad/s).
  void predict(T ax, T wz, T dt) {
    if (!initialised || dt <= 0) return;
    const T c = cos(x[PSI]), s = sin(x[PSI]), v = x[V];
    // State.
    x[PX] += v * c * dt;
    x[PY] += v * s * dt;
    x[PSI] = wrap(x[PSI] + (wz - x[BG]) * dt);
    x[V] += (ax - x[BA]) * dt;
    // Jacobian F = I + dt * A.
    T F[N][N];
    for (int i = 0; i < N; ++i)
      for (int j = 0; j < N; ++j) F[i][j] = (i == j) ? (T)1 : (T)0;
    F[PX][PSI] = -v * s * dt; F[PX][V] = c * dt;
    F[PY][PSI] = v * c * dt;  F[PY][V] = s * dt;
    F[PSI][BG] = -dt;
    F[V][BA] = -dt;
    // P = F P F^T + Q.
    T FP[N][N];
    for (int i = 0; i < N; ++i)
      for (int j = 0; j < N; ++j) {
        T acc = 0;
        for (int k = 0; k < N; ++k) acc += F[i][k] * P[k][j];
        FP[i][j] = acc;
      }
    for (int i = 0; i < N; ++i)
      for (int j = 0; j < N; ++j) {
        T acc = 0;
        for (int k = 0; k < N; ++k) acc += FP[i][k] * F[j][k];
        P[i][j] = acc;
      }
    P[PX][PX] += p.q_pos * dt;
    P[PY][PY] += p.q_pos * dt;
    P[PSI][PSI] += p.sigma_gyro * p.sigma_gyro * dt;
    P[V][V] += p.sigma_accel * p.sigma_accel * dt;
    P[BG][BG] += p.sigma_bg * p.sigma_bg * dt;
    P[BA][BA] += p.sigma_ba * p.sigma_ba * dt;
    symmetrise();
  }

  // GPS position in the local frame; sigma from HDOP. Returns false if gated out.
  bool updateGpsPosition(T gx, T gy, T hdop) {
    if (!initialised) return false;
    T sig = p.gps_uere * hdop;
    if (sig < p.gps_min_sigma) sig = p.gps_min_sigma;
    const T r = sig * sig;
    // Joint 2-dof gate on the innovation.
    const T y0 = gx - x[PX], y1 = gy - x[PY];
    const T s00 = P[PX][PX] + r, s01 = P[PX][PY], s11 = P[PY][PY] + r;
    const T det = s00 * s11 - s01 * s01;
    if (det <= 0) return false;
    const T d2 = (s11 * y0 * y0 - 2 * s01 * y0 * y1 + s00 * y1 * y1) / det;
    if (d2 > p.gate_2dof) { ++rejects; return false; }
    // Sequential scalar updates (exact for diagonal R).
    scalarUpdate(PX, gx - x[PX], r);
    scalarUpdate(PY, gy - x[PY], r);
    return true;
  }

  bool updateGpsSpeed(T speed) {
    if (!initialised) return false;
    return gated(V, speed - x[V], p.sigma_gps_speed * p.sigma_gps_speed);
  }

  // GPS course over ground, already converted to yaw (CCW from east).
  bool updateGpsCourse(T yaw, T speed) {
    if (!initialised || speed < p.min_course_speed) return false;
    return gated(PSI, wrap(yaw - x[PSI]), p.sigma_gps_course * p.sigma_gps_course);
  }

  // Front (undriven) wheel angular speeds in rad/s.
  bool updateWheelSpeed(T omega_fl, T omega_fr) {
    if (!initialised) return false;
    const T vl = omega_fl * p.wheel_radius, vr = omega_fr * p.wheel_radius;
    const T vm = (T)0.5 * (vl + vr);
    if (fabs(vl - vr) > p.wheel_mismatch * vm + (T)1.0) { ++rejects; return false; }
    return gated(V, vm - x[V], p.sigma_wheel_speed * p.sigma_wheel_speed);
  }

  T posStd() const { return sqrt(P[PX][PX] > P[PY][PY] ? P[PX][PX] : P[PY][PY]); }

 private:
  bool gated(int i, T innov, T r) {
    const T S = P[i][i] + r;
    if (innov * innov / S > p.gate_1dof) { ++rejects; return false; }
    scalarUpdate(i, innov, r);
    return true;
  }

  // Measurement z = x[i] + noise (H = unit row). K = P(:,i)/S; P -= K P(i,:).
  void scalarUpdate(int i, T innov, T r) {
    const T S = P[i][i] + r;
    T K[N], Pi[N];
    for (int k = 0; k < N; ++k) { K[k] = P[k][i] / S; Pi[k] = P[i][k]; }
    for (int k = 0; k < N; ++k) x[k] += K[k] * innov;
    x[PSI] = wrap(x[PSI]);
    for (int a = 0; a < N; ++a)
      for (int b = 0; b < N; ++b) P[a][b] -= K[a] * Pi[b];
    symmetrise();
  }

  void symmetrise() {
    for (int i = 0; i < N; ++i) {
      if (P[i][i] < (T)1e-9) P[i][i] = (T)1e-9;
      for (int j = i + 1; j < N; ++j) {
        const T m = (T)0.5 * (P[i][j] + P[j][i]);
        P[i][j] = m; P[j][i] = m;
      }
    }
  }
};

typedef EkfT<float> Ekf;

}  // namespace dimora
