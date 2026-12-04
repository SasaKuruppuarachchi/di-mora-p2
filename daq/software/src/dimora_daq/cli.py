"""Command-line entry point: dimora-daq <command> [options]."""
from __future__ import annotations

import sys

from . import RECONSTRUCTION_NOTICE

COMMANDS = {
    "rx": ("telemetry", "receive / replay the XTend telemetry stream"),
    "dash": ("dashboard", "live pit dashboard (matplotlib)"),
    "log2csv": ("logconv", "convert an SD log (.DPL) to CSV or Parquet"),
    "sim": ("sim", "synthetic lap: sensors -> EKF -> plot / log / telemetry"),
    "codegen": (None, "regenerate firmware C pack/unpack code from the DBC"),
}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help") or argv[0] not in COMMANDS:
        print(RECONSTRUCTION_NOTICE)
        print("usage: dimora-daq <command> [options]\n")
        for k, (_, h) in COMMANDS.items():
            print(f"  {k:<8} {h}")
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "codegen":
        from . import codegen
        return codegen.run(check="--check" in rest)
    import importlib
    mod = importlib.import_module(f".{COMMANDS[cmd][0]}", __package__)
    return mod.main(rest)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
