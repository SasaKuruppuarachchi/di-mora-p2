"""Live pit dashboard (matplotlib) for the XTend telemetry stream.

    dimora-daq dash --port /dev/ttyUSB0 --baud 9600       # live from the radio
    dimora-daq dash --file run1.bin                        # replay a recording at link speed
    dimora-daq dash --sim                                  # synthetic lap, no hardware needed
    dimora-daq dash --sim --snapshot dash.png              # render once, headless

Panels: EKF track map, speed, engine rpm, damper positions, tyre-band
temperatures (4 corners x inner/middle/outer) and brake disc temperatures.
The 2018 original was a C# WinForms logger with video sync; this is a light
2026 stand-in with only matplotlib as a GUI dependency.
"""
from __future__ import annotations

import argparse
import os
import tempfile
import threading
from collections import deque

import numpy as np

from .dbc import CORNERS, Decoded
from .telemetry import Receiver, iter_chunks_file, iter_chunks_serial

HISTORY_S = 60.0
C_EKF, C_GPS = "#257de0", "#f47230"
C_CORNERS = ["#257de0", "#f47230", "#00b894", "#f2a600"]  # FL FR RL RR, fixed order


class DashboardModel:
    """Holds the latest values and short histories; fed with Decoded samples."""

    def __init__(self, history_s: float = HISTORY_S):
        self.history_s = history_s
        n = 4000
        self.track = deque(maxlen=20000)
        self.speed = deque(maxlen=n)
        self.rpm = deque(maxlen=n)
        self.damper = [deque(maxlen=n) for _ in CORNERS]
        self.tyre = np.full((4, 3), np.nan)
        self.brake = np.full(4, np.nan)
        self.gear = None
        self.t_last = 0.0
        self.count = 0
        self.lock = threading.Lock()

    def ingest(self, items: list[Decoded]):
        with self.lock:
            for d in items:
                self.count += 1
                self.t_last = max(self.t_last, d.t)
                s, n = d.signals, d.name
                if n == "STATE_POS":
                    self.track.append((s["PosX"], s["PosY"]))
                elif n == "STATE_VEL":
                    self.speed.append((d.t, s["Speed"] * 3.6))
                elif n == "HT_RPM_MAP_TPS":
                    self.rpm.append((d.t, s["EngineSpeed"]))
                elif n == "GEAR_STATUS":
                    self.gear = int(s["Gear"])
                elif n.startswith("WHEEL_FAST_"):
                    self.damper[CORNERS.index(n[-2:])].append((d.t, s["DamperPos"]))
                elif n.startswith("WHEEL_TYRE_"):
                    self.tyre[CORNERS.index(n[-2:])] = [s["TyreInner"], s["TyreMiddle"], s["TyreOuter"]]
                elif n.startswith("WHEEL_BRAKE_"):
                    self.brake[CORNERS.index(n[-2:])] = s["BrakeDiscTemp"]


def _recent(dq, t_last, span):
    if not dq:
        return np.array([]), np.array([])
    a = np.array(dq)
    k = a[:, 0] >= t_last - span
    return a[k, 0], a[k, 1]


class DashboardView:
    def __init__(self, model: DashboardModel, label: str = ""):
        import matplotlib.pyplot as plt

        self.m = model
        self.label = label
        self.fig, ax = plt.subplots(2, 3, figsize=(14, 8))
        self.fig.canvas.manager.set_window_title("DI-MORA P2 DAQ (2026 reconstruction)") \
            if getattr(self.fig.canvas, "manager", None) else None
        for a in ax.flat:
            a.grid(True, color="#e6e6e6", lw=0.6)
            a.set_axisbelow(True)
            for sp in ("top", "right"):
                a.spines[sp].set_visible(False)
        self.ax = ax
        a = ax[0, 0]
        (self.l_track,) = a.plot([], [], color=C_EKF, lw=1)
        (self.l_car,) = a.plot([], [], "o", color=C_GPS, ms=8)
        a.set_aspect("equal", adjustable="datalim")
        a.set_title("Track (EKF position)")
        a.set_xlabel("east (m)")
        a.set_ylabel("north (m)")
        a = ax[0, 1]
        (self.l_speed,) = a.plot([], [], color=C_EKF, lw=1.5)
        a.set_title("Speed (km/h)")
        a.set_xlabel("time (s)")
        a = ax[0, 2]
        (self.l_rpm,) = a.plot([], [], color=C_EKF, lw=1.5)
        a.set_title("Engine speed (rpm)")
        a.set_xlabel("time (s)")
        a = ax[1, 0]
        self.l_damp = [a.plot([], [], color=c, lw=1, label=n)[0] for c, n in zip(C_CORNERS, CORNERS)]
        a.legend(fontsize=8, ncol=4, loc="upper left")
        a.set_title("Damper position (mm)")
        a.set_xlabel("time (s)")
        a = ax[1, 1]
        self.im = a.imshow(np.full((4, 3), 25.0), cmap="Oranges", vmin=20, vmax=90, aspect="auto")
        a.set_xticks(range(3), ["inner", "middle", "outer"])
        a.set_yticks(range(4), CORNERS)
        a.grid(False)
        self.tyre_txt = [[a.text(j, i, "", ha="center", va="center", fontsize=10) for j in range(3)]
                         for i in range(4)]
        a.set_title("Tyre surface temperature (C)")
        a = ax[1, 2]
        self.bars = a.bar(CORNERS, np.zeros(4), color="#9c9c9c", width=0.6)
        self.bar_txt = [a.text(i, 0, "", ha="center", va="bottom", fontsize=9) for i in range(4)]
        a.set_ylim(0, 500)
        a.set_title("Brake disc temperature (C)")
        self.title = self.fig.suptitle("")
        self.fig.tight_layout(rect=(0, 0, 1, 0.95))

    def update(self, *_):
        m = self.m
        with m.lock:
            tl = m.t_last
            if m.track:
                tr = np.array(m.track)
                self.l_track.set_data(tr[:, 0], tr[:, 1])
                self.l_car.set_data([tr[-1, 0]], [tr[-1, 1]])
                a = self.ax[0, 0]
                a.relim()
                a.autoscale_view()
            for line, dq, a in ((self.l_speed, m.speed, self.ax[0, 1]), (self.l_rpm, m.rpm, self.ax[0, 2])):
                t, v = _recent(dq, tl, m.history_s)
                line.set_data(t, v)
                if t.size:
                    a.set_xlim(max(0.0, tl - m.history_s), max(tl, 1.0))
                    a.set_ylim(0, max(10.0, float(v.max()) * 1.1))
            lo, hi = np.inf, -np.inf
            for line, dq in zip(self.l_damp, m.damper):
                t, v = _recent(dq, tl, 10.0)
                line.set_data(t, v)
                if v.size:
                    lo, hi = min(lo, v.min()), max(hi, v.max())
            if np.isfinite(lo):
                a = self.ax[1, 0]
                a.set_xlim(max(0.0, tl - 10.0), max(tl, 1.0))
                a.set_ylim(lo - 2, hi + 2)
            self.im.set_data(np.nan_to_num(m.tyre, nan=20.0))
            for i in range(4):
                for j in range(3):
                    v = m.tyre[i, j]
                    self.tyre_txt[i][j].set_text("--" if np.isnan(v) else f"{v:.0f}")
                b = m.brake[i]
                h = 0.0 if np.isnan(b) else float(b)
                self.bars[i].set_height(h)
                self.bar_txt[i].set_position((i, h))
                self.bar_txt[i].set_text("--" if np.isnan(b) else f"{b:.0f}")
            gear = "N" if m.gear == 0 else ("-" if m.gear in (None, 15) else str(m.gear))
            self.title.set_text(f"DI-MORA P2 DAQ  t={tl:7.1f}s  gear {gear}  "
                                f"msgs {m.count}  (2026 reconstruction){self.label}")
        return []


def _pump(chunks, rx: Receiver, model: DashboardModel, stop: threading.Event):
    for chunk in chunks:
        if stop.is_set():
            return
        model.ingest(rx.feed(chunk))


def _sim_stream(track: str) -> bytes:
    from . import sim

    tr = sim.make_trajectory(track, laps=2)
    s = sim.simulate_sensors(tr)
    est = sim.run_ekf(s)
    return sim.telemetry_stream(sim.can_records(tr, s, est))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dimora-daq dash", description="Live DAQ dashboard")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port")
    src.add_argument("--file")
    src.add_argument("--sim", action="store_true", help="replay a synthetic lap")
    ap.add_argument("--track", default="circuit", choices=["circuit", "skidpad"])
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--speed", type=float, default=1.0, help="replay speed factor for --file/--sim")
    ap.add_argument("--snapshot", help="ingest everything, save one PNG and exit (headless)")
    a = ap.parse_args(argv)

    import matplotlib
    if a.snapshot:
        matplotlib.use("Agg")

    model, rx = DashboardModel(), Receiver()
    label = "  SIMULATED DATA" if a.sim else ""
    if a.sim:
        with tempfile.NamedTemporaryFile(prefix="dimora_sim_", suffix=".bin", delete=False) as f:
            f.write(_sim_stream(a.track))
        a.file = f.name
    try:
        return _run(a, model, rx, label)
    finally:
        if a.sim:
            os.unlink(a.file)


def _run(a, model, rx, label):
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation

    if a.snapshot:
        if a.port:
            raise SystemExit("--snapshot needs --file or --sim")
        for chunk in iter_chunks_file(a.file):
            model.ingest(rx.feed(chunk))
        view = DashboardView(model, label)
        view.update()
        view.fig.savefig(a.snapshot, dpi=100)
        print(f"wrote {a.snapshot}; " + ", ".join(f"{k}={v}" for k, v in rx.stats().items()))
        return 0

    stop = threading.Event()
    if a.port:
        chunks = iter_chunks_serial(a.port, a.baud)
    else:
        bps = a.baud / 10 * a.speed  # pace like the radio link (8N1 = 10 bits/byte)
        chunks = iter_chunks_file(a.file, chunk=64, realtime_bps=bps)
    th = threading.Thread(target=_pump, args=(chunks, rx, model, stop), daemon=True)
    th.start()
    view = DashboardView(model, label)
    _anim = FuncAnimation(view.fig, view.update, interval=200, cache_frame_data=False)  # noqa: F841
    plt.show()
    stop.set()
    return 0
