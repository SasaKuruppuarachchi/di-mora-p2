"""Convert a main-board SD log (LOGnnnnn.DPL) to CSV or Parquet.

Layouts:
  long   one row per signal sample: t, bus, message, signal, value
         (single file; easy to filter, works for any message mix)
  wide   one file per message: t, <signal columns>   (default)

Parquet needs pandas + pyarrow (pip install 'dimora-daq[parquet]').
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from .dbc import Decoder
from .protocol import iter_log


def decode_log(path):
    """Yield Decoded samples from an SD log."""
    dec = Decoder()
    for r in iter_log(path):
        d = dec.decode(r.t, r.bus, r.frame_id, r.data)
        if d is not None:
            yield d


def to_tables(path) -> dict[str, dict[str, list]]:
    """Return {message_name: {"t": [...], signal: [...]}}. Pseudo-bus 2 names get an INTERNAL_ prefix."""
    tables: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for d in decode_log(path):
        name = d.name if d.bus != 2 else f"INTERNAL_{d.name}"
        tab = tables[name]
        tab["t"].append(d.t)
        for k, v in d.signals.items():
            tab[k].append(float(v))
    return tables


def convert(path, out, fmt: str = "csv", layout: str = "wide") -> list[Path]:
    path, out = Path(path), Path(out)
    written: list[Path] = []
    if layout == "long":
        rows = ((d.t, d.bus, d.name, k, float(v)) for d in decode_log(path) for k, v in d.signals.items())
        target = out if out.suffix else out.with_suffix("." + ("parquet" if fmt == "parquet" else "csv"))
        target.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "parquet":
            import pandas as pd
            pd.DataFrame(list(rows), columns=["t", "bus", "message", "signal", "value"]).to_parquet(target)
        else:
            with open(target, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["t", "bus", "message", "signal", "value"])
                w.writerows(rows)
        return [target]

    out.mkdir(parents=True, exist_ok=True)
    for name, tab in sorted(to_tables(path).items()):
        cols = list(tab.keys())
        if fmt == "parquet":
            import pandas as pd
            target = out / f"{name}.parquet"
            pd.DataFrame(tab).to_parquet(target)
        else:
            target = out / f"{name}.csv"
            with open(target, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(cols)
                w.writerows(zip(*(tab[c] for c in cols)))
        written.append(target)
    return written


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dimora-daq log2csv", description=__doc__.splitlines()[0])
    ap.add_argument("log", help="LOGnnnnn.DPL from the main board SD card")
    ap.add_argument("out", help="output directory (wide) or file (long)")
    ap.add_argument("--format", choices=["csv", "parquet"], default="csv")
    ap.add_argument("--layout", choices=["wide", "long"], default="wide")
    a = ap.parse_args(argv)
    files = convert(a.log, a.out, a.format, a.layout)
    print(f"wrote {len(files)} file(s) to {a.out}")
    return 0
