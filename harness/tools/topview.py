#!/usr/bin/env python3
"""Top and side view of the harness routing, from the CAD geometry (runs in the docker image).

Writes img/harness-routing.svg and .png. The frame is the chassis occupancy grid from
geometry/car_geometry.json; components are the CAD bounding boxes; harness branches are
drawn as straight segments between the route points used for the length estimate.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import defs  # noqa: E402
from geometry import LOC  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = json.load(open(os.path.join(ROOT, "geometry", "car_geometry.json")))
CL = 381.0
COL = {"main": "#d62728", "ecu": "#1f77b4", "chassis-front": "#2ca02c", "steering-wheel": "#9467bd",
       "rear-gear": "#ff7f0e", "corner-fl": "#8c564b", "corner-fr": "#8c564b", "corner-rl": "#8c564b", "corner-rr": "#8c564b"}
OFF = {"main": -12, "ecu": -4, "chassis-front": 4, "rear-gear": 12, "steering-wheel": 0}


def grid(g):
    rows = []
    for r in g["rle"]:
        v, out = r[0], []
        for n in r[1:]:
            out += [v] * n
            v = 1 - v
        rows.append(out)
    return rows


def top(p):      # front to the left, vehicle right side at the top
    return p[1], CL - p[0]


def side(p):     # front to the left, up is up
    return p[1], p[2]


def draw(ax, proj, gkey, extent_fn):
    g = G[gkey]
    rows = grid(g)
    ox, oy = g["origin"]
    c = g["cell_mm"]
    xs, ys = [], []
    for j, row in enumerate(rows):
        for i, v in enumerate(row):
            if v:
                a, b = ox + i * c, oy + j * c
                xs.append(a)
                ys.append(b)
    X, Y = extent_fn(xs, ys)
    ax.scatter(X, Y, s=2.2, c="#b0b0b0", marker="s", linewidths=0, zorder=0)
    for k, comp in G["components"].items():
        if k in ("seat", "engine_block", "intake", "drivetrain", "pedal_box"):
            fc, a = "#eeeeee", 0.6
        else:
            fc, a = "#fff2a8", 0.9
        mn, mx = comp["min"], comp["max"]
        p0, p1 = proj(mn), proj(mx)
        ax.add_patch(Rectangle((min(p0[0], p1[0]), min(p0[1], p1[1])), abs(p1[0] - p0[0]), abs(p1[1] - p0[1]),
                               fc=fc, ec="#777777", lw=0.6, alpha=a, zorder=1))
    for hn in defs.ORDER:
        h = defs.H[hn]
        for cab in h.cables.values():
            pts = [proj(LOC[r][0]) if isinstance(r, str) else proj(r) for r in cab["_route"]]
            if len(pts) < 2:
                continue
            o = OFF.get(hn, 0)
            ax.plot([p[0] for p in pts], [p[1] + o for p in pts], color=COL[hn], lw=1.6, alpha=0.85, zorder=3,
                    solid_capstyle="round")
    seen = set()
    for hn in defs.ORDER:
        for des, cdef in defs.H[hn].connectors.items():
            if cdef.get("style") == "simple" or des in seen:
                continue
            seen.add(des)
            p = proj(LOC[cdef["_loc"]][0])
            ax.plot(*p, "o", ms=3, color="black", zorder=4)


def main():
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(17, 13), gridspec_kw={"height_ratios": [1.45, 1]})
    draw(a1, top, "frame_top", lambda xs, ys: (ys, [CL - x for x in xs]))
    draw(a2, side, "frame_side", lambda xs, ys: (xs, ys))
    lab = {"BAT": "battery", "FB": "fuse/relay box", "ECU": "ECU", "MCB": "main + power board", "ETC": "ETC+BSPD",
           "GCU": "GCU", "DASH": "dash", "LVMS": "LVMS +\nside SD btn", "XFL": "XFL", "XFR": "XFR", "XRL": "XRL", "XRR": "XRR",
           "UFL": "FL board", "UFR": "FR board", "URL": "RL board", "URR": "RR board", "APPS": "pedal box",
           "TB": "DV-E5", "WBC": "wideband", "IGN": "igniter", "REC": "rectifier", "BOOST": "48 V boost", "FAN": "fan",
           "FW": "firewall grommet", "FWX": "XEG", "FWC": "XFW1", "BL": "brake light", "INERTIA": "inertia sw", "FPUMP": "fuel pump", "GA": "gear actuator",
           "CCU": "clutch ctrl unit", "CMOT": "clutch motor"}
    for k, t in lab.items():
        x, y = top(LOC[k][0])
        a1.annotate(t, (x, y), xytext=(4, 4), textcoords="offset points", fontsize=7.5, zorder=5)
    for k in ("BAT", "ECU", "MCB", "DASH", "GCU", "TB", "BL", "FAN", "APPS", "LVMS", "GA", "CCU"):
        x, y = side(LOC[k][0])
        a2.annotate(lab[k], (x, y), xytext=(4, 4), textcoords="offset points", fontsize=7.5, zorder=5)
    a1.set_title("DI-MORA P2 harness routing, top view (2026 reconstruction; frame and yellow boxes from the 2018 CAD, "
                 "sensor/corner positions estimated)", fontsize=10)
    a1.set_xlabel("Y (mm, STEP frame) - front of car to the LEFT")
    a1.set_ylabel("lateral offset from centreline (mm)\n+ = vehicle RIGHT")
    a2.set_title("side view (from the vehicle right)", fontsize=10)
    a2.set_xlabel("Y (mm)")
    a2.set_ylabel("Z (mm)")
    for a in (a1, a2):
        a.set_aspect("equal")
        a.grid(True, lw=0.3, alpha=0.4)
        a.set_xlim(-3250, -650)
    a1.set_ylim(-700, 700)
    a2.set_ylim(600, 1800)
    handles = [plt.Line2D([], [], color=COL[h], lw=2, label=h) for h in
               ("main", "ecu", "chassis-front", "steering-wheel", "rear-gear", "corner-fl")]
    handles[-1].set_label("corner-fl/fr/rl/rr")
    a1.legend(handles=handles, loc="upper right", fontsize=8, ncol=3)
    fig.tight_layout()
    os.makedirs(os.path.join(ROOT, "img"), exist_ok=True)
    fig.savefig(os.path.join(ROOT, "img", "harness-routing.svg"))
    fig.savefig(os.path.join(ROOT, "img", "harness-routing.png"), dpi=110)


if __name__ == "__main__":
    main()
