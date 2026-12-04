"""Load the DI-MORA P2 DBC files and decode raw CAN frames with cantools."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cantools

CAN1_DBC = "di_mora_p2_can1.dbc"
CAN0_DBC = "di_mora_p2_can0_haltech.dbc"
CORNERS = ("FL", "FR", "RL", "RR")


def dbc_dir() -> Path:
    """Find the directory holding the DBC files.

    Order: $DIMORA_DBC_DIR, the copy bundled into an installed wheel
    (dimora_daq/can_dbc), then the repository layout daq/spec/can_dbc.
    """
    env = os.environ.get("DIMORA_DBC_DIR")
    if env:
        return Path(env)
    here = Path(__file__).resolve().parent
    bundled = here / "can_dbc"
    if (bundled / CAN1_DBC).exists():
        return bundled
    for parent in here.parents:
        cand = parent / "spec" / "can_dbc"
        if (cand / CAN1_DBC).exists():
            return cand
    raise FileNotFoundError("DBC files not found; set DIMORA_DBC_DIR to daq/spec/can_dbc")


@lru_cache(maxsize=None)
def load_can1() -> cantools.database.can.Database:
    return cantools.database.load_file(str(dbc_dir() / CAN1_DBC))


@lru_cache(maxsize=None)
def load_can0() -> cantools.database.can.Database:
    return cantools.database.load_file(str(dbc_dir() / CAN0_DBC))


def db_for_bus(bus: int) -> cantools.database.can.Database:
    """Bus 0 = ECU (Haltech), bus 1 = CAN1, bus 2 = main-board internal (CAN1 IDs)."""
    return load_can0() if bus == 0 else load_can1()


@dataclass
class Decoded:
    t: float          # seconds
    bus: int
    frame_id: int
    name: str
    signals: dict


class Decoder:
    """Decodes (bus, id, data) to named physical signals. Unknown IDs return None."""

    def __init__(self):
        self._dbs = {0: load_can0(), 1: load_can1(), 2: load_can1()}
        self.unknown = 0
        self.errors = 0

    def decode(self, t: float, bus: int, frame_id: int, data: bytes) -> Decoded | None:
        db = self._dbs.get(bus)
        if db is None:
            self.unknown += 1
            return None
        try:
            msg = db.get_message_by_frame_id(frame_id)
        except KeyError:
            self.unknown += 1
            return None
        try:
            sig = msg.decode(bytes(data).ljust(msg.length, b"\0")[: msg.length],
                             decode_choices=False, scaling=True)
        except Exception:  # noqa: BLE001 - malformed payloads are counted, not fatal
            self.errors += 1
            return None
        return Decoded(t, bus, frame_id, msg.name, sig)


def encode(bus: int, name: str, signals: dict) -> tuple[int, bytes]:
    """Encode a message by name; returns (frame_id, data)."""
    msg = db_for_bus(bus).get_message_by_name(name)
    return msg.frame_id, msg.encode(signals, scaling=True, strict=False)
