"""Synthetic-lap simulator: noisy DAQ sensors -> EKF -> plots, SD logs and telemetry.

Two layouts:
  circuit  a generic ~1.1 km closed loop (straights, hairpin, chicane, sweepers).
           It is NOT a survey of any real circuit; the default origin is placed
           near Silverstone only so lat/lon values look plausible.
  skidpad  the Formula Student skid-pad figure-8 (centre-line radius 9.125 m,
           two right-hand then two left-hand laps).

Everything here is synthetic (2026). The noise levels are typical datasheet-ish
numbers for a BNO055-class IMU and a 10 Hz single-frequency GPS, not 2018 data.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import dbc
from .ekf import Ekf, EkfParams, PSI, V, BG, BA, PX, PY, wrap
from .geo import LocalFrame, course_to_yaw, yaw_to_course
from .protocol import CanRecord, TELEMETRY_SCHEDULE, TelemetryPacker, write_log

DEFAULT_ORIGIN = (52.0786, -1.0169)
SKIDPAD_R = 9.125  # m, FS skid-pad centre-line radius (15.25 m inner diameter + 3 m lane)
TRACK_WIDTH = 1.2  # m (2026 assumption)
WHEEL_RADIUS = EkfParams().wheel_radius

CIRCUIT_POINTS = np.array([
    (0, 0), (150, 0), (190, 20), (200, 60), (180, 95), (140, 100), (110, 80), (80, 90),
    (70, 130), (100, 160), (160, 170), (220, 150), (260, 180), (250, 240), (180, 260),
    (60, 250), (-20, 220), (-60, 170), (-50, 110), (-60, 60), (-40, 15),
], dtype=float)


# ------------------------------------------------------------------ geometry

def _catmull_rom_closed(pts: np.ndarray, samples_per_seg: int = 200) -> np.ndarray:
    """Centripetal Catmull-Rom through a closed list of points."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        t0 = 0.0
        t1 = t0 + np.linalg.norm(p1 - p0) ** 0.5
        t2 = t1 + np.linalg.norm(p2 - p1) ** 0.5
        t3 = t2 + np.linalg.norm(p3 - p2) ** 0.5
        t = np.linspace(t1, t2, samples_per_seg, endpoint=False)[:, None]
        a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
        a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
        a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
        b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
        b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
        out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    return np.vstack(out)


def _resample(xy: np.ndarray, ds: float, closed: bool):
    if closed:
        xy = np.vstack([xy, xy[:1]])
    seg = np.hypot(*np.diff(xy, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    s_new = np.arange(0, s[-1], ds)
    return np.column_stack([np.interp(s_new, s, xy[:, 0]), np.interp(s_new, s, xy[:, 1])]), s[-1]


def _smooth(a: np.ndarray, n: int, closed: bool) -> np.ndarray:
    if n <= 1:
        return a
    k = np.ones(n) / n
    if closed:
        return np.convolve(np.concatenate([a[-n:], a, a[:n]]), k, mode="same")[n:-n]
    return np.convolve(np.pad(a, n, mode="edge"), k, mode="same")[n:-n]


def circuit_path(ds: float = 0.25):
    """Closed loop: returns (xy, heading, curvature) sampled every ds metres."""
    xy, _ = _resample(_catmull_rom_closed(CIRCUIT_POINTS), ds, closed=True)
    d = np.gradient(np.vstack([xy[-1:], xy, xy[:1]]), axis=0)[1:-1]
    psi = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    dpsi = np.diff(np.concatenate([psi, [psi[0] + 2 * math.pi * round((psi[-1] - psi[0]) / (2 * math.pi))]]))
    kappa = _smooth(dpsi / ds, int(8.0 / ds), closed=True)
    return xy, psi, kappa


def skidpad_path(ds: float = 0.05, approach: float = 20.0):
    """FS skid-pad by integrating a curvature profile. Returns (xy, heading, curvature)."""
    lap = 2 * math.pi * SKIDPAD_R
    lengths = [approach, 2 * lap, 2 * lap, approach]
    kap = [0.0, -1 / SKIDPAD_R, 1 / SKIDPAD_R, 0.0]  # right-hand first (clockwise)
    kappa = np.concatenate([np.full(int(round(L / ds)), k) for L, k in zip(lengths, kap)])
    kappa = _smooth(kappa, int(1.0 / ds), closed=False)
    psi = math.pi / 2 + np.concatenate([[0], np.cumsum(kappa[:-1] * ds)])
    xy = np.column_stack([np.cumsum(np.cos(psi) * ds), np.cumsum(np.sin(psi) * ds)])
    xy -= xy[int(round(approach / ds))]  # crossing point at the origin
    return xy, psi, kappa


def speed_profile(kappa, ds, v_max=26.0, a_lat=13.0, a_acc=7.0, a_dec=14.0, v0=0.0):
    v_lim = np.minimum(v_max, np.sqrt(a_lat / np.maximum(np.abs(kappa), 1e-6)))
    v = v_lim.copy()
    v[0] = min(v0, v_lim[0])
    for i in range(len(v) - 1):
        v[i + 1] = min(v[i + 1], math.sqrt(v[i] ** 2 + 2 * a_acc * ds))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * a_dec * ds))
    return v


@dataclass
class Trajectory:
    t: np.ndarray
    x: np.ndarray
    y: np.ndarray
    psi: np.ndarray       # unwrapped yaw, CCW from east
    v: np.ndarray
    a_long: np.ndarray
    yaw_rate: np.ndarray
    kind: str = "circuit"


def make_trajectory(kind: str = "circuit", laps: int = 2, dt: float = 0.01) -> Trajectory:
    if kind == "circuit":
        ds = 0.25
        xy1, psi1, k1 = circuit_path(ds)
        turn = psi1[-1] - psi1[0] + (psi1[1] - psi1[0])
        xy = np.vstack([xy1] * laps)
        psi = np.concatenate([psi1 + i * turn for i in range(laps)])
        kappa = np.tile(k1, laps)
    elif kind == "skidpad":
        ds = 0.05
        xy, psi, kappa = skidpad_path(ds)
    else:
        raise ValueError(kind)
    v = speed_profile(kappa, ds)
    vm = 0.5 * (v[1:] + v[:-1])
    ts = np.concatenate([[0], np.cumsum(ds / np.maximum(vm, 0.05))])
    t = np.arange(0, ts[-1], dt)
    s_idx = np.interp(t, ts, np.arange(len(ts)))
    i0 = np.floor(s_idx).astype(int).clip(0, len(ts) - 2)
    f = s_idx - i0

    def lerp(a):
        return a[i0] * (1 - f) + a[i0 + 1] * f

    x, y, ps, vv, kk = lerp(xy[:, 0]), lerp(xy[:, 1]), lerp(psi), lerp(v), lerp(kappa)
    a_long = np.gradient(vv, dt)
    return Trajectory(t, x, y, ps, vv, a_long, vv * kk, kind)


# ------------------------------------------------------------------ sensors

@dataclass
class SensorConfig:
    imu_rate: float = 100.0
    gps_rate: float = 10.0
    gyro_noise: float = 0.003     # rad/s per sample
    gyro_bias: float = 0.008      # rad/s
    accel_noise: float = 0.10     # m/s^2 per sample
    accel_bias: float = 0.12      # m/s^2
    gps_sigma: float = 0.9        # m per axis
    gps_hdop: float = 0.9
    gps_speed_sigma: float = 0.10
    wheel_noise_rel: float = 0.005
    wheel_radius_error: float = 0.003  # true rolling radius is 0.3 % larger than assumed
    heading_init_error_deg: float = 8.0
    seed: int = 1


@dataclass
class Sensors:
    t: np.ndarray                      # IMU time base
    ax: np.ndarray
    ay: np.ndarray
    az: np.ndarray
    wz: np.ndarray
    heading_mag_deg: np.ndarray
    wheel_omega: np.ndarray            # (N, 4) rad/s FL FR RL RR
    damper_mm: np.ndarray              # (N, 4)
    tyre_c: np.ndarray                 # (N, 4, 3) inner middle outer
    brake_c: np.ndarray                # (N, 4)
    rpm: np.ndarray
    tps: np.ndarray
    gear: np.ndarray
    gps_idx: np.ndarray                # indices into t with a GPS epoch
    gps_x: np.ndarray
    gps_y: np.ndarray
    gps_speed: np.ndarray
    gps_course_deg: np.ndarray
    gps_hdop: np.ndarray
    cfg: SensorConfig = field(default_factory=SensorConfig)


MT07_GEARS = [2.846, 2.125, 1.632, 1.300, 1.091, 0.964]
PRIMARY, FINAL = 1.925, 40 / 14  # final-drive sprockets are a 2026 assumption


def simulate_sensors(tr: Trajectory, cfg: SensorConfig | None = None) -> Sensors:
    cfg = cfg or SensorConfig()
    rng = np.random.default_rng(cfg.seed)
    n = len(tr.t)
    dt = tr.t[1] - tr.t[0]
    a_lat = tr.v * tr.yaw_rate
    ax = tr.a_long + cfg.accel_bias + rng.normal(0, cfg.accel_noise, n)
    ay = a_lat + rng.normal(0, cfg.accel_noise, n)
    az = 9.81 + rng.normal(0, cfg.accel_noise, n)
    wz = tr.yaw_rate + cfg.gyro_bias + rng.normal(0, cfg.gyro_noise, n)
    heading_mag = yaw_to_course(tr.psi) + cfg.heading_init_error_deg + rng.normal(0, 2.0, n)

    # Wheels: fronts free-rolling, rears with a little traction slip.
    r_true = WHEEL_RADIUS * (1 + cfg.wheel_radius_error)
    half = TRACK_WIDTH / 2
    slip = np.clip(tr.a_long / (9.81 * 1.3) * 0.08, -0.03, 0.12)
    vl, vr = tr.v - tr.yaw_rate * half, tr.v + tr.yaw_rate * half
    omega = np.column_stack([vl, vr, vl * (1 + slip), vr * (1 + slip)]) / r_true
    omega = np.clip(omega * (1 + rng.normal(0, cfg.wheel_noise_rel, omega.shape)), 0, None)

    # Dampers: static + roll + pitch + road noise (mm, positive = bump).
    roll = 1.5 * a_lat                 # mm per m/s^2
    pitch = 1.0 * tr.a_long
    damper = 30 + np.column_stack([roll, -roll, roll, -roll]) * np.array([1, 1, 0.8, 0.8])
    damper += np.column_stack([pitch, pitch, -pitch, -pitch])
    damper += rng.normal(0, 0.3, damper.shape) + 0.8 * np.sin(2 * math.pi * 2.1 * tr.t)[:, None]

    # Tyres: first-order towards a load-dependent target; outer shoulder of the
    # loaded side runs hotter, inner shoulders carry the static camber.
    tyre = np.zeros((n, 4, 3))
    T = np.full((4, 3), 25.0)
    tau = 25.0
    side = np.array([1, -1, 1, -1])  # +1 left corners
    for i in range(n):
        load = 1 + 0.25 * side * a_lat[i] / 9.81
        tgt_mid = 30 + 22 * load * (abs(a_lat[i]) + 0.5 * abs(tr.a_long[i])) / 9.81 + 0.4 * tr.v[i]
        tgt = np.column_stack([tgt_mid + 4, tgt_mid, tgt_mid - 2 + 3 * np.maximum(side * a_lat[i], 0) / 9.81])
        T += (tgt - T) * dt / tau
        tyre[i] = T
    # Brakes: heat with braking power (60 % front), convective cooling.
    brake = np.zeros((n, 4))
    B = np.full(4, 40.0)
    bias = np.array([0.30, 0.30, 0.20, 0.20])
    for i in range(n):
        p_brake = max(0.0, -tr.a_long[i]) * tr.v[i] * 230.0  # W, 230 kg with driver
        B += (bias * p_brake / 900.0 - (B - 25.0) * (0.004 + 0.0015 * tr.v[i])) * dt
        brake[i] = B

    # Engine: pick the highest gear that keeps rpm above 6000, shift at 10 krpm.
    w_rear = 0.5 * (omega[:, 2] + omega[:, 3])
    gear = np.ones(n, dtype=int)
    rpm = np.zeros(n)
    g = 1
    for i in range(n):
        while g < 6 and w_rear[i] * FINAL * PRIMARY * MT07_GEARS[g - 1] * 60 / (2 * math.pi) > 10000:
            g += 1
        while g > 1 and w_rear[i] * FINAL * PRIMARY * MT07_GEARS[g - 2] * 60 / (2 * math.pi) < 7000:
            g -= 1
        gear[i] = g
        rpm[i] = max(1500.0, w_rear[i] * FINAL * PRIMARY * MT07_GEARS[g - 1] * 60 / (2 * math.pi))
    tps = np.clip(tr.a_long / 7.0 * 100, 0, 100)

    # GPS at 10 Hz.
    step = int(round(cfg.imu_rate / cfg.gps_rate))
    gi = np.arange(step, n, step)
    m = len(gi)
    gx = tr.x[gi] + rng.normal(0, cfg.gps_sigma, m)
    gy = tr.y[gi] + rng.normal(0, cfg.gps_sigma, m)
    gspd = np.clip(tr.v[gi] + rng.normal(0, cfg.gps_speed_sigma, m), 0, None)
    course_sigma = 0.02 + cfg.gps_speed_sigma / np.maximum(tr.v[gi], 1.0)
    gcourse = yaw_to_course(tr.psi[gi] + rng.normal(0, 1, m) * course_sigma)
    return Sensors(tr.t, ax, ay, az, wz, heading_mag, omega, damper, tyre, brake, rpm, tps, gear,
                   gi, gx, gy, gspd, gcourse, np.full(m, cfg.gps_hdop), cfg)


# ------------------------------------------------------------------ EKF driver

def ekf_events(s: Sensors):
    """Serialise the sensor stream in firmware order:

    every IMU tick: ('I', ax, wz, dt) then ('W', w_fl, w_fr);
    every GPS epoch: ('N', gx, gy, yaw0, v0) the first time (init), then
    ('G', gx, gy, hdop, speed, course_yaw).
    """
    ev = []
    gps_at = {int(k): j for j, k in enumerate(s.gps_idx)}
    initialised = False
    dt = float(s.t[1] - s.t[0])
    for i in range(len(s.t)):
        if initialised:
            ev.append(("I", float(s.ax[i]), float(s.wz[i]), dt))
            ev.append(("W", float(s.wheel_omega[i, 0]), float(s.wheel_omega[i, 1])))
        j = gps_at.get(i)
        if j is None:
            continue
        spd = float(s.gps_speed[j])
        if not initialised:
            src = s.gps_course_deg[j] if spd > EkfParams().min_course_speed else s.heading_mag_deg[i]
            v0 = 0.5 * (s.wheel_omega[i, 0] + s.wheel_omega[i, 1]) * WHEEL_RADIUS
            ev.append(("N", float(s.gps_x[j]), float(s.gps_y[j]), float(course_to_yaw(float(src))), float(v0)))
            initialised = True
        else:
            ev.append(("G", float(s.gps_x[j]), float(s.gps_y[j]), float(s.gps_hdop[j]), spd,
                       float(course_to_yaw(float(s.gps_course_deg[j])))))
    return ev


def run_events(events, params: EkfParams | None = None):
    """Run the EKF over an event list.

    Returns an (M, 9) array with one row per IMU tick (plus the init row):
    [step, px, py, psi, v, bg, ba, pos_std, rejects], taken after that tick's
    wheel update and, if present, its GPS update. tests/native/ekf_harness.cpp
    produces the same rows from the C++ filter.
    """
    ekf = Ekf(params)
    out = []
    step = -1

    def row():
        return [step, *ekf.x, ekf.pos_std(), ekf.rejects]

    for e in events:
        k = e[0]
        if k == "N":
            ekf.init(e[1], e[2], e[3], e[4])
            step += 1
            out.append(row())
        elif k == "I":
            ekf.predict(e[1], e[2], e[3])
            step += 1
        elif k == "W":
            ekf.update_wheel_speed(e[1], e[2])
            out.append(row())
        elif k == "G":
            ekf.update_gps_position(e[1], e[2], e[3])
            ekf.update_gps_speed(e[4])
            ekf.update_gps_course(e[5], e[4])
            out[-1] = row()
    return np.array(out)


@dataclass
class EkfResult:
    t: np.ndarray
    idx: np.ndarray       # IMU indices
    x: np.ndarray
    y: np.ndarray
    psi: np.ndarray
    v: np.ndarray
    bg: np.ndarray
    ba: np.ndarray
    pos_std: np.ndarray
    rejects: int


def run_ekf(s: Sensors, params: EkfParams | None = None) -> EkfResult:
    ev = ekf_events(s)
    out = run_events(ev, params)
    first = int(s.gps_idx[0])
    idx = first + out[:, 0].astype(int)
    return EkfResult(s.t[idx], idx, out[:, 1 + PX], out[:, 1 + PY], out[:, 1 + PSI], out[:, 1 + V],
                     out[:, 1 + BG], out[:, 1 + BA], out[:, 7], int(out[-1, 8]))


def metrics(tr: Trajectory, s: Sensors, est: EkfResult, settle_s: float = 10.0) -> dict:
    keep = est.t >= est.t[0] + settle_s
    i = est.idx[keep]
    e_ekf = np.hypot(est.x[keep] - tr.x[i], est.y[keep] - tr.y[i])
    gk = s.t[s.gps_idx] >= est.t[0] + settle_s
    e_gps = np.hypot(s.gps_x[gk] - tr.x[s.gps_idx[gk]], s.gps_y[gk] - tr.y[s.gps_idx[gk]])
    dpsi = np.array([wrap(a) for a in est.psi[keep] - tr.psi[i]])
    return {
        "duration_s": float(tr.t[-1]),
        "distance_m": float(np.trapezoid(tr.v, tr.t)) if hasattr(np, "trapezoid") else float(np.trapz(tr.v, tr.t)),
        "gps_rms_m": float(np.sqrt(np.mean(e_gps ** 2))),
        "ekf_rms_m": float(np.sqrt(np.mean(e_ekf ** 2))),
        "ekf_p95_m": float(np.percentile(e_ekf, 95)),
        "yaw_rms_deg": float(np.degrees(np.sqrt(np.mean(dpsi ** 2)))),
        "speed_rms_mps": float(np.sqrt(np.mean((est.v[keep] - tr.v[i]) ** 2))),
        "gyro_bias_err": float(est.bg[-1] - s.cfg.gyro_bias),
        "accel_bias_err": float(est.ba[-1] - s.cfg.accel_bias),
        "rejects": est.rejects,
    }


# ------------------------------------------------------------------ CAN stream

CORNERS = dbc.CORNERS


def can_records(tr: Trajectory, s: Sensors, est: EkfResult, origin=DEFAULT_ORIGIN) -> list[CanRecord]:
    """Encode the simulated run as the CAN traffic the main board would log."""
    frame = LocalFrame(*origin)
    db1, db0 = dbc.load_can1(), dbc.load_can0()
    recs: list[CanRecord] = []
    n = len(s.t)
    est_at = {int(k): j for j, k in enumerate(est.idx)}
    counters = {}

    def ctr(name):
        counters[name] = (counters.get(name, -1) + 1) & 0xFF
        return counters[name]

    def emit(bus, db, name, i, sig):
        msg = db.get_message_by_name(name)
        sig = {k: float(v) for k, v in sig.items()}
        recs.append(CanRecord(float(s.t[i]), bus, msg.frame_id, msg.encode(sig, strict=False)))

    gps_at = {int(k): j for j, k in enumerate(s.gps_idx)}
    lat, lon = frame.to_latlon(s.gps_x, s.gps_y)
    for i in range(n):
        tick = i  # 10 ms ticks
        emit(1, db1, "IMU_ACCEL", i, {"AccelX": s.ax[i], "AccelY": s.ay[i], "AccelZ": s.az[i],
                                      "Counter": ctr("acc"), "CalibStatus": 0xFF})
        emit(1, db1, "IMU_GYRO", i, {"GyroX": 0, "GyroY": 0, "GyroZ": s.wz[i], "Counter": ctr("gyr")})
        for c, cn in enumerate(CORNERS):
            emit(1, db1, f"WHEEL_FAST_{cn}", i, {
                "WheelSpeed": s.wheel_omega[i, c], "DamperPos": max(0.0, s.damper_mm[i, c]),
                "DamperVel": float(np.clip((s.damper_mm[i, c] - s.damper_mm[max(i - 1, 0), c]) * 100, -3000, 3000)),
                "Status": 0, "Counter": ctr(f"wf{c}")})
        if tick % 2 == 0:
            emit(1, db1, "IMU_EULER", i, {"Heading": float(s.heading_mag_deg[i] % 360), "Roll": 0, "Pitch": 0})
            j = est_at.get(i)
            if j is not None:
                emit(1, db1, "STATE_POS", i, {"PosX": est.x[j], "PosY": est.y[j]})
                emit(1, db1, "STATE_VEL", i, {"Speed": est.v[j], "Yaw": wrap(est.psi[j]),
                                              "YawRate": s.wz[i] - est.bg[j], "AccelLong": s.ax[i] - est.ba[j]})
            emit(0, db0, "HT_RPM_MAP_TPS", i, {"EngineSpeed": s.rpm[i], "ManifoldPressure": 60 + 0.4 * s.tps[i],
                                               "ThrottlePosition": s.tps[i], "CoolantPressure": 0})
            emit(0, db0, "HT_PRESSURES", i, {"FuelPressure": 300, "OilPressure": 150 + s.rpm[i] / 30,
                                             "EngineDemand": s.tps[i], "WastegatePressure": 0})
        if tick % 5 == 0:
            emit(1, db1, "POWER_STATUS", i, {"BatteryVoltage": 13.8, "AlternatorCurrent": 9.0,
                                             "TotalCurrent": 7.5 + 0.02 * s.tps[i], "PowerMode": 0,
                                             "Counter": ctr("pwr")})
            emit(1, db1, "DASH_DISPLAY", i, {"EngineSpeed": s.rpm[i], "Gear": s.gear[i], "ShiftLights": 0,
                                             "CoolantTemp": 90, "OilPressure": 3.5, "BatteryVoltage": 13.8,
                                             "WarningFlags": 0, "Counter": ctr("dash")})
            emit(0, db0, "HT_WIDEBAND", i, {"Wideband1": 0.9, "Wideband2": 0, "Wideband3": 0, "Wideband4": 0})
            emit(1, db1, "GEAR_STATUS", i, {"Gear": s.gear[i], "ShiftState": 0, "ClutchPosition": 0,
                                            "SolenoidCurrent": 0, "SupplyVoltage": 13.8, "FaultFlags": 0,
                                            "Counter": ctr("gear"), "IgnitionCutRequest": 0})
        if tick % 10 == 0:
            for c, cn in enumerate(CORNERS):
                ti = s.tyre_c[i, c]
                emit(1, db1, f"WHEEL_TYRE_{cn}", i, {"TyreInner": ti[0], "TyreMiddle": ti[1],
                                                     "TyreOuter": ti[2], "TyreMax": ti.max() + 1.5})
                emit(1, db1, f"WHEEL_BRAKE_{cn}", i, {"BrakeDiscTemp": s.brake_c[i, c], "BrakeSensorTemp": 35,
                                                      "TyreSensorTemp": 30, "Status": 0, "Counter": ctr(f"wb{c}")})
            emit(1, db1, "MCB_STATUS", i, {"Uptime": s.t[i], "LogState": 1, "EkfStatus": 1 if i in est_at else 0,
                                           "TelemetryOn": 1, "GpsFixQuality": 1, "NodesAlive": 0xBF,
                                           "Counter": ctr("mcb")})
            j = est_at.get(i)
            if j is not None:
                emit(1, db1, "STATE_QUAL", i, {"PosStd": min(est.pos_std[j], 65), "YawStd": 0.01,
                                               "GyroBias": est.bg[j], "AccelBias": float(np.clip(est.ba[j], -1.27, 1.27)),
                                               "EkfStatus": 1, "RejectCount": 0})
        if tick % 20 == 0:
            emit(0, db0, "HT_TEMPS", i, {"CoolantTemp": 88, "AirTemp": 25, "FuelTemp": 30, "OilTemp": 95})
        j = gps_at.get(i)
        if j is not None:
            emit(1, db1, "GPS_POS", i, {"Latitude": float(lat[j]), "Longitude": float(lon[j])})
            emit(1, db1, "GPS_VEL", i, {"SpeedOverGround": s.gps_speed[j], "CourseOverGround": float(s.gps_course_deg[j]),
                                        "FixQuality": 1, "NumSatellites": 9, "Hdop": s.gps_hdop[j], "Counter": ctr("gps")})
    return recs


def telemetry_stream(recs: list[CanRecord], batch_ms: int = 100) -> bytes:
    """Apply the on-board telemetry schedule and pack 100 ms batches, like the firmware."""
    period = {(b, i): p for b, i, p in TELEMETRY_SCHEDULE}
    last_sent: dict = {}
    latest: dict = {}
    packer = TelemetryPacker()
    out = bytearray()
    next_batch = 0.0
    for r in recs + [CanRecord(float("inf"), 9, 0, b"")]:
        while r.t >= next_batch + batch_ms / 1000 and next_batch < 1e9:
            t_ms = int(round((next_batch + batch_ms / 1000) * 1000))
            batch = []
            for key, (data, fresh) in list(latest.items()):
                if fresh and t_ms - last_sent.get(key, -10 ** 9) >= period[key]:
                    batch.append((key[0], key[1], data))
                    last_sent[key] = t_ms
                    latest[key] = (data, False)
            if batch:
                out += packer.pack(t_ms, batch)
            next_batch += batch_ms / 1000
            if r.t == float("inf") and not any(f for _, f in latest.values()):
                break
        key = (r.bus, r.frame_id)
        if key in period:
            latest[key] = (r.data, True)
    return bytes(out)


# ------------------------------------------------------------------ plotting

# Categorical slots from a CVD-validated palette; truth is a neutral grey.
C_TRUTH, C_EKF, C_GPS, C_WHEEL = "#9c9c9c", "#257de0", "#f47230", "#00b894"


def plot(tr: Trajectory, s: Sensors, est: EkfResult, path: str | Path, title: str = ""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(3, 2, figsize=(12, 12))
    for a in ax.flat:
        a.grid(True, color="#e6e6e6", lw=0.6)
        a.set_axisbelow(True)
        for sp in ("top", "right"):
            a.spines[sp].set_visible(False)

    a = ax[0, 0]
    a.plot(tr.x, tr.y, color=C_TRUTH, lw=3, label="truth")
    a.plot(s.gps_x, s.gps_y, "o", ms=2, color=C_GPS, label="GPS fixes (10 Hz)")
    a.plot(est.x, est.y, color=C_EKF, lw=1.2, label="EKF")
    a.set_aspect("equal")
    a.set_xlabel("east (m)")
    a.set_ylabel("north (m)")
    a.legend(loc="best", fontsize=8)
    a.set_title("Track map")

    a = ax[0, 1]
    gi = s.gps_idx
    a.plot(s.t[gi], np.hypot(s.gps_x - tr.x[gi], s.gps_y - tr.y[gi]), "o", ms=2, color=C_GPS, label="GPS fix error")
    a.plot(est.t, np.hypot(est.x - tr.x[est.idx], est.y - tr.y[est.idx]), color=C_EKF, lw=1.2, label="EKF error")
    a.plot(est.t, est.pos_std, "--", color=C_EKF, lw=1, label="EKF reported 1-sigma")
    a.set_xlabel("time (s)")
    a.set_ylabel("horizontal position error (m)")
    a.legend(fontsize=8)
    a.set_title("Position error against simulated truth")

    a = ax[1, 0]
    a.plot(tr.t, tr.v, color=C_TRUTH, lw=3, label="truth")
    a.plot(s.t, 0.5 * (s.wheel_omega[:, 0] + s.wheel_omega[:, 1]) * WHEEL_RADIUS, lw=0.6, color=C_WHEEL,
           label="front wheel speed")
    a.plot(est.t, est.v, color=C_EKF, lw=1.2, label="EKF")
    a.set_xlabel("time (s)")
    a.set_ylabel("speed (m/s)")
    a.legend(fontsize=8)
    a.set_title("Speed")

    a = ax[1, 1]
    dpsi = np.degrees(np.arctan2(np.sin(est.psi - tr.psi[est.idx]), np.cos(est.psi - tr.psi[est.idx])))
    a.plot(est.t, dpsi, color=C_EKF, lw=1.2)
    a.set_xlabel("time (s)")
    a.set_ylabel("yaw error (deg)")
    a.set_title("EKF yaw error")

    a = ax[2, 0]
    a.plot(est.t, est.bg, color=C_EKF, lw=1.2, label="EKF estimate")
    a.axhline(s.cfg.gyro_bias, color=C_TRUTH, ls="--", lw=1.5, label="simulated bias")
    a.set_xlabel("time (s)")
    a.set_ylabel("gyro z bias (rad/s)")
    a.legend(fontsize=8)
    a.set_title("Gyro bias")

    a = ax[2, 1]
    a.plot(est.t, est.ba, color=C_EKF, lw=1.2, label="EKF estimate")
    a.axhline(s.cfg.accel_bias, color=C_TRUTH, ls="--", lw=1.5, label="simulated bias")
    a.set_xlabel("time (s)")
    a.set_ylabel("accel x bias (m/s$^2$)")
    a.legend(fontsize=8)
    a.set_title("Accelerometer bias")

    fig.suptitle(title or f"DI-MORA P2 DAQ EKF on a synthetic {tr.kind}: SIMULATED data (2026 reconstruction)")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


# ------------------------------------------------------------------ CLI

def main(argv=None):
    ap = argparse.ArgumentParser(prog="dimora-daq sim", description=__doc__.splitlines()[0])
    ap.add_argument("--track", choices=["circuit", "skidpad"], default="circuit")
    ap.add_argument("--laps", type=int, default=2)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--gps-sigma", type=float, default=0.9)
    ap.add_argument("--plot", default="sim_ekf.png", help="output PNG ('' to skip)")
    ap.add_argument("--log", help="also write a synthetic SD log (.DPL)")
    ap.add_argument("--telemetry", help="also write a synthetic raw XTend byte stream (.bin)")
    a = ap.parse_args(argv)
    tr = make_trajectory(a.track, a.laps)
    s = simulate_sensors(tr, SensorConfig(seed=a.seed, gps_sigma=a.gps_sigma))
    est = run_ekf(s)
    m = metrics(tr, s, est)
    for k, v in m.items():
        print(f"{k:>16}: {v:.4f}" if isinstance(v, float) else f"{k:>16}: {v}")
    if a.plot:
        plot(tr, s, est, a.plot)
        print(f"wrote {a.plot}")
    if a.log or a.telemetry:
        recs = can_records(tr, s, est)
        if a.log:
            n = write_log(a.log, recs)
            print(f"wrote {a.log} ({n} records)")
        if a.telemetry:
            data = telemetry_stream(recs)
            Path(a.telemetry).write_bytes(data)
            print(f"wrote {a.telemetry} ({len(data)} bytes, {len(data) / tr.t[-1]:.0f} B/s)")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
