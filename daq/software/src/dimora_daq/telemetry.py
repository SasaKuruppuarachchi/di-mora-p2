"""Ground-station telemetry receiver for the XTend 900 MHz link.

Reads the raw byte stream from a serial port (or a recorded .bin file), splits
it into CRC-checked packets (protocol.TelemetryParser) and decodes the CAN
records with the DBC. Optionally records the raw bytes for later replay and
writes decoded samples to a long-format CSV.

    dimora-daq rx --port /dev/ttyUSB0 --baud 9600 --record run1.bin --csv run1.csv
    dimora-daq rx --file run1.bin --csv run1.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path
from typing import BinaryIO, Iterator

from .dbc import Decoded, Decoder
from .protocol import TYPE_TEXT, TelemetryParser


class Receiver:
    """Bytes in, decoded samples out. Source-agnostic so it can be fed by serial, file or simulator."""

    def __init__(self):
        self.parser = TelemetryParser()
        self.decoder = Decoder()
        self.texts: list[str] = []

    def feed(self, chunk: bytes) -> list[Decoded]:
        out = []
        for pkt in self.parser.feed(chunk):
            if pkt.type == TYPE_TEXT:
                self.texts.append(pkt.payload.decode(errors="replace"))
                continue
            for r in pkt.can_records():
                d = self.decoder.decode(r.t, r.bus, r.frame_id, r.data)
                if d is not None:
                    out.append(d)
        return out

    def stats(self) -> dict:
        p = self.parser
        return {"packets": p.packets, "crc_errors": p.crc_errors, "lost_packets": p.lost_packets,
                "dropped_bytes": p.dropped_bytes, "unknown_ids": self.decoder.unknown}


def iter_chunks_serial(port: str, baud: int, record: BinaryIO | None = None) -> Iterator[bytes]:
    import serial  # pyserial

    with serial.Serial(port, baud, timeout=0.05) as ser:
        while True:
            chunk = ser.read(512)
            if chunk:
                if record:
                    record.write(chunk)
                    record.flush()
                yield chunk


def iter_chunks_file(path: str | Path, chunk: int = 256, realtime_bps: float | None = None) -> Iterator[bytes]:
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                return
            if realtime_bps:
                time.sleep(len(b) / realtime_bps)
            yield b


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dimora-daq rx", description="XTend telemetry receiver")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port", help="serial port of the ground XTend (e.g. /dev/ttyUSB0, COM5)")
    src.add_argument("--file", help="replay a recorded raw byte stream")
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--record", help="save the raw bytes received (serial only)")
    ap.add_argument("--csv", help="write decoded samples (t, bus, message, signal, value)")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    rx = Receiver()
    rec = open(a.record, "ab") if a.record and a.port else None
    out = open(a.csv, "w", newline="") if a.csv else None
    w = csv.writer(out) if out else None
    if w:
        w.writerow(["t", "bus", "message", "signal", "value"])
    chunks = iter_chunks_serial(a.port, a.baud, rec) if a.port else iter_chunks_file(a.file)
    n = 0
    try:
        for chunk in chunks:
            for d in rx.feed(chunk):
                n += 1
                if w:
                    for k, v in d.signals.items():
                        w.writerow([f"{d.t:.3f}", d.bus, d.name, k, v])
                if not a.quiet and a.port:
                    print(f"{d.t:9.3f} {d.name:<16} " + " ".join(f"{k}={v:.4g}" for k, v in d.signals.items()))
    except KeyboardInterrupt:
        pass
    finally:
        for f in (rec, out):
            if f:
                f.close()
    print(f"{n} messages decoded; " + ", ".join(f"{k}={v}" for k, v in rx.stats().items()), file=sys.stderr)
    for t in rx.texts:
        print(f"text: {t}", file=sys.stderr)
    return 0
