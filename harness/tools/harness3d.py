#!/usr/bin/env python3
"""3D model of the DI-MORA P2 wiring harness for SolidCraft, in the frame of the car's STEP.

Every cable in defs.py has a route through the location keys in geometry.LOC (the same
routes the cut lengths come from). This script turns those routes into SolidCraft batch files
(cad/harness/batch/*.json), one per harness plus one for the firewall. Each harness batch:

  1. makes a component "Harness <name>" and a 3D sketch "Route <name>" in it, with one 3D line
     (sketch.line3d) per bundle segment between two route points, all fixed (0 DOF);
  2. sweeps a pipe (solid.pipe) along each line, with the bundle diameter of that segment
     (bundle_od() of every cable sharing it);
  3. puts a sphere at every interior route node (bundle junctions and bends);
  4. adds a box per connector (solid.box) at its location, sized from its pin count, long side
     along the cable leaving it; splices and backbone tees are short sleeves;
  5. colours the component.

The firewall batch makes a 1 mm aluminium firewall on the engine side of the main hoop, closing
the hoop below the shoulder-harness bar and stopping under the seat, with ONE hole: a grommet on
the centreline above the floor tube, through which every driver-cell <-> engine-bay cable runs.

Run the batches in SolidCraft after inserting cad/step/DI-MORA_P2_Chassis_ColumnMount.step
(unzipped) with file.insert_step {flatten: true}; harness/README.md, "3D model", has the steps.
Also writes harness/calc/harness-3d.tsv: per-cable 3D path length against the cut length.

STEP frame: +X = vehicle left (centreline X = 381), -Y = forward, +Z = up, mm.

Assumptions (2026; the 2018 team never modelled the harness):
  * Segments run straight between route points, which were picked along frame tubes; the model
    is a centreline routing, not clipped to the tubes. Cut lengths stay as computed in model.py
    (1.10 x Manhattan + 0.10 m), which is always more than the 3D path.
  * Harnesses that share route nodes are drawn side by side, offset per harness (OFF, same order
    as the top view), so each loom stays visible. Through the firewall grommet they are packed
    2 x 2 around the hole centre instead, and the hole is sized to the pack.
  * Wire ODs: SAE J1128 thin-wall (TXL) for 26-10 AWG (28 AWG ribbon 0.9 mm), GXL 8 AWG, SGX 6 AWG.
  * Multi-core and screened cables: core 1.2 x sqrt(n) x d (2 x d for a pair) + 0.5 mm jacket
    wall + 0.2 mm screen. Loose wires count individually.
  * Loom OD = 1.2 x sqrt(sum of OD^2) for two or more items + 0.6 mm DR-25 heat-shrink wall.
  * Connector bodies are generic boxes (4 mm pitch, up to two rows), not the real housings.
  * Firewall outline: the main-hoop tubes and floor tube in the STEP (tube faces at Y -1536 and
    -1511), panel on the engine side (Y -1511 to -1510). Its top edge stops under the gear controller
    (mounted on the hoop) and the seat back, which crosses the hoop plane higher up.

Usage: python3 -I harness/tools/harness3d.py   (pure Python, no SolidCraft needed to generate)
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import defs  # noqa: E402
from geometry import LOC, NODES  # noqa: E402
from model import route_m  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
OUT_DIR = os.path.join(REPO, "cad", "harness", "batch")
OUT_TSV = os.path.join(REPO, "harness", "calc", "harness-3d.tsv")

COL = {"main": "#d62728", "ecu": "#1f77b4", "chassis-front": "#2ca02c", "steering-wheel": "#9467bd",
       "rear-gear": "#ff7f0e", "corner-fl": "#8c564b", "corner-fr": "#8c564b", "corner-rl": "#8c564b",
       "corner-rr": "#8c564b"}
OFF = {"main": -12, "ecu": -4, "chassis-front": 4, "rear-gear": 12, "steering-wheel": 0}
OFF_SCALE = 1.5          # mm of offset per unit, in X and Z
NO_OFFSET = {"FWX"}      # mated inline connectors of two harnesses: both halves at the same point
CONN_COLOR = "#2b2b2b"

WIRE_OD = {28: 0.90, 26: 1.00, 24: 1.10, 22: 1.25, 20: 1.40, 18: 1.60, 16: 1.85, 14: 2.25, 12: 2.75, 10: 3.50,
           8: 4.80, 6: 6.20}
SLEEVE = 0.6
MIN_OD = 3.0

# firewall: plane and outline (X, Z) inside the main-hoop tubes, from the STEP bodies
FW_Y0, FW_T = -1511.0, 1.0       # engine-side face of the hoop tubes; panel 1 mm thick toward +Y
FW_TOP = 1055.0                  # under the GCU (on the hoop, Z 1058 up) and the seat back (crosses above Z 1083)
FW_OUTLINE = [(176, 737), (586, 737), (686, 961), (686, FW_TOP), (77, FW_TOP), (77, 961)]
GROMMET_WALL = 4.0               # rubber grommet: hole = pack + 2 x 1 mm clearance; flange = hole + 2 x wall


def awg(c):
    return int(str(c["gauge"]).split()[0])


def cable_items(c):
    n, d, t = len(c["colors"]), WIRE_OD[awg(c)], c["type"]
    jacketed = n > 1 and any(w in t for w in ("screen", "jacket", "core", "coiled"))
    if not jacketed:
        return [d] * n
    core = 2 * d if n == 2 else 1.2 * math.sqrt(n) * d
    return [core + 2 * 0.5 + (0.2 if ("screen" in t or c.get("shield")) else 0)]


def bundle_od(items):
    od = items[0] if len(items) == 1 else 1.2 * math.sqrt(sum(x * x for x in items)) + 2 * SLEEVE
    return max(MIN_OD, od)


def r1(x):
    return round(x, 1)


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def norm(v):
    return math.sqrt(sum(x * x for x in v))


def clean(route):
    return [x for i, x in enumerate(route) if i == 0 or x != route[i - 1]]


GEO = json.load(open(os.path.join(os.path.dirname(HERE), "geometry", "car_geometry.json")))["components"]
# connectors that plug into a face of a CAD component: (component, face). The connector body sits on
# that face, mating axis along its normal, and the cable leaves along the normal from LEAD out.
FACE = {"BAT": ("battery_box", "+z"), "FB": ("fuse_box", "+z"), "ECU": ("ecu", "+z"), "REC": ("rectifier", "+z"),
        "IGN": ("igniter", "+z"), "WBC": ("wideband_controller", "+z"), "MCB": ("mcb_enclosure", "+z"),
        "ETC": ("etc_box", "+z"), "COIL1": ("ignition_coil_1", "+z"), "COIL2": ("ignition_coil_2", "+z"),
        "GCU": ("gear_controller", "-z"), "DASH": ("dash", "-y"), "GA": ("gear_actuator", "+x")}
LEAD = 22.0              # connector body length along the mating axis
FW_LEAD = 30.0           # straight run either side of the grommet, on the grommet axis


def face_frame(key):
    comp, f = FACE[key]
    b = GEO[comp]
    ax = "xyz".index(f[1])
    sgn = 1 if f[0] == "+" else -1
    p = list(b["centre"])
    p[ax] = b["max"][ax] if sgn > 0 else b["min"][ax]
    others = [i for i in range(3) if i != ax]
    side = max(others, key=lambda i: b["max"][i] - b["min"][i])      # stack along the longer side
    return p, ax, sgn, side


def conn_dims(c, rr=1.5):
    """(along the mating axis, across: stacking side, across: third axis), mm."""
    n = len(c["pins"])
    if c["type"] in ("Splice", "Backbone tee"):
        return [30.0, 2 * rr + 3, 2 * rr + 3]
    rows = 1 if n <= 3 else 2
    return [LEAD, min(70.0, max(10.0, math.ceil(n / rows) * 4 + 6)), rows * 5 + 6.0]


def route3d(route):
    """The cable's route for the 3D model: FW becomes a straight run through the grommet."""
    r = clean(route)
    out = []
    for i, k in enumerate(r):
        if k == "FW":
            prev = r[i - 1] if i else r[i + 1]
            front = LOC[prev][0][1] < LOC["FW"][0][1]
            if not i:
                front = not front
            out += ["FW-", "FW+"] if front else ["FW+", "FW-"]
        else:
            out.append(k)
    return out


class Model:
    def __init__(self):
        self.edges = {}          # hn -> {(a, b): [od items, cables]}
        for hn in defs.ORDER:
            e = {}
            for k, c in defs.H[hn].cables.items():
                r = route3d(c["_route"])
                for a, b in zip(r, r[1:]):
                    key = tuple(sorted((a, b)))
                    e.setdefault(key, [[], []])
                    e[key][0].extend(cable_items(c))
                    e[key][1].append(k)
            self.edges[hn] = e
        # firewall pack: the harness bundles through the grommet, 2 x 2 around the hole centre
        self.fw = {}
        ods = {hn: bundle_od(e[("FW+", "FW-")][0]) for hn, e in self.edges.items() if ("FW+", "FW-") in e}
        a = max(ods.values()) / 2 + 0.5
        slots = [(-a, -a), (a, -a), (-a, a), (a, a)]
        assert len(ods) <= 4, ods
        for (hn, od), s in zip(sorted(ods.items(), key=lambda x: OFF.get(x[0], 0)), slots):
            self.fw[hn] = (s[0], 0.0, s[1])
        self.fw_pack_od = 2 * (a * math.sqrt(2) + max(ods.values()) / 2)
        self.hole = self.fw_pack_od + 2.0
        self.fw_ods = ods
        # one stacking slot per connector designator at each location, shared by all harnesses, so
        # the two halves of a mated inline connector land on the same spot; stacks are centred
        # (on a component face: a grid that keeps within the face where it can)
        by_loc = {}
        for hn in defs.ORDER:
            for des, c in defs.H[hn].connectors.items():
                by_loc.setdefault(c["_loc"], {})[des] = conn_dims(c)
        self.stack = {}
        for loc, ds in by_loc.items():
            names = sorted(ds)
            ps = max(d[1] for d in ds.values()) + 3
            po = max(d[2] for d in ds.values()) + 3
            ncol = len(names)
            if loc in FACE:
                _, ax, _, side = face_frame(loc)
                b = GEO[FACE[loc][0]]
                other = [i for i in range(3) if i not in (ax, side)][0]
                ncol = max(1, min(len(names), int((b["max"][side] - b["min"][side] + 3) // ps)))
                nrow = math.ceil(len(names) / ncol)
                if nrow * po > b["max"][other] - b["min"][other] + 3:      # too many rows: widen instead
                    nrow = max(1, int((b["max"][other] - b["min"][other] + 3) // po))
                    ncol = math.ceil(len(names) / nrow)
            nrow = math.ceil(len(names) / ncol)
            for i, d in enumerate(names):
                r, k = divmod(i, ncol)
                nk = min(ncol, len(names) - r * ncol)
                self.stack[(loc, d)] = ((k - (nk - 1) / 2) * ps, (r - (nrow - 1) / 2) * po)

    def pos(self, hn, key):
        if key in ("FW-", "FW+"):
            fx, _, fz = LOC["FW"][0]
            o = self.fw[hn]
            y = FW_Y0 + FW_T / 2 + (FW_LEAD if key == "FW+" else -FW_LEAD)
            return [fx + o[0], y, fz + o[2]]
        if key in FACE:
            p, ax, sgn, _ = face_frame(key)
            p[ax] += sgn * LEAD
            return p
        p = list(LOC[key][0])
        if key in NODES and key not in NO_OFFSET:
            o = OFF.get(hn, 0) * OFF_SCALE
            p = [p[0] + o, p[1], p[2] + o]
        return p


def harness_batch(m, hn):
    h = defs.H[hn]
    comp = "Harness " + hn
    sk = "Route " + hn
    cmds = [{"command": "component.activate", "params": {"component": 0}},
            {"command": "component.create", "params": {"name": comp, "activate": True}},
            {"command": "sketch.create", "params": {"plane": "XY", "name": sk}},
            {"command": "sketch.options", "params": {"sketch_3d": True, "show_points": False}}]
    lines = []               # (body name, od, p0, p1)
    node_r = {}
    for (a, b), (items, cables) in sorted(m.edges[hn].items()):
        pa, pb = m.pos(hn, a), m.pos(hn, b)
        if norm(sub(pa, pb)) < 1:
            continue
        od = bundle_od(items)
        lines.append(("%s %s-%s OD%.1f (%s)" % (hn, a, b, od, " ".join(sorted(set(cables)))), od, pa, pb))
        for k in (a, b):
            node_r[k] = max(node_r.get(k, 0), od / 2)
    # connectors (and a breakout from each connector that sits off its bundle's end point)
    cab_of = {}
    for cs in h.connections:
        names = [list(x.keys())[0] for x in cs]
        for i in range(0, len(names), 2):
            cab_of.setdefault(names[i], set()).update(names[j] for j in (i - 1, i + 1) if 0 <= j < len(names))
    boxes = []
    for des, c in sorted(h.connectors.items()):
        loc = c["_loc"]
        p = m.pos(hn, loc)
        items = [x for k in sorted(cab_of.get(des, ())) for x in cable_items(h.cables[k])]
        rr = bundle_od(items) / 2 if items else 1.5
        dims = conn_dims(c, rr)
        if loc in FACE:
            f, axis, sgn, side = face_frame(loc)
            q = list(f)
            q[axis] += sgn * dims[0] / 2
        else:
            axis = 2
            for k in sorted(cab_of.get(des, ())):
                r = route3d(h.cables[k]["_route"])
                seq = r if r[0] == loc else (r[::-1] if r[-1] == loc else None)
                nxt = next((x for x in seq[1:] if norm(sub(m.pos(hn, x), p)) > 1), None) if seq else None
                if nxt:
                    d = sub(m.pos(hn, nxt), p)
                    axis = max(range(3), key=lambda i: abs(d[i]))
                    break
            side = 0 if axis != 0 else 1
            q = list(p)
        up = [i for i in range(3) if i not in (axis, side)][0]
        size = [0.0, 0.0, 0.0]
        size[axis], size[side], size[up] = dims
        q[side] += m.stack[(loc, des)][0]
        q[up] += m.stack[(loc, des)][1]
        name = "%s %s %s (%d pins)" % (hn, des, c["type"], len(c["pins"]))
        boxes.append((name, size, q))
        back = list(q)
        if loc in FACE:
            back[axis] += sgn * dims[0] / 2
        if items and norm(sub(back, p)) > 1:
            lines.append(("%s %s breakout OD%.1f" % (hn, des, 2 * rr), 2 * rr, back, p))
    for _, _, pa, pb in lines:
        cmds.append({"command": "sketch.line3d", "params": {"points": [[r1(x) for x in pa], [r1(x) for x in pb]]}})
    wires = ["w%d" % (i + 1) for i in range(len(lines))]
    if wires:
        cmds.append({"command": "sketch.constraint.fix", "params": {"entities": wires, "fixed": True}})
        cmds.append({"command": "sketch.finish", "params": {}})
    else:                                    # all cables of this harness lie inside one location
        cmds = cmds[:2]
    for w, (name, od, pa, pb) in zip(wires, lines):
        cmds.append({"command": "solid.pipe", "params": {
            "path_sketch": sk, "path": [w], "diameter": round(od, 2), "name": "Bundle " + name.split(" OD")[0],
            "body_name": name}})
    conn_locs = {c["_loc"] for c in h.connectors.values()}
    for k, r in sorted(node_r.items()):
        if k in conn_locs and k not in NODES:
            continue
        cmds.append({"command": "solid.sphere", "params": {
            "radius": round(r, 2), "center": [r1(x) for x in m.pos(hn, k)], "name": "Node %s %s" % (hn, k),
            "body_name": "%s node %s" % (hn, k)}})
    for name, size, q in boxes:
        cmds.append({"command": "solid.box", "params": {
            "length": round(size[0], 2), "width": round(size[1], 2), "height": round(size[2], 2),
            "center": [r1(x) for x in q], "name": "Connector " + name.split(" ")[0] + " " + name.split(" ")[1],
            "body_name": name}})
    cmds.append({"command": "appearance.assign", "params": {"components": [comp], "color": COL[hn]}})
    if boxes:
        cmds.append({"command": "appearance.assign", "params": {"bodies": [b[0] for b in boxes], "color": CONN_COLOR}})
    return cmds, len(lines)


def firewall_batch(m):
    fx, _, fz = LOC["FW"][0]
    pts = [[x, z] for x, z in FW_OUTLINE]
    cmds = [{"command": "component.activate", "params": {"component": 0}},
            {"command": "component.create", "params": {"name": "Firewall", "activate": True}},
            # sketch x = world X, sketch y = world Z; normal = x cross y = -Y, so extrude negative (+Y)
            {"command": "sketch.create", "params": {"plane": {"origin": [0, FW_Y0, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]},
                                                    "name": "Firewall outline"}},
            {"command": "sketch.line", "params": {"points": pts + [pts[0]]}},
            {"command": "sketch.constraint.fix", "params": {"entities": ["l%d" % (i + 1) for i in range(len(pts))], "fixed": True}},
            {"command": "sketch.finish", "params": {}},
            {"command": "solid.extrude", "params": {"distance": FW_T, "direction": "negative", "operation": "new",
                                                    "name": "Firewall panel", "body_name": "Firewall 1 mm 5052 aluminium"}},
            {"command": "solid.cylinder", "params": {"diameter": round(m.hole, 2), "height": 20, "base": [fx, FW_Y0 - 10, fz],
                                                     "axis": "Y", "operation": "cut",
                                                     "targets": ["Firewall 1 mm 5052 aluminium"], "name": "Harness pass-through"}},
            {"command": "solid.cylinder", "params": {"diameter": round(m.hole + 2 * GROMMET_WALL, 2), "height": 12,
                                                     "base": [fx, FW_Y0 + FW_T / 2 - 6, fz], "axis": "Y", "operation": "new",
                                                     "name": "Grommet", "body_name": "Firewall grommet"}},
            {"command": "solid.cylinder", "params": {"diameter": round(m.fw_pack_od, 2), "height": 20,
                                                     "base": [fx, FW_Y0 - 10, fz], "axis": "Y", "operation": "cut",
                                                     "targets": ["Firewall grommet"], "name": "Grommet bore"}},
            {"command": "appearance.assign", "params": {"bodies": ["Firewall 1 mm 5052 aluminium"], "color": "#b8bcc2"}},
            {"command": "appearance.assign", "params": {"bodies": ["Firewall grommet"], "color": "#111111"}}]
    return cmds


def main():
    m = Model()
    os.makedirs(OUT_DIR, exist_ok=True)
    for f in os.listdir(OUT_DIR):
        if f.endswith(".json"):
            os.remove(os.path.join(OUT_DIR, f))
    json.dump({"commands": firewall_batch(m)}, open(os.path.join(OUT_DIR, "00-firewall.json"), "w"), indent=1)
    tot_e = 0
    for i, hn in enumerate(defs.ORDER, 1):
        cmds, ne = harness_batch(m, hn)
        tot_e += ne
        json.dump({"commands": cmds}, open(os.path.join(OUT_DIR, "%02d-%s.json" % (i, hn)), "w"), indent=1)
    rows = []
    for hn in defs.ORDER:
        for k, c in defs.H[hn].cables.items():
            r = route3d(c["_route"])
            l3 = sum(norm(sub(m.pos(hn, a), m.pos(hn, b))) for a, b in zip(r, r[1:])) / 1000
            rows.append([hn, k, len(c["colors"]), awg(c), "%.3f" % l3, "%.3f" % route_m(clean(c["_route"])), "%.2f" % c["length"],
                         "fixed" if c["_fixed"] else ("OK" if 1.10 * l3 + 0.10 <= c["length"] + 1e-9 else "SHORT")])
    with open(OUT_TSV, "w") as f:
        f.write("harness\tcable\twires\tawg\tpath_3d_m\tmanhattan_m\tcut_length_m\tcut_covers_1.1x3d+0.1\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    through = sorted({(hn, k) for hn in defs.ORDER for k, c in defs.H[hn].cables.items() if "FW" in c["_route"]})
    print("segments %d; firewall: %d cables in %d looms, bundle ODs %s mm, pack %.1f mm, hole %.1f mm, grommet OD %.1f mm"
          % (tot_e, len(through), len(m.fw_ods), {k: round(v, 1) for k, v in m.fw_ods.items()}, m.fw_pack_od, m.hole,
             m.hole + 2 * GROMMET_WALL))
    short = [r[:2] for r in rows if r[-1] == "SHORT"]
    print("3D path total %.1f m; cut lengths short of 1.1 x 3D + 0.1 m: %s" % (sum(float(r[4]) for r in rows), short or "none"))


if __name__ == "__main__":
    main()
