"""Smoke tests for the ground-station tools: simulator outputs, log converter, receiver, dashboard."""
import csv

import numpy as np
import pytest

from dimora_daq import cli, logconv, sim
from dimora_daq.telemetry import Receiver
from dimora_daq.thermal import parse_legacy_frames, tyre_bands


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    d = tmp_path_factory.mktemp("sim")
    tr = sim.make_trajectory("skidpad")
    s = sim.simulate_sensors(tr)
    est = sim.run_ekf(s)
    recs = sim.can_records(tr, s, est)
    log = d / "LOG00001.DPL"
    sim.write_log(log, recs)
    tlm = sim.telemetry_stream(recs)
    return d, tr, recs, log, tlm


def test_log_to_csv_wide_and_long(run):
    d, tr, recs, log, _ = run
    files = logconv.convert(log, d / "csv")
    names = {f.stem for f in files}
    assert {"STATE_POS", "WHEEL_TYRE_RR", "HT_RPM_MAP_TPS", "GPS_POS"} <= names
    with open(d / "csv" / "STATE_POS.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) > 100 and float(rows[-1]["t"]) == pytest.approx(tr.t[-1], abs=0.05)
    long = logconv.convert(log, d / "long.csv", layout="long")[0]
    assert long.stat().st_size > 0


def test_log_to_parquet(run):
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    d, _, _, log, _ = run
    out = logconv.convert(log, d / "pq", fmt="parquet")
    df = pd.read_parquet(d / "pq" / "WHEEL_FAST_FL.parquet")
    assert {"t", "WheelSpeed", "DamperPos"} <= set(df.columns) and len(df) > 1000
    assert len(out) >= 20


def test_receiver_decodes_simulated_stream(run):
    _, tr, _, _, tlm = run
    rx = Receiver()
    got = []
    for i in range(0, len(tlm), 50):
        got += rx.feed(tlm[i:i + 50])
    st = rx.stats()
    assert st["crc_errors"] == 0 and st["lost_packets"] == 0 and st["unknown_ids"] == 0
    names = {d.name for d in got}
    assert {"STATE_POS", "WHEEL_FAST_FL", "HT_RPM_MAP_TPS", "WHEEL_TYRE_FL"} <= names
    # Link budget: bytes per second at the XTend's default 9600 baud (8N1).
    assert len(tlm) / tr.t[-1] * 10 < 9600


def test_dashboard_snapshot(run, tmp_path):
    _, _, _, _, tlm = run
    f = tmp_path / "s.bin"
    f.write_bytes(tlm)
    png = tmp_path / "dash.png"
    assert cli.main(["dash", "--file", str(f), "--snapshot", str(png)]) == 0
    assert png.stat().st_size > 10000


def test_sim_cli_writes_plot(tmp_path):
    png = tmp_path / "ekf.png"
    assert cli.main(["sim", "--track", "skidpad", "--plot", str(png)]) == 0
    assert png.stat().st_size > 10000


def test_tyre_bands_orientation():
    g = np.tile(np.array([60, 60, 60, 50, 50, 40, 40, 40], float), (8, 1))
    left = tyre_bands(g, inboard_is_col0=False)
    right = tyre_bands(g, inboard_is_col0=True)
    assert (left.inner, left.middle, left.outer) == (40, 50, 60)
    assert (right.inner, right.outer) == (60, 40)


def test_parse_legacy_prototype_stream():
    frame = "".join(",".join(f"{28 + r + c * 0.25:.2f}" for c in range(8)) + ",\n" for r in range(8))
    text = "29.0,\n" + "N\r\n" + frame + "N\r\n" + frame + "N\r\n"
    frames = list(parse_legacy_frames(text))
    assert len(frames) == 2 and frames[0].shape == (8, 8) and frames[0][7, 7] == pytest.approx(36.75)
