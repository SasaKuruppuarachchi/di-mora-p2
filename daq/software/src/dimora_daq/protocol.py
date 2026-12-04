"""Telemetry framing and SD-log format. Mirrors firmware/lib/dimora_core/src/dimora_proto.h.

See daq/spec/protocol.md for the byte layouts.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterable, Iterator

BUS_CAN0, BUS_CAN1, BUS_INTERNAL = 0, 1, 2

# ------------------------------------------------------------------ CRC


def crc16_ccitt(data: bytes, crc: int = 0xFFFF) -> int:
    """CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF). crc16_ccitt(b"123456789") == 0x29B1."""
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


# ------------------------------------------------------------------ telemetry

SYNC = b"\xA5\x5A"
TYPE_CAN_BATCH = 0x01
TYPE_TEXT = 0x02
MAX_PAYLOAD = 240
OVERHEAD = 7

# (bus, id, period_ms) -- mirrors TELEMETRY_SCHEDULE in dimora_proto.h
TELEMETRY_SCHEDULE = [
    (1, 0x130, 200), (1, 0x131, 200), (1, 0x132, 1000),
    (1, 0x200, 200), (1, 0x201, 200), (1, 0x202, 200), (1, 0x203, 200),
    (1, 0x210, 1000), (1, 0x211, 1000), (1, 0x212, 1000), (1, 0x213, 1000),
    (1, 0x220, 1000), (1, 0x221, 1000), (1, 0x222, 1000), (1, 0x223, 1000),
    (1, 0x112, 500), (1, 0x120, 1000), (1, 0x121, 500),
    (1, 0x300, 500), (1, 0x0A1, 500), (1, 0x100, 1000),
    (0, 0x360, 200), (0, 0x368, 500), (0, 0x3E0, 1000),
]


@dataclass
class CanRecord:
    t: float        # seconds
    bus: int
    frame_id: int
    data: bytes


@dataclass
class Packet:
    type: int
    seq: int
    payload: bytes

    def can_records(self) -> list[CanRecord]:
        if self.type != TYPE_CAN_BATCH or len(self.payload) < 4:
            return []
        (t_ms,) = struct.unpack_from("<I", self.payload, 0)
        out, i, p = [], 4, self.payload
        while i + 3 <= len(p):
            (idbus,) = struct.unpack_from("<H", p, i)
            dlc = p[i + 2]
            if dlc > 8 or i + 3 + dlc > len(p):
                break
            out.append(CanRecord(t_ms / 1000.0, (idbus >> 11) & 0x3, idbus & 0x7FF, bytes(p[i + 3:i + 3 + dlc])))
            i += 3 + dlc
        return out


def frame(ptype: int, seq: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload too long")
    body = bytes([ptype, seq & 0xFF, len(payload)]) + payload
    return SYNC + body + struct.pack("<H", crc16_ccitt(body))


class TelemetryPacker:
    """Python twin of dimora::TelemetryPacker (used by the simulator and tests)."""

    def __init__(self):
        self.seq = 0

    def pack(self, t_ms: int, records: Iterable[tuple[int, int, bytes]]) -> bytes:
        """Pack (bus, id, data) records stamped t_ms into one or more frames."""
        out = bytearray()
        payload = bytearray(struct.pack("<I", t_ms & 0xFFFFFFFF))
        for bus, fid, data in records:
            data = bytes(data[:8])
            if len(payload) + 3 + len(data) > MAX_PAYLOAD:
                out += frame(TYPE_CAN_BATCH, self.seq, bytes(payload))
                self.seq = (self.seq + 1) & 0xFF
                payload = bytearray(struct.pack("<I", t_ms & 0xFFFFFFFF))
            payload += struct.pack("<HB", (fid & 0x7FF) | ((bus & 0x3) << 11), len(data)) + data
        if len(payload) > 4:
            out += frame(TYPE_CAN_BATCH, self.seq, bytes(payload))
            self.seq = (self.seq + 1) & 0xFF
        return bytes(out)


class TelemetryParser:
    """Incremental parser: feed() arbitrary byte chunks, get complete, CRC-checked packets.

    Resynchronises on the A5 5A sync word after garbage or a CRC failure.
    """

    def __init__(self):
        self.buf = bytearray()
        self.crc_errors = 0
        self.packets = 0
        self.dropped_bytes = 0
        self.lost_packets = 0
        self._last_seq: int | None = None

    def feed(self, chunk: bytes) -> list[Packet]:
        self.buf += chunk
        out = []
        while True:
            i = self.buf.find(SYNC)
            if i < 0:
                keep = 1 if self.buf[-1:] == SYNC[:1] else 0
                self.dropped_bytes += len(self.buf) - keep
                del self.buf[: len(self.buf) - keep]
                break
            if i:
                self.dropped_bytes += i
                del self.buf[:i]
            if len(self.buf) < 5:
                break
            n = self.buf[4]
            total = OVERHEAD + n
            if n > MAX_PAYLOAD:
                self.dropped_bytes += 1
                del self.buf[:1]
                continue
            if len(self.buf) < total:
                break
            body = bytes(self.buf[2:5 + n])
            (crc,) = struct.unpack_from("<H", self.buf, 5 + n)
            if crc != crc16_ccitt(body):
                self.crc_errors += 1
                self.dropped_bytes += 1
                del self.buf[:1]  # resync on the next sync word
                continue
            pkt = Packet(body[0], body[1], body[3:])
            if self._last_seq is not None:
                self.lost_packets += (pkt.seq - self._last_seq - 1) & 0xFF
            self._last_seq = pkt.seq
            self.packets += 1
            out.append(pkt)
            del self.buf[:total]
        return out


# ------------------------------------------------------------------ SD log

LOG_MAGIC = b"DMP2LOG\0"
LOG_VERSION = 1
HEADER = struct.Struct("<8sHHHHI16s28x")      # 64 bytes
RECORD = struct.Struct("<IBBH8s")             # 16 bytes
assert HEADER.size == 64 and RECORD.size == 16


@dataclass
class LogHeader:
    version: int
    file_index: int
    open_ms: int
    firmware: str


def write_log(path: str | Path, records: Iterable[CanRecord], file_index: int = 0,
              firmware: str = "sim") -> int:
    """Write records in the SD log format. Returns the number of records written."""
    n = 0
    with open(path, "wb") as f:
        f.write(HEADER.pack(LOG_MAGIC, LOG_VERSION, 64, 16, file_index, 0,
                            firmware.encode()[:15].ljust(16, b"\0")))
        for r in records:
            t_us = int(round(r.t * 1e6))
            data = bytes(r.data[:8])
            f.write(RECORD.pack(t_us & 0xFFFFFFFF, (t_us >> 32) & 0xFF,
                                ((r.bus & 0xF) << 4) | len(data), r.frame_id & 0x7FF, data.ljust(8, b"\0")))
            n += 1
    return n


def read_log_header(f: BinaryIO) -> LogHeader:
    raw = f.read(64)
    if len(raw) < 64:
        raise ValueError("file too short for a DMP2LOG header")
    magic, ver, hsize, rsize, idx, open_ms, fw = HEADER.unpack(raw)
    if magic != LOG_MAGIC:
        raise ValueError(f"bad magic {magic!r}")
    if hsize != 64 or rsize != 16:
        raise ValueError(f"unsupported header/record size {hsize}/{rsize}")
    return LogHeader(ver, idx, open_ms, fw.rstrip(b"\0").decode(errors="replace"))


def iter_log(path: str | Path) -> Iterator[CanRecord]:
    """Yield CanRecords from an SD log. A truncated final record (power loss) is ignored."""
    with open(path, "rb") as f:
        read_log_header(f)
        while True:
            raw = f.read(16)
            if len(raw) < 16:
                return
            lo, hi, bus_dlc, fid, data = RECORD.unpack(raw)
            bus, dlc = bus_dlc >> 4, bus_dlc & 0xF
            if bus > 2 or dlc > 8:
                continue  # padding / reserved
            yield CanRecord(((hi << 32) | lo) / 1e6, bus, fid & 0x7FF, data[:dlc])
