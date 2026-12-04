"""DBC sanity and encode/decode round trips (cantools)."""
import random
import runpy
import subprocess
import sys

import pytest

from conftest import DAQ
from dimora_daq import dbc


@pytest.mark.parametrize("loader", [dbc.load_can1, dbc.load_can0])
def test_dbc_loads_and_ids_unique(loader):
    db = loader()
    ids = [m.frame_id for m in db.messages]
    assert len(ids) == len(set(ids))
    assert all(m.frame_id < 0x800 and not m.is_extended_frame for m in db.messages)
    assert all(m.length <= 8 for m in db.messages)


def test_wheel_corners_share_layout():
    db = dbc.load_can1()
    for base in ("WHEEL_FAST", "WHEEL_TYRE", "WHEEL_BRAKE"):
        ref = db.get_message_by_name(f"{base}_FL")
        for c, corner in enumerate(dbc.CORNERS):
            m = db.get_message_by_name(f"{base}_{corner}")
            assert m.frame_id == ref.frame_id + c
            assert [(s.name, s.start, s.length, s.scale, s.offset, s.is_signed) for s in m.signals] == \
                   [(s.name, s.start, s.length, s.scale, s.offset, s.is_signed) for s in ref.signals]


def _random_value(sig, rng):
    lo = sig.minimum if sig.minimum is not None else 0
    hi = sig.maximum if sig.maximum is not None else 1
    raw = round((rng.uniform(lo, hi) - sig.offset) / sig.scale)
    raw_min = -(1 << (sig.length - 1)) if sig.is_signed else 0
    raw_max = (1 << (sig.length - 1)) - 1 if sig.is_signed else (1 << sig.length) - 1
    raw = max(raw_min, min(raw_max, raw))
    return raw * sig.scale + sig.offset


@pytest.mark.parametrize("bus", [0, 1])
def test_roundtrip_every_message(bus):
    rng = random.Random(42)
    db = dbc.db_for_bus(bus)
    dec = dbc.Decoder()
    for msg in db.messages:
        for _ in range(20):
            vals = {s.name: _random_value(s, rng) for s in msg.signals}
            fid, data = dbc.encode(bus, msg.name, vals)
            out = dec.decode(0.0, bus, fid, data)
            assert out is not None and out.name == msg.name
            for s in msg.signals:
                assert out.signals[s.name] == pytest.approx(vals[s.name], abs=s.scale * 0.51 + 1e-9), \
                    (msg.name, s.name)


def test_haltech_known_frame():
    # 0x3E0: 0.1 K units, big-endian: 85.0 C coolant = 3581.5 K*10 -> 0x0DFE (rounded)
    fid, data = dbc.encode(0, "HT_TEMPS", {"CoolantTemp": 85.0, "AirTemp": 25.0, "FuelTemp": 30.0, "OilTemp": 95.0})
    assert fid == 0x3E0
    assert data[0:2] == (3581).to_bytes(2, "big") or data[0:2] == (3582).to_bytes(2, "big")


def test_unknown_id_is_counted():
    dec = dbc.Decoder()
    assert dec.decode(0.0, 1, 0x555, b"\0" * 8) is None
    assert dec.unknown == 1


def test_dbc_files_match_generator():
    gen = DAQ / "spec" / "can_dbc" / "gen_dbc.py"
    r = subprocess.run([sys.executable, "-I", str(gen), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_generated_c_matches_dbc():
    from dimora_daq import codegen
    assert codegen.run(check=True) == 0
