"""Telemetry framing (CRC, resync) and SD-log format round trips."""
import random

from dimora_daq import dbc, protocol
from dimora_daq.protocol import CanRecord, TelemetryPacker, TelemetryParser


def test_crc_check_value():
    assert protocol.crc16_ccitt(b"123456789") == 0x29B1


def _records(n, seed=0):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        dlc = rng.randint(0, 8)
        out.append((rng.randint(0, 2), rng.randint(0, 0x7FF), bytes(rng.randrange(256) for _ in range(dlc))))
    return out


def test_pack_parse_roundtrip_with_splitting():
    recs = _records(300)
    stream = TelemetryPacker().pack(65432, recs)
    p = TelemetryParser()
    got = [r for pkt in p.feed(stream) for r in pkt.can_records()]
    assert [(r.bus, r.frame_id, r.data) for r in got] == recs
    assert all(abs(r.t - 65.432) < 1e-9 for r in got)
    assert p.crc_errors == 0 and p.packets > 1  # 300 records cannot fit one frame


def test_parser_resyncs_after_garbage_and_corruption():
    packer = TelemetryPacker()
    frames = [packer.pack(i * 100, _records(5, seed=i)) for i in range(50)]
    corrupt = bytearray(frames[10])
    corrupt[9] ^= 0xFF  # flip a payload byte -> CRC failure
    frames[10] = bytes(corrupt)
    stream = b"\x00\xA5garbage\xA5" + b"".join(frames) + b"\xA5\x5A\x01"  # trailing partial header
    p = TelemetryParser()
    pkts = []
    # Feed in awkward chunk sizes.
    for i in range(0, len(stream), 7):
        pkts += p.feed(stream[i:i + 7])
    assert len(pkts) == 49
    assert p.crc_errors >= 1
    assert p.lost_packets == 1


def test_sd_log_roundtrip(tmp_path):
    recs = [CanRecord(t, b, i, d) for t, (b, i, d) in zip([0.0, 1.5, 4295.0, 70000.25], _records(4, 3))]
    path = tmp_path / "LOG00001.DPL"
    assert protocol.write_log(path, recs, file_index=1) == 4
    assert path.stat().st_size == 64 + 4 * 16
    got = list(protocol.iter_log(path))
    assert [(r.bus, r.frame_id, r.data) for r in got] == [(r.bus, r.frame_id, r.data) for r in recs]
    assert [round(r.t, 6) for r in got] == [r.t for r in recs]  # 40-bit us timestamps survive > 2^32 us


def test_truncated_log_is_tolerated(tmp_path):
    path = tmp_path / "LOG00002.DPL"
    fid, data = dbc.encode(1, "MCB_STATUS", {"Uptime": 1, "LogState": 1, "EkfStatus": 1, "TelemetryOn": 1,
                                             "GpsFixQuality": 1, "NodesAlive": 15, "Counter": 1})
    protocol.write_log(path, [CanRecord(0.1, 1, fid, data)] * 3)
    with open(path, "ab") as f:
        f.write(b"\x01\x02\x03")  # power cut mid-record
    assert len(list(protocol.iter_log(path))) == 3


def test_schedule_fits_9600_baud():
    # records/s * (3 header + 8 data) + 10 packets/s * 7 bytes overhead + 4-byte timestamps
    rate = sum(1000 / p for _, _, p in protocol.TELEMETRY_SCHEDULE)
    bytes_per_s = rate * 11 + 10 * (protocol.OVERHEAD + 4)
    assert bytes_per_s * 10 < 9600 * 0.9  # 8N1, keep 10 % headroom
