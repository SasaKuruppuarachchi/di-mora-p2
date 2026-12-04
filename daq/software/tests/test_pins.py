"""The firmware pin headers must match daq/spec/pinmap.yaml (owned by the hardware design)."""
import re

import pytest

from conftest import DAQ

yaml = pytest.importorskip("yaml")

BOARDS = {
    "main_control_board": DAQ / "firmware" / "main-control-board" / "include" / "pins.h",
    "wheel_sensor_board": DAQ / "firmware" / "wheel-node" / "include" / "pins.h",
}
# Header constants that are not per-board pin entries, mapped to their YAML source.
EXTRA = {
    "CFG_CAN0_BITRATE": ("can_buses", "CAN0", "bitrate_bps"),
    "CFG_CAN1_BITRATE": ("can_buses", "CAN1", "bitrate_bps"),
}
LOCAL_ONLY = {"CFG_BRAKE_IR_ALT_ADDR"}  # MLX90614 address, documented in the pinmap note text


def _header(path):
    out = {}
    for m in re.finditer(r"constexpr\s+\w+\s+(PIN|CFG)_(\w+)\s*=\s*(0x[0-9A-Fa-f]+|\d+)", path.read_text()):
        out[f"{m.group(1)}_{m.group(2)}"] = int(m.group(3), 0)
    return out


@pytest.mark.parametrize("board", list(BOARDS))
def test_pins_match_pinmap(board):
    pm = yaml.safe_load((DAQ / "spec" / "pinmap.yaml").read_text())
    b = pm["boards"][board]
    hdr = _header(BOARDS[board])
    for name, val in hdr.items():
        kind, key = name.split("_", 1)
        if name in LOCAL_ONLY:
            continue
        if name in EXTRA:
            a, c, d = EXTRA[name]
            assert pm[a][c][d] == val, name
        elif key == "ADC_BITS":
            assert b["adc_bits"] == val
        else:
            entry = b["pins"][key]
            expected = entry["pin"] if kind == "PIN" else entry["value"]
            assert expected == val, f"{board}.{key}: pinmap {expected} != header {val}"
    # Every physical pin in the YAML is used by the firmware header.
    for key, entry in b["pins"].items():
        if isinstance(entry, dict) and "pin" in entry:
            assert f"PIN_{key}" in hdr, f"{board}.{key} missing from {BOARDS[board].name}"
