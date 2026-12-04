"""EKF behaviour on synthetic data (simulated sensors; no 2018 data exists)."""
import math

import numpy as np
import pytest

from dimora_daq import sim
from dimora_daq.ekf import Ekf, wrap


@pytest.fixture(scope="module")
def circuit():
    tr = sim.make_trajectory("circuit", laps=2)
    s = sim.simulate_sensors(tr, sim.SensorConfig(seed=7))
    est = sim.run_ekf(s)
    return tr, s, est, sim.metrics(tr, s, est)


def test_ekf_beats_raw_gps_on_circuit(circuit):
    _, _, _, m = circuit
    assert m["gps_rms_m"] > 1.0                 # 0.9 m per axis -> ~1.27 m horizontal
    assert m["ekf_rms_m"] < 0.5 * m["gps_rms_m"]
    assert m["yaw_rms_deg"] < 1.0
    assert m["speed_rms_mps"] < 0.2
    assert m["rejects"] == 0


def test_biases_converge(circuit):
    _, s, est, m = circuit
    assert abs(m["gyro_bias_err"]) < 0.15 * s.cfg.gyro_bias
    assert abs(m["accel_bias_err"]) < 0.15 * s.cfg.accel_bias


def test_covariance_is_consistent(circuit):
    tr, _, est, _ = circuit
    keep = est.t > est.t[0] + 10
    err = np.hypot(est.x[keep] - tr.x[est.idx[keep]], est.y[keep] - tr.y[est.idx[keep]])
    ratio = np.sqrt(np.mean(err ** 2)) / np.mean(est.pos_std[keep] * math.sqrt(2))
    assert 0.4 < ratio < 2.5  # neither wildly over- nor under-confident


def test_skidpad_converges():
    tr = sim.make_trajectory("skidpad")
    s = sim.simulate_sensors(tr, sim.SensorConfig(seed=3))
    m = sim.metrics(tr, s, sim.run_ekf(s), settle_s=5.0)
    assert m["ekf_rms_m"] < 0.6 * m["gps_rms_m"]
    assert m["yaw_rms_deg"] < 2.0


def test_gps_outlier_is_gated():
    ekf = Ekf()
    ekf.init(0, 0, 0, 10)
    for _ in range(100):
        ekf.predict(0.0, 0.0, 0.01)
        ekf.update_wheel_speed(10 / ekf.p.wheel_radius, 10 / ekf.p.wheel_radius)
    x_before = ekf.x.copy()
    assert not ekf.update_gps_position(10.0 + 50.0, 0.0, 1.0)  # 50 m jump
    assert ekf.rejects == 1
    np.testing.assert_allclose(ekf.x, x_before)
    assert ekf.update_gps_position(10.2, 0.1, 1.0)


def test_wheel_lockup_is_rejected():
    ekf = Ekf()
    ekf.init(0, 0, 0, 20)
    w = 20 / ekf.p.wheel_radius
    assert not ekf.update_wheel_speed(0.0, w)  # one front wheel locked
    assert ekf.update_wheel_speed(w, w)


def test_heading_wraps():
    ekf = Ekf()
    ekf.init(0, 0, math.pi - 0.01, 10)
    for _ in range(10):
        ekf.predict(0, 1.0, 0.01)
    assert -math.pi < ekf.x[2] < 0
    assert ekf.update_gps_course(wrap(ekf.x[2] + 0.02), 10)
