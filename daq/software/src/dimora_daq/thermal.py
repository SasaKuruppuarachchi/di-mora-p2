"""Tyre-temperature band extraction. Python twin of dimora::tyreBands (dimora_signal.h).

Useful on the PC for raw AMG8833 frames, e.g. the 2018 prototype's serial CSV
stream (daq/legacy-2018/tyre-thermal), which prints 8 rows of 8 values then 'N'.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class TyreBands:
    inner: float
    middle: float
    outer: float
    max: float
    saturated: bool


def tyre_bands(grid, inboard_is_col0: bool, rows=(2, 5), cols=(0, 7), saturation_c=99.5) -> TyreBands:
    """saturation_c: 99.5 for the 2026 AMG8834 (object -20..100 C); pass 79.5 for 2018 AMG8833 frames (0..80 C)."""
    g = np.asarray(grid, dtype=float).reshape(8, 8)
    tread = g[rows[0]:rows[1] + 1, cols[0]:cols[1] + 1]
    colmean = tread.mean(axis=0)
    ncol = colmean.size
    edge = (ncol + 1) // 3
    a = colmean[:edge].mean()
    z = colmean[ncol - edge:].mean()
    mid = colmean[edge:ncol - edge]
    m = mid.mean() if mid.size else 0.5 * (a + z)
    inner, outer = (a, z) if inboard_is_col0 else (z, a)
    return TyreBands(float(inner), float(m), float(outer), float(tread.max()),
                     bool((tread >= saturation_c).any()))


def parse_legacy_frames(text: str):
    """Yield 8x8 arrays from the 2018 prototype's serial output ('t,t,...,\\n' x 8 then 'N')."""
    for block in text.split("N"):
        vals = [v for v in block.replace("\r", "").replace("\n", ",").split(",") if v.strip()]
        try:
            nums = [float(v) for v in vals]
        except ValueError:
            continue
        if len(nums) == 64:
            yield np.array(nums).reshape(8, 8)
