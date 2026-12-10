"""Compile the firmware's shared core with the host g++ and compare against Python.

This is what makes the Python EKF a *reference* for the on-board one: both run
the same event stream and must agree. Skipped when no C++ compiler is found.
"""
import shutil
import subprocess
import struct

import numpy as np
import pytest

from conftest import DAQ, SOFTWARE
from dimora_daq import protocol, sim
from dimora_daq.protocol import TelemetryParser
from dimora_daq.thermal import tyre_bands

CORE = DAQ / "firmware" / "lib" / "dimora_core" / "src"
HARNESS = SOFTWARE / "tests" / "native" / "harness.cpp"
CXX = shutil.which("g++") or shutil.which("clang++")

pytestmark = pytest.mark.skipif(CXX is None, reason="no C++ compiler")


def _build(tmp_path_factory, real):
    out = tmp_path_factory.mktemp("native") / f"harness_{real}"
    cmd = [CXX, "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", f"-DEKF_REAL={real}", f"-I{CORE}",
           str(HARNESS), str(CORE / "dimora_nmea.cpp"), "-o", str(out)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return str(out)


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return _build(tmp_path_factory, "double")


@pytest.fixture(scope="module")
def harness_f32(tmp_path_factory):
    return _build(tmp_path_factory, "float")


def _write_events(path, events):
    with open(path, "w") as f:
        for e in events:
            f.write(e[0] + " " + " ".join(repr(float(v)) for v in e[1:]) + "\n")


@pytest.fixture(scope="module")
def ekf_case(tmp_path_factory):
    tr = sim.make_trajectory("circuit", laps=1)
    s = sim.simulate_sensors(tr, sim.SensorConfig(seed=11))
    ev = sim.ekf_events(s)
    path = tmp_path_factory.mktemp("ev") / "events.txt"
    _write_events(path, ev)
    return path, sim.run_events(ev), tr, s


def _run_cpp(exe, path):
    r = subprocess.run([exe, "ekf", str(path)], check=True, capture_output=True, text=True)
    return np.loadtxt(r.stdout.splitlines())


def test_cpp_ekf_double_matches_python(harness, ekf_case):
    path, py, _, _ = ekf_case
    cpp = _run_cpp(harness, path)
    assert cpp.shape == py.shape
    np.testing.assert_allclose(cpp[:, 0], py[:, 0])
    np.testing.assert_allclose(cpp[:, 1:3], py[:, 1:3], atol=1e-6)   # position, m
    np.testing.assert_allclose(cpp[:, 3:8], py[:, 3:8], atol=1e-7)
    np.testing.assert_array_equal(cpp[:, 8], py[:, 8])               # same gating decisions


def test_cpp_ekf_float_close_to_python(harness_f32, ekf_case):
    """The Teensy runs the float build; it must stay within a few mm of the reference."""
    path, py, _, _ = ekf_case
    cpp = _run_cpp(harness_f32, path)
    assert cpp.shape == py.shape
    assert np.max(np.hypot(cpp[:, 1] - py[:, 1], cpp[:, 2] - py[:, 2])) < 0.01
    assert np.max(np.abs(cpp[:, 4] - py[:, 4])) < 0.01


NMEA_BODIES = [
    "GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,",
    "GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230318,003.1,W",
    "GNGGA,000001.10,0647.6833,N,07953.9583,E,2,11,0.7,15.0,M,-95.0,M,,",
]


def _nmea_checksum(body):
    c = 0
    for ch in body:
        c ^= ord(ch)
    return f"{c:02X}"


def _sentence(body, bad=False):
    cs = _nmea_checksum(body)
    if bad:
        cs = f"{(int(cs, 16) ^ 0x01):02X}"
    return f"${body}*{cs}\r\n"


def test_nmea_parser(harness):
    # The well-known GGA example checks out against its published checksum (*47).
    assert _sentence(NMEA_BODIES[0]).endswith("*47\r\n")
    text = (_sentence(NMEA_BODIES[0]) + _sentence(NMEA_BODIES[1]) + _sentence(NMEA_BODIES[0], bad=True)
            + "garbage" + _sentence(NMEA_BODIES[2]))
    r = subprocess.run([harness, "nmea"], input=text, check=True, capture_output=True, text=True)
    lines = r.stdout.splitlines()
    gga = lines[0].split()
    assert gga[0] == "GGA" and float(gga[1]) == pytest.approx(48.1173) and float(gga[2]) == pytest.approx(11.516666667)
    assert gga[3:6] == ["1", "8", "0.90"]
    rmc = lines[1].split()
    assert rmc[0] == "RMC" and rmc[1] == "1"
    assert float(rmc[2]) == pytest.approx(22.4 * 0.514444, abs=1e-3)
    assert int(rmc[5]) == 6656  # 2018-03-23 is day 6656 after 2000-01-01
    gn = lines[2].split()
    assert gn[0] == "GGA" and gn[3] == "2" and float(gn[1]) == pytest.approx(6.79472167)
    assert lines[-1] == "ERR 1"


def test_tyre_bands_match_python(harness):
    rng = np.random.default_rng(5)
    for flag in (0, 1):
        grid = 40 + 10 * rng.random(64)
        grid[3] = 105.0  # saturated pixel in row 0 (outside tread rows) -> ignored
        grid[2 * 8 + 6] = 101.0  # AMG8834 limit 100 C: saturated at 99.5 C
        inp = " ".join(f"{v:.4f}" for v in grid) + f" {flag}\n"
        r = subprocess.run([harness, "tyre"], input=inp, check=True, capture_output=True, text=True)
        c = [float(v) for v in r.stdout.split()]
        p = tyre_bands(np.round(grid, 4), bool(flag))
        np.testing.assert_allclose(c[:4], [p.inner, p.middle, p.outer, p.max], atol=1e-3)
        assert bool(c[4]) == p.saturated is True


def test_telemetry_frame_matches_python(harness):
    r = subprocess.run([harness, "tlm"], check=True, capture_output=True, text=True)
    hexframe, crc = r.stdout.split()
    assert crc == "29b1"
    frame = bytes.fromhex(hexframe)
    py = protocol.TelemetryPacker().pack(123456, [(1, 0x200, bytes(range(1, 9))),
                                                  (0, 0x360, bytes.fromhex("aabbccddeeff"))])
    assert frame == py
    recs = TelemetryParser().feed(frame)[0].can_records()
    assert [(r.bus, r.frame_id) for r in recs] == [(1, 0x200), (0, 0x360)]


def test_sd_log_written_by_cpp_reads_in_python(harness, tmp_path):
    r = subprocess.run([harness, "log"], check=True, capture_output=True)
    p = tmp_path / "LOG00007.DPL"
    p.write_bytes(r.stdout)
    with open(p, "rb") as f:
        h = protocol.read_log_header(f)
    assert (h.version, h.file_index, h.open_ms, h.firmware) == (1, 7, 1000, "harness")
    recs = list(protocol.iter_log(p))
    assert recs[0].t == pytest.approx(5000.0) and recs[0].bus == 0 and recs[0].frame_id == 0x3E0
    assert recs[0].data == bytes([9, 8, 7])
    assert recs[1].bus == 2 and recs[1].frame_id == 0x7F0 and recs[1].data == bytes([9, 8])
    assert struct.calcsize("<IBBH8s") == 16


def test_hall_speed(harness):
    # 12 teeth, constant 50 rad/s -> edge every 2*pi/12/50 s = 10472 us
    period = 2 * np.pi / 12 / 50 * 1e6
    edges = [int(round(1000 + k * period)) for k in range(30)]
    script = "".join(f"e {t}\n" for t in edges)
    script += f"q {edges[-1] + 100}\n"
    script += f"q {edges[-1] + 200000}\n"   # no edge for 0.2 s -> bounded by 1 tooth / 0.2 s
    script += f"q {edges[-1] + 600000}\n"   # timeout -> 0
    r = subprocess.run([harness, "hall"], input=script, check=True, capture_output=True, text=True)
    w = [float(v) for v in r.stdout.split()]
    assert w[0] == pytest.approx(50.0, rel=1e-3)
    assert w[1] == pytest.approx(2 * np.pi / 12 / 0.2, rel=1e-3)
    assert w[2] == 0.0
