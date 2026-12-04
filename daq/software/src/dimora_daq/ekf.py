"""Planar vehicle EKF (GPS + IMU + wheel speed) -- Python reference implementation.

Line-for-line twin of firmware/lib/dimora_core/src/dimora_ekf.h. The test
tests/test_firmware_equivalence.py compiles the C++ header with g++ and checks
the two produce the same state on the same input.

State x = [px, py, psi, v, bg, ba]; frame: x east, y north, psi CCW from east.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

PX, PY, PSI, V, BG, BA = range(6)
N = 6


@dataclass
class EkfParams:
    q_pos: float = 0.05
    sigma_gyro: float = 0.005
    sigma_accel: float = 0.2
    sigma_bg: float = 1e-4
    sigma_ba: float = 2e-3
    gps_uere: float = 1.2
    gps_min_sigma: float = 0.3
    sigma_gps_speed: float = 0.15
    sigma_gps_course: float = 0.05
    min_course_speed: float = 5.0
    sigma_wheel_speed: float = 0.15
    wheel_radius: float = 0.2286
    wheel_mismatch: float = 0.08
    gate_1dof: float = 10.83
    gate_2dof: float = 13.82
    p0_pos: float = 4.0
    p0_psi: float = 0.3
    p0_v: float = 1.0
    p0_bg: float = 4e-4
    p0_ba: float = 0.04


def wrap(a: float) -> float:
    while a > math.pi:
        a -= 2 * math.pi
    while a <= -math.pi:
        a += 2 * math.pi
    return a


class Ekf:
    def __init__(self, params: EkfParams | None = None):
        self.p = params or EkfParams()
        self.reset()

    def reset(self):
        self.x = np.zeros(N)
        self.P = np.zeros((N, N))
        self.initialised = False
        self.rejects = 0

    def init(self, px: float, py: float, psi: float, v: float):
        self.reset()
        p = self.p
        self.x[:] = [px, py, wrap(psi), v, 0.0, 0.0]
        self.P = np.diag([p.p0_pos, p.p0_pos, p.p0_psi, p.p0_v, p.p0_bg, p.p0_ba]).astype(float)
        self.initialised = True

    # ------------------------------------------------------------ time update
    def predict(self, ax: float, wz: float, dt: float):
        if not self.initialised or dt <= 0:
            return
        x, p = self.x, self.p
        c, s, v = math.cos(x[PSI]), math.sin(x[PSI]), x[V]
        x[PX] += v * c * dt
        x[PY] += v * s * dt
        x[PSI] = wrap(x[PSI] + (wz - x[BG]) * dt)
        x[V] += (ax - x[BA]) * dt
        F = np.eye(N)
        F[PX, PSI] = -v * s * dt
        F[PX, V] = c * dt
        F[PY, PSI] = v * c * dt
        F[PY, V] = s * dt
        F[PSI, BG] = -dt
        F[V, BA] = -dt
        self.P = F @ self.P @ F.T
        self.P[PX, PX] += p.q_pos * dt
        self.P[PY, PY] += p.q_pos * dt
        self.P[PSI, PSI] += p.sigma_gyro ** 2 * dt
        self.P[V, V] += p.sigma_accel ** 2 * dt
        self.P[BG, BG] += p.sigma_bg ** 2 * dt
        self.P[BA, BA] += p.sigma_ba ** 2 * dt
        self._symmetrise()

    # ------------------------------------------------------------ measurements
    def update_gps_position(self, gx: float, gy: float, hdop: float) -> bool:
        if not self.initialised:
            return False
        sig = max(self.p.gps_min_sigma, self.p.gps_uere * hdop)
        r = sig * sig
        P = self.P
        y0, y1 = gx - self.x[PX], gy - self.x[PY]
        s00, s01, s11 = P[PX, PX] + r, P[PX, PY], P[PY, PY] + r
        det = s00 * s11 - s01 * s01
        if det <= 0:
            return False
        d2 = (s11 * y0 * y0 - 2 * s01 * y0 * y1 + s00 * y1 * y1) / det
        if d2 > self.p.gate_2dof:
            self.rejects += 1
            return False
        self._scalar_update(PX, gx - self.x[PX], r)
        self._scalar_update(PY, gy - self.x[PY], r)
        return True

    def update_gps_speed(self, speed: float) -> bool:
        if not self.initialised:
            return False
        return self._gated(V, speed - self.x[V], self.p.sigma_gps_speed ** 2)

    def update_gps_course(self, yaw: float, speed: float) -> bool:
        if not self.initialised or speed < self.p.min_course_speed:
            return False
        return self._gated(PSI, wrap(yaw - self.x[PSI]), self.p.sigma_gps_course ** 2)

    def update_wheel_speed(self, omega_fl: float, omega_fr: float) -> bool:
        if not self.initialised:
            return False
        vl, vr = omega_fl * self.p.wheel_radius, omega_fr * self.p.wheel_radius
        vm = 0.5 * (vl + vr)
        if abs(vl - vr) > self.p.wheel_mismatch * vm + 1.0:
            self.rejects += 1
            return False
        return self._gated(V, vm - self.x[V], self.p.sigma_wheel_speed ** 2)

    def pos_std(self) -> float:
        return math.sqrt(max(self.P[PX, PX], self.P[PY, PY]))

    # ------------------------------------------------------------ internals
    def _gated(self, i: int, innov: float, r: float) -> bool:
        S = self.P[i, i] + r
        if innov * innov / S > self.p.gate_1dof:
            self.rejects += 1
            return False
        self._scalar_update(i, innov, r)
        return True

    def _scalar_update(self, i: int, innov: float, r: float):
        S = self.P[i, i] + r
        K = self.P[:, i] / S
        Pi = self.P[i, :].copy()
        self.x += K * innov
        self.x[PSI] = wrap(self.x[PSI])
        self.P -= np.outer(K, Pi)
        self._symmetrise()

    def _symmetrise(self):
        P = self.P
        d = np.diag(P).copy()
        d[d < 1e-9] = 1e-9
        np.fill_diagonal(P, d)
        self.P = 0.5 * (P + P.T)
