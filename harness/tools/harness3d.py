#!/usr/bin/env python3
"""3D model of the DI-MORA P2 wiring harness for SolidCraft, in the frame of the car's STEP.

Every cable in defs.py has a route through the location keys in geometry.LOC (the same
routes the cut lengths come from). This script turns those routes into SolidCraft batch files
(written to cad/harness/batch/*.json; the 3D harness model is kept private, so the batches are not
in the repository), one per harness plus one for the firewall. Each harness batch:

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

Run the batches in SolidCraft after inserting the car STEP (DI-MORA_P2_Chassis_ColumnMount.step,
not in the repository: the car CAD is kept private) with file.insert_step {flatten: true};
harness/README.md, "3D model", has the steps.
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
import itertools
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import defs  # noqa: E402
from geometry import COLUMN3D, CORNERS3D, LOC, NODES  # noqa: E402
from model import route_m  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
OUT_DIR = os.path.join(REPO, "cad", "harness", "batch")
OUT_TSV = os.path.join(REPO, "harness", "calc", "harness-3d.tsv")

COL = {"main": "#d62728", "ecu": "#1f77b4", "chassis-front": "#2ca02c", "steering-wheel": "#9467bd",
       "rear-gear": "#ff7f0e", "corner-fl": "#8c564b", "corner-fr": "#8c564b", "corner-rl": "#8c564b",
       "corner-rr": "#8c564b"}
OFF = {"main": -12, "ecu": -4, "chassis-front": 4, "rear-gear": 12, "steering-wheel": 0}
OFF_SCALE = 1.5          # mm of offset per unit, in X and Z
NO_OFFSET = {"FWX", "FWC"}      # mated inline connectors of two harnesses: both halves at the same point
CONN_COLOR = "#2b2b2b"
TIE_COLOR = "#1a1a1a"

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
# 2026 powertrain-auxiliary parts (GCU and boost enclosures, clutch control unit, clutch actuator)
GEO.update(json.load(open(os.path.join(os.path.dirname(HERE), "geometry", "powertrain_aux_2026.json")))["components"])
# connectors that plug into a face of a CAD component: (component, face). The connector body sits on
# that face, mating axis along its normal, and the cable leaves along the normal from LEAD out.
FACE = {"BAT": ("battery_box", "+z"), "FB": ("fuse_box", "+z"), "ECU": ("ecu", "+z"), "REC": ("rectifier", "+z"),
        "IGN": ("igniter", "+z"), "WBC": ("wideband_controller", "-y"), "MCB": ("mcb_enclosure", "+z"),
        # coils: the fuel tank sits 10 mm over them (iteration 8), so the coil plugs leave forward, not up
        "ETC": ("etc_box", "+z"), "COIL1": ("ignition_coil_1", "-y"), "COIL2": ("ignition_coil_2", "-y"),
        # 2026 parts (iteration 8): GCU plugs J1-J6 on its underside (the boost moved away); boost terminals and CCU
        # J1-J3 on the inboard (-x) faces of the two boxes on the cockpit face of the firewall
        "GCU": ("gcu_2026", "-z"), "DASH": ("dash", "-y"), "GA": ("gear_actuator", "+x"),
        "BOOST": ("boost_48v", "-x"), "CCU": ("ccu", "-x"), "CMOT": ("clutch_motor_cap", "-y"),
        "CPOS": ("clutch_pos_sensor", "+z")}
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


ROUTES = os.path.join(REPO, "harness", "geometry", "routes3d.json")
SUSP = os.path.join(REPO, "harness", "geometry", "suspension_keepout.json")
KEEP = json.load(open(SUSP))["bodies"] if os.path.exists(SUSP) else []
TIE_CLEAR = 1.0          # a cable tie keeps this far from the suspension (chassis tabs, rod ends), mm
TIE_SHIFT = 70.0         # ... moving along its tube by up to this much, else it is left out
# corner connectors and brackets placed on the 2026 corner model (geometry/corners3d.json): oriented boxes
CONN3D = {k: v for c in CORNERS3D.values() for k, v in c["connectors"].items()}
CONN3D.update(COLUMN3D["connectors"])          # XSW on the steering-column bracket (both halves)
COIL_STEP = 60.0         # deg of the coiled lead's helix per polyline step (its corners are then filleted)
COIL_PIECE = 24          # entities per pipe of the coiled lead (a few short sweeps, not one long one)
BRACKET_COLOR = "#9a9ea6"
# runs whose one-piece sweep SolidCraft's kernel refuses (found by building): swept entity by entity
SPLIT_FILE = os.path.join(REPO, "cad", "harness", "sweep_split.txt")
SPLIT = {l.strip() for l in open(SPLIT_FILE)} - {""} if os.path.exists(SPLIT_FILE) else set()
R_BEND = 4.0             # minimum bend radius, x bundle OD (centreline)
R_MIN = 12.0             # mm, smallest fillet asked for
R_SPLIT = 2.0            # a bend tighter than this (x OD) is not swept: the run splits there
ARC_MIN = 2.0            # shortest arc (x OD) swept; shallower corners get a larger radius
GAP = 0.3                # bundle to tube surface
TIE_PITCH = 150.0        # cable ties along a tube, mm
TIE_END = 20.0           # first and last tie from the ends of a run along a tube
TIE_D = 1.6              # tie: a 1.6 mm round section (a 2.5 x 1.0 mm nylon tie), a round loop (torus)
SIMPLIFY_DEG = 8.0       # corners under this are straightened (a sweep along a very short arc fails)
_R = None


def routes():
    global _R
    if _R is None:
        _R = json.load(open(ROUTES))
    return _R


def anchor_point(key):
    """Where a cable leaves a location: LEAD mm out of a component face, else the location."""
    if key in FACE:
        p, ax, sgn, _ = face_frame(key)
        p = list(p)
        p[ax] += sgn * LEAD
        return p
    return list(LOC[key][0])


def add(a, b):
    return [x + y for x, y in zip(a, b)]


def mul(a, k):
    return [x * k for x in a]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def unitv(a):
    n = norm(a)
    return [x / n for x in a] if n > 1e-12 else list(a)


# standoffs: on these (tube, side of the firewall (+1 engine, -1 cockpit), harness) a harness leaves the layered
# stack and lies against the tube on its own, turned this many degrees from the stack towards the floor. None at
# present: in iteration 8 the rear-gear loom stood off tube 69 (the main hoop's bottom tube, engine side) 40 deg
# down to clear the left radiator's cold hose; with FW-A in the car mesh the stack there now runs on the tube's
# horizontal aft lane (LANE_GAP below), where the rear-gear loom as the fourth layer is 4 mm or more from
# everything, and 40 deg down would put it 2.6 mm into the seat-bay floor panel and the undertray
STANDOFF = {}


# lanes whose stack stands off its tube: (tube, side of the firewall) -> gap (mm) from the tube surface to the first
# layer, instead of GAP. Tube 69 (the main hoop's bottom tube), engine side: FW-A hangs off the tube's aft face with its
# bottom edge just above the tube. On the lane 30 deg up and aft the main loom ran 0.5 mm into that edge and 0.3 mm
# from the tube (final assembly); FW-A now blocks that lane and the stack takes the horizontal aft lane, 7.5 mm off
# the tube (12 mm or more from FW-A). The stack sits on standoff P-clips there (not modelled), so no ties are drawn
LANE_GAP = {(69, 1): 7.5}


def lane_gap(n):
    """Gap (mm) from the tube surface to the first layer of the stack on this tube node."""
    if "tube" not in n:
        return GAP
    return LANE_GAP.get((n["tube"], 1 if n["u"][1] > 0 else -1), GAP)


def lane_key(n):
    """Layering is per lane: a tube's two lanes (driver and engine side, or the two halves) stack separately."""
    return (n["seg"], tuple(round(x, 1) for x in n["u"]))


def standoff(n, hn):
    """The direction of a standoff harness on this tube node, or None."""
    if "tube" not in n:
        return None
    th = STANDOFF.get((n["tube"], 1 if n["u"][1] > 0 else -1, hn))
    if th is None:
        return None
    ax = unitv(n["ax"])
    a, b = rot(n["u"], ax, math.radians(th)), rot(n["u"], ax, -math.radians(th))
    return a if a[2] < b[2] else b


def rot(v, k, th):
    """Rodrigues: v turned by th about unit axis k."""
    c, s = math.cos(th), math.sin(th)
    return add(add(mul(v, c), mul(cross(k, v), s)), mul(k, dot(k, v) * (1 - c)))


class Model:
    def __init__(self):
        R = routes()
        self.nodes = R["nodes"]
        self.gin, self.gout = str(R["grommet"][0]), str(R["grommet"][1])
        self.grommet = R["params"]["GROMMET"]
        self.hub = {k: str(v) for k, v in R["hubs"].items()}
        self.seq = {}                                   # (hn, cable) -> node keys
        self.edges = {}                                 # hn -> {(a, b): [items, cables]}
        for hn in defs.ORDER:
            e = {}
            for k, c in defs.H[hn].cables.items():
                rc = R["cables"].get("%s/%s" % (hn, k))
                if not rc:
                    continue
                if rc["mode"] == "direct":
                    seq = [self.loc_key(rc["from"]), self.loc_key(rc["to"])]
                else:
                    seq = [self.key(i) for i in rc["path"]]
                self.seq[(hn, k)] = seq
                for a, b in zip(seq, seq[1:]):
                    kk = tuple(sorted((a, b)))
                    e.setdefault(kk, [[], []])
                    e[kk][0].extend(cable_items(c))
                    e[kk][1].append(k)
            self.edges[hn] = e
        # bundle OD of each harness at each node, and on each tube it follows
        self.node_od = {}
        seg_od = {}
        for hn, e in self.edges.items():
            for (a, b), (items, _) in e.items():
                od = bundle_od(items)
                for k in (a, b):
                    self.node_od[(hn, k)] = max(self.node_od.get((hn, k), 0), od)
                    n = self.nodes.get(k)
                    if n and "seg" in n and not standoff(n, hn):
                        d = seg_od.setdefault(lane_key(n), {})
                        d[hn] = max(d.get(hn, 0), od)
        # harnesses that share a tube are layered outward on its clear side, in OFF order, and
        # tied to it together: layer offset = sum of the ODs of the layers under it
        self.layer = {}
        self.seg_stack = {}
        self.tie_placed = {}
        self.tie_moved, self.tie_skipped = [], []
        for seg, d in seg_od.items():
            hs = sorted(d, key=lambda h: (OFF.get(h, 0), h))
            off = 0.0
            for h in hs:
                self.layer[(seg, h)] = off
                off += d[h] + 0.4
            self.seg_stack[seg] = (off - 0.4, hs[-1], d[hs[-1]])
        # the grommet: the harness bundles through it, 2 x 2 round the hole centre
        self.fw = {}
        ods = {hn: bundle_od(e[tuple(sorted((self.gin, self.gout)))][0]) for hn, e in self.edges.items()
               if tuple(sorted((self.gin, self.gout))) in e}
        a = max(ods.values()) / 2 + 0.5
        slots = [(-a, -a), (a, -a), (-a, a), (a, a)]
        assert len(ods) <= 4, ods
        # give each loom the slot nearest to where it comes from and goes to (fewest crossings)
        gk = tuple(sorted((self.gin, self.gout)))
        near = {}
        for hn in ods:
            nb = []
            for (a_, b_) in self.edges[hn]:
                for x, y in ((a_, b_), (b_, a_)):
                    if x in gk and y not in gk:
                        n = self.nodes.get(y)
                        q = n["p"] if n else anchor_point(y[2:])
                        nb.append((q[0] - self.grommet[0], q[2] - self.grommet[1]))
            near[hn] = nb
        hs = sorted(ods)
        best = None
        for perm in itertools.permutations(range(len(slots)), len(hs)):
            cost = 0.0
            for h, i in zip(hs, perm):
                for dx, dz in near[h]:
                    cost += math.hypot(dx - slots[i][0] * 4, dz - slots[i][1] * 4)
            if best is None or cost < best[0]:
                best = (cost, perm)
        for h, i in zip(hs, best[1]):
            self.fw[h] = slots[i]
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

    def anchor_for(self, hn, loc):
        """Where this harness's bundle ends at a location: at a component face shared by several
        harnesses, the lead point of its own connectors (centroid of their stack slots)."""
        p = anchor_point(loc)
        if loc not in FACE:
            return p
        mine = [d for d, c in defs.H[hn].connectors.items() if c["_loc"] == loc]
        if not mine or len({h for h in defs.ORDER for c in defs.H[h].connectors.values() if c["_loc"] == loc}) < 2:
            return p
        _, ax, _, side = face_frame(loc)
        up = [i for i in range(3) if i not in (ax, side)][0]
        p[side] += sum(self.stack[(loc, d)][0] for d in mine) / len(mine)
        p[up] += sum(self.stack[(loc, d)][1] for d in mine) / len(mine)
        return p

    def key(self, i):
        n = self.nodes[str(i)]
        return "a:" + n["anchor"] if "anchor" in n else str(i)

    def loc_key(self, loc):
        return self.hub[loc] if loc in self.hub else "a:" + loc

    def on_tube(self, k):
        n = self.nodes.get(k)
        return n if n and "seg" in n else None

    def pos(self, hn, k):
        if k.startswith("a:"):
            return self.anchor_for(hn, k[2:])
        n = self.nodes[k]
        if k in (self.gin, self.gout):
            o = self.fw[hn]
            return [self.grommet[0] + o[0], n["p"][1], self.grommet[1] + o[1]]
        if "seg" in n:
            od = self.node_od.get((hn, k), MIN_OD)
            so = standoff(n, hn)
            if so:
                return add(n["c"], mul(so, n["r"] + GAP + od / 2))
            return add(n["c"], mul(n["u"], n["r"] + lane_gap(n) + self.layer.get((lane_key(n), hn), 0.0) + od / 2))
        return list(n["p"])

    def runs(self, hn):
        """Chains of edges with the same cables between branch points: (node keys, cables, od)."""
        e = self.edges[hn]
        adj = {}
        for (a, b) in e:
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        cab = {k: frozenset(v[1]) for k, v in e.items()}

        def brk(k):
            if k.startswith("a:") or k in self.hub.values() or len(adj[k]) != 2:
                return True
            x, y = adj[k]
            return cab[tuple(sorted((k, x)))] != cab[tuple(sorted((k, y)))]
        seen, out = set(), []
        starts = sorted(k for k in adj if brk(k)) + sorted(adj)
        for s in starts:
            for nb in sorted(adj[s]):
                kk = tuple(sorted((s, nb)))
                if kk in seen:
                    continue
                chain = [s, nb]
                seen.add(kk)
                while not brk(chain[-1]) and chain[-1] != s:
                    nxt = [x for x in adj[chain[-1]] if tuple(sorted((chain[-1], x))) not in seen]
                    if not nxt:
                        break
                    seen.add(tuple(sorted((chain[-1], nxt[0]))))
                    chain.append(nxt[0])
                out.append((chain, sorted(cab[kk]), bundle_od(e[kk][0])))
        return out


def simplify(pts, od):
    """Drop repeated points, near-straight corners (under SIMPLIFY_DEG) and zigzags: a corner of
    more than 30 deg with a leg shorter than 3 x OD (lane jogs at tube junctions) is cut across."""
    out = [pts[0]]
    for p in pts[1:]:
        if norm(sub(p, out[-1])) > 0.5:
            out.append(p)
    short = max(3 * od, 8.0)
    changed = True
    while changed:
        changed = False
        i = 1
        while i < len(out) - 1:
            a, b = sub(out[i], out[i - 1]), sub(out[i + 1], out[i])
            c = dot(unitv(a), unitv(b))
            if c > math.cos(math.radians(SIMPLIFY_DEG)) or (
                    c < math.cos(math.radians(30)) and min(norm(a), norm(b)) < short):
                del out[i]
                changed = True
            else:
                i += 1
    return out


def fillet(pts, od, tight, label):
    """Polyline -> pieces of tangent line/arc entities, bend radius >= R_BEND x OD where the legs allow.
    The CAD kernel will not sweep a pipe round a bend tighter than R_SPLIT x OD, nor round a very short arc
    (a shallow corner with a small radius: its 3-point arc, rounded to the batch's precision, is no longer
    tangent to its legs). A shallow corner therefore gets a larger radius, so its arc is at least ARC_MIN x OD
    long; a corner that still ends up under R_SPLIT x OD or ARC_MIN x OD splits the run (a breakout boot
    covers the joint)."""
    want0 = max(R_BEND * od, R_MIN)
    legs = [norm(sub(b, a)) for a, b in zip(pts, pts[1:])]
    pieces, cur, start, splits = [], [], pts[0], []
    for i in range(1, len(pts) - 1):
        P = pts[i]
        u, v = unitv(sub(P, pts[i - 1])), unitv(sub(pts[i + 1], P))
        th = math.acos(max(-1.0, min(1.0, dot(u, v))))
        want = max(want0, ARC_MIN * od / th) if th > 1e-6 else want0
        t = min(want * math.tan(th / 2), 0.48 * legs[i - 1], 0.48 * legs[i])
        R = t / math.tan(th / 2) if th < math.pi - 1e-6 else 0.0
        if R < R_SPLIT * od or R * th < ARC_MIN * od - 1e-6:
            if norm(sub(P, start)) > 0.05:
                cur.append(("line", start, P))
            pieces.append(cur)
            cur, start = [], P
            splits.append(P)
            tight.append("%s: split at %s (bend %.0f deg, R %.1f mm, arc %.1f mm)" % (
                label, [round(x) for x in P], math.degrees(th), R, R * th))
            continue
        if R < 3 * od - 1e-6:
            tight.append("%s: R %.1f mm = %.1f x OD at %s" % (label, R, R / od, [round(x) for x in P]))
        S, Ee = add(P, mul(u, -t)), add(P, mul(v, t))
        bis = unitv(sub(v, u))
        C = add(P, mul(bis, R / math.cos(th / 2)))
        M = add(C, mul(bis, -R))
        if norm(sub(S, start)) > 0.05:
            cur.append(("line", start, S))
        cur.append(("arc", S, M, Ee))
        start = Ee
    if norm(sub(pts[-1], start)) > 0.05:
        cur.append(("line", start, pts[-1]))
    pieces.append(cur)
    return [p for p in pieces if p], splits


def keep_dist(p, own=None):
    """Distance (mm) from point p to the nearest suspension keep-out (cylinder or oriented box), < 0 inside."""
    best = 1e9
    for b in KEEP:
        if b["name"] != own:
            best = min(best, _elem_dist(p, b))
    return best


def _elem_dist(p, b):
    """Distance from p to one keep-out element (cylinder or oriented box), < 0 inside."""
    if True:
        if "cyl" in b:
            a, c = b["cyl"]
            d = sub(c, a)
            L2 = dot(d, d)
            t = max(0.0, min(1.0, dot(sub(p, a), d) / L2)) if L2 > 0 else 0.0
            q = sub(p, add(a, mul(d, t)))
            ax = unitv(d)
            along = dot(sub(p, a), ax)
            rad = norm(sub(q, mul(ax, dot(q, ax))))
            # finite cylinder: radial and axial excess
            ex = [rad - b["r"], -along, along - math.sqrt(L2)]
            out = [max(0.0, ex[0]), max(0.0, max(ex[1], ex[2]))]
            dd = math.hypot(*out) if any(out) else max(ex)
        else:
            v = sub(p, b["centre"])
            e = [abs(dot(v, b["axes"][i])) - b["half"][i] for i in range(3)]
            dd = norm([max(0.0, x) for x in e]) if max(e) > 0 else max(e)
        return dd


# the car's parts near the harness (surface samples written by route3d.py), if given: ties keep TIE_PART_CLEAR from them
_OBST = None
TIE_PART_CLEAR = 3.0


def _obstacles():
    global _OBST
    if _OBST is None:
        f = os.environ.get("DIMORA_OBSTACLES")
        _OBST = False
        if f and os.path.exists(f):
            import numpy as np
            from scipy.spatial import cKDTree
            _OBST = cKDTree(np.load(f)["P"])
    return _OBST


def tie_clear(R, M, own=None):
    """Does the tie torus (major R, placement M) keep TIE_CLEAR from the suspension (but the tube `own` it is round),
    and TIE_PART_CLEAR from the car's other parts when route3d's obstacle samples are given (DIMORA_OBSTACLES)?"""
    kd = _obstacles()
    ownb = next((b for b in KEEP if b["name"] == own), None) if own else None
    for i in range(24):
        a = 2 * math.pi * i / 24
        loc = [R * math.cos(a), R * math.sin(a), 0.0]
        p = [sum(M[r][c] * loc[c] for c in range(3)) + M[r][3] for r in range(3)]
        if KEEP and keep_dist(p, own) < TIE_D / 2 + TIE_CLEAR:
            return False
        if kd:
            # the car mesh has the wishbone legs too: a tie round one of them may touch that leg's own surface
            near = kd.query_ball_point(p, TIE_D / 2 + TIE_PART_CLEAR)
            if near and (ownb is None or any(_elem_dist(kd.data[j], ownb) > 2.0 for j in near)):
                return False
    return True


def ties_for(m, hn, chain, od, placed):
    """Tie positions along the stretches of the chain that follow one tube."""
    out = []
    i = 0
    while i < len(chain) - 1:
        n0 = m.on_tube(chain[i])
        if not n0 or n0.get("panel") or standoff(n0, hn) or lane_gap(n0) != GAP:   # P-clips there, not modelled
            i += 1
            continue
        j = i
        while j + 1 < len(chain) and m.on_tube(chain[j + 1]) and lane_key(m.on_tube(chain[j + 1])) == lane_key(n0):
            j += 1
        if j > i:
            pts = [m.pos(hn, k) for k in chain[i:j + 1]]
            L = sum(norm(sub(b, a)) for a, b in zip(pts, pts[1:]))
            if L > 2 * TIE_END + 10:
                n = int((L - 2 * TIE_END) // TIE_PITCH) + 2
                ss = [TIE_END + (L - 2 * TIE_END) * q / (n - 1) for q in range(n)]
            elif L > 30:
                ss = [L / 2]
            else:
                ss = []
            def at(s_):
                acc = 0.0
                for a, b in zip(pts, pts[1:]):
                    l = norm(sub(b, a))
                    if acc + l >= s_ - 1e-9:
                        return add(a, mul(sub(b, a), (s_ - acc) / l))
                    acc += l
                return pts[-1]
            for s_ in ss:
                key = (lane_key(n0),)
                if any(norm(sub(at(s_), q)) < 40 for q in placed.get(key, [])):
                    continue
                # keep the tie off the suspension tabs and rod ends: slide it along the tube if it must
                for ds in [0.0] + [d * sg for d in range(8, int(TIE_SHIFT) + 1, 8) for sg in (1, -1)]:
                    s2 = min(L, max(0.0, s_ + ds))
                    p = at(s2)
                    ax = n0["ax"]
                    c = add(n0["c"], mul(ax, dot(sub(p, n0["c"]), ax)))
                    top, _, od_top = m.seg_stack[lane_key(n0)]
                    b = add(c, mul(n0["u"], n0["r"] + GAP + top - od_top / 2))
                    Rt, _, Mt = tie_torus(c, b, ax, n0["r"], od_top)
                    if tie_clear(Rt, Mt, n0["seg"] if isinstance(n0["seg"], str) else None):
                        break
                else:
                    m.tie_skipped.append((hn, [round(x) for x in at(s_)]))
                    continue
                if ds:
                    m.tie_moved.append((hn, [round(x) for x in at(s_)], round(ds)))
                placed.setdefault(key, []).append(p)
                out.append((c, b, ax, n0["r"], od_top))
        i = max(j, i + 1)
    return out


def coil_pipes(cl, hn, tight, joints):
    """The steering wheel's coiled lead (geometry.COLUMN3D): a straight tail from the XSW plug, a helix round a
    straight axis (turns, mean radius rc, starting at `phase` deg from u towards v), and a short tail into the wheel.
    Filleted like every run (bend radius >= 2 x OD), and cut into pipes of COIL_PIECE entities."""
    c = defs.H[hn].cables[cl["cable"]]
    od = bundle_od(cable_items(c))
    a0, a1 = cl["axis"]
    n = int(round(cl["turns"] * 360.0 / COIL_STEP))
    pts = [list(cl["start"])]
    for k in range(n + 1):
        t = k / n
        th = math.radians(cl["phase"] + 360.0 * cl["turns"] * t)
        a = add(a0, mul(sub(a1, a0), t))
        pts.append(add(a, add(mul(cl["u"], cl["rc"] * math.cos(th)), mul(cl["v"], cl["rc"] * math.sin(th)))))
    pts.append(add(pts[-1], mul(unitv(sub(a1, a0)), cl["tail"])))     # on into the wheel, along the axis
    label = "%s %s coiled lead" % (hn, cl["cable"])
    coil_bends = []                         # the helix's own corners (2.5 x OD) are the coil, not tight bends
    pieces, splits = fillet(pts, od, coil_bends, label)
    tight += [t for t in coil_bends if "split" in t]
    for p in splits:
        kk = tuple(round(x, 1) for x in p)
        joints[kk] = max(joints.get(kk, 0), od / 2 + 0.4)
    out = []
    for pc in pieces:
        for i in range(0, len(pc), COIL_PIECE):
            out.append(("%s %s coiled lead OD%.1f part %d" % (hn, cl["cable"], od, len(out) + 1), od, pc[i:i + COIL_PIECE]))
    return out


def tie_torus(c, b, ax, r_tube, od):
    """A cable tie round the tube (axis point c) and the outermost bundle on it (centre b): a round
    loop in the plane normal to the tube, through both: (major radius, centre, 3x4 placement)."""
    ax = unitv(ax)
    e = sub(b, c)
    e = sub(e, mul(ax, dot(e, ax)))           # in the plane normal to the tube
    d = norm(e)
    e = unitv(e)
    rb = od / 2
    R = (d + r_tube + rb) / 2 + TIE_D / 2 + 0.1
    m = add(c, mul(e, (d + rb - r_tube) / 2))
    n = cross(ax, e)
    # local X -> e, Y -> n, Z -> tube axis
    M = [[e[0], n[0], ax[0], m[0]], [e[1], n[1], ax[1], m[1]], [e[2], n[2], ax[2], m[2]]]
    return R, m, M


def emit(cmds, ents):
    # 4 decimals: a short arc's 3 points, rounded coarser, define a circle no longer tangent to its legs
    q = lambda p: [round(x, 4) for x in p]
    for en in ents:
        if en[0] == "line":
            cmds.append({"command": "sketch.line3d", "params": {"points": [q(en[1]), q(en[2])]}})
        else:
            cmds.append({"command": "sketch.arc3d", "params": {"start": q(en[1]), "through": q(en[2]), "end": q(en[3])}})


def harness_batch(m, hn, tight, stats):
    h = defs.H[hn]
    comp = "Harness " + hn
    sk = "Route " + hn
    cmds = [{"command": "component.activate", "params": {"component": 0}},
            {"command": "component.create", "params": {"name": comp, "activate": True}}]
    pipes = []              # (body name, od, entities)
    joints = {}             # point -> radius
    ties = []
    placed = m.tie_placed            # shared: one set of ties per tube holds every layer on it
    for chain, cables, od in m.runs(hn):
        pts = simplify([m.pos(hn, k) for k in chain], od)
        if len(pts) < 2:
            continue
        label = "%s %s" % (hn, "+".join(cables[:3]) + ("+%d" % (len(cables) - 3) if len(cables) > 3 else ""))
        pieces, splits = fillet(pts, od, tight, label)
        for i, pc in enumerate(pieces):
            nm = "%s %s OD%.1f%s" % (hn, " ".join(cables), od, "" if len(pieces) == 1 else " part %d" % (i + 1))
            pipes.append((nm, od, pc))
        for k, p in ((chain[0], pts[0]), (chain[-1], pts[-1])):
            if not k.startswith("a:"):
                kk = tuple(round(x, 1) for x in p)
                joints[kk] = max(joints.get(kk, 0), od / 2 + 0.4)
        for p in splits:
            kk = tuple(round(x, 1) for x in p)
            joints[kk] = max(joints.get(kk, 0), od / 2 + 0.4)
        for c, b, ax, r, od_top in ties_for(m, hn, chain, od, placed):
            ties.append((tie_torus(c, b, ax, r, od_top), "%s tie %d" % (hn, len(ties) + 1)))
    cl = COLUMN3D.get("coil")
    if cl and cl["harness"] == hn:
        pipes += coil_pipes(cl, hn, tight, joints)
    # connectors (and a breakout from each one that sits off its bundle's end point)
    cab_of = {}
    for cs in h.connections:
        names = [list(x.keys())[0] for x in cs]
        for i in range(0, len(names), 2):
            cab_of.setdefault(names[i], set()).update(names[j] for j in (i - 1, i + 1) if 0 <= j < len(names))
    adj = {}
    for (a, b) in m.edges[hn]:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    boxes, breakouts, obox = [], [], []
    for des, c in sorted(h.connectors.items()):
        loc = c["_loc"]
        k = m.loc_key(loc)
        p = m.pos(hn, k)
        items = [x for kk in sorted(cab_of.get(des, ())) for x in cable_items(h.cables[kk])]
        rr = bundle_od(items) / 2 if items else 1.5
        dims = conn_dims(c, rr)
        if loc in CONN3D:
            # on the 2026 corner model: an oriented box, its cable leaving from the lead point (= the anchor)
            cc = CONN3D[loc]
            name = "%s %s %s (%d pins)" % (hn, des, c["type"], len(c["pins"]))
            obox.append((name, cc["dims"], cc["centre"], cc["axes"]))
            if items and norm(sub(cc["lead"], p)) > 1:
                breakouts.append(("%s %s breakout OD%.1f" % (hn, des, 2 * rr), 2 * rr, [("line", cc["lead"], p)]))
            continue
        if loc in FACE:
            f, axis, sgn, side = face_frame(loc)
            q = list(f)
            q[axis] += sgn * dims[0] / 2
        elif m.on_tube(k):
            # on the harness at a tube: off the bundle, outward from the tube, stacked along it
            n = m.on_tube(k)
            u = n["u"]
            axis = max(range(3), key=lambda i: abs(n["ax"][i]))
            out_ax = max((i for i in range(3) if i != axis), key=lambda i: abs(u[i]))
            side = [i for i in range(3) if i not in (axis, out_ax)][0]
            size = [0.0, 0.0, 0.0]
            size[axis], size[side], size[out_ax] = dims
            q = list(p)
            q[out_ax] += math.copysign(dims[2] / 2 + m.node_od.get((hn, k), 3) / 2 + 1.0, u[out_ax])
            q = add(q, mul(u, m.layer.get((lane_key(n), hn), 0.0)))
            # stack: one after the other along the tube (designators of every harness at this hub)
            idx = sorted({d for h2 in defs.ORDER for d, c2 in defs.H[h2].connectors.items() if c2["_loc"] == loc})
            j = idx.index(des)
            q[axis] += (j - (len(idx) - 1) / 2) * (dims[0] + 4)
            name = "%s %s %s (%d pins)" % (hn, des, c["type"], len(c["pins"]))
            boxes.append((name, size, q))
            back = list(q)
            back[out_ax] -= math.copysign(dims[2] / 2, u[out_ax])
            if items and norm(sub(back, p)) > 1:
                breakouts.append(("%s %s breakout OD%.1f" % (hn, des, 2 * rr), 2 * rr, [("line", back, p)]))
            continue
        else:
            axis = 2
            nb = sorted(adj.get(k, []))
            if nb:
                d = sub(m.pos(hn, nb[0]), p)
                axis = max(range(3), key=lambda i: abs(d[i]))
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
            breakouts.append(("%s %s breakout OD%.1f" % (hn, des, 2 * rr), 2 * rr, [("line", back, p)]))
    pipes += breakouts
    seen = {}
    for i, (name, od, ents) in enumerate(pipes):
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            pipes[i] = ("%s (%d)" % (name, seen[name]), od, ents)
    split = []
    for name, od, ents in pipes:
        if name in SPLIT and len(ents) > 1:
            for i, en in enumerate(ents):
                split.append(("%s seg %d" % (name, i + 1), od, [en]))
                if i:
                    kk = tuple(round(x, 1) for x in en[1])
                    joints[kk] = max(joints.get(kk, 0), od / 2 + 0.05)
        else:
            split.append((name, od, ents))
    pipes = split
    # sketches: the route (one pipe per run), then the ties
    nw = 0
    if pipes:
        cmds += [{"command": "sketch.create", "params": {"plane": "XY", "name": sk}},
                 {"command": "sketch.options", "params": {"sketch_3d": True, "show_points": False}}]
        paths = []
        for name, od, ents in pipes:
            emit(cmds, ents)
            paths.append(["w%d" % (nw + i + 1) for i in range(len(ents))])
            nw += len(ents)
        cmds.append({"command": "sketch.constraint.fix", "params": {"entities": ["w%d" % (i + 1) for i in range(nw)], "fixed": True}})
        cmds.append({"command": "sketch.finish", "params": {}})
        for (name, od, ents), path in zip(pipes, paths):
            cmds.append({"command": "solid.pipe", "params": {
                "path_sketch": sk, "path": path, "diameter": round(od, 2), "name": "Bundle " + name.split(" OD")[0][:60],
                "body_name": name}})
    for (R, _, M), name in ties:
        cmds.append({"command": "solid.torus", "params": {"major": round(R, 3), "minor": TIE_D / 2, "center": [0, 0, 0],
                                                          "name": "Tie " + name, "body_name": name}})
        cmds.append({"command": "solid.move", "params": {"bodies": [name], "matrix": [[round(x, 10) for x in row] for row in M],
                                                         "tolerance": 1e-6}})
    for kk, r in sorted(joints.items()):
        cmds.append({"command": "solid.sphere", "params": {
            "radius": round(r, 2), "center": list(kk), "name": "Joint %s %s" % (hn, len(cmds)),
            "body_name": "%s breakout boot %d" % (hn, len(cmds))}})
    for name, size, q in boxes:
        cmds.append({"command": "solid.box", "params": {
            "length": round(size[0], 2), "width": round(size[1], 2), "height": round(size[2], 2),
            "center": [r1(x) for x in q], "name": "Connector " + name.split(" ")[0] + " " + name.split(" ")[1],
            "body_name": name}})
    # oriented connector boxes and the corner brackets (geometry/corners3d.json): a box at the origin, then moved
    def moved_box(name, dims, centre, axes, feat):
        cmds.append({"command": "solid.box", "params": {"length": round(dims[0], 2), "width": round(dims[1], 2),
                                                       "height": round(dims[2], 2), "center": [0, 0, 0], "name": feat,
                                                       "body_name": name}})
        axes = [list(a) for a in axes]
        if dot(cross(axes[0], axes[1]), axes[2]) < 0:
            # a mirrored corner's axes are left-handed (det -1) and the kernel refuses a reflection; the box is
            # symmetric about its centre, so flipping its Y axis gives the same box with a proper rotation
            axes[1] = [-x for x in axes[1]]
        M = [[round(axes[c][r], 9) for c in range(3)] + [round(centre[r], 3)] for r in range(3)]
        cmds.append({"command": "solid.move", "params": {"bodies": [name], "matrix": M, "tolerance": 1e-6}})
    for name, dims, centre, axes in obox:
        moved_box(name, dims, centre, axes, "Connector " + name.split(" ")[0] + " " + name.split(" ")[1])
    brackets = []
    tag = hn[-2:].upper() if hn.startswith("corner-") else None
    for b in (CORNERS3D.get(tag, {}).get("bodies", []) if tag else []):
        if b["kind"] == "box":
            moved_box(b["name"], b["dims"], b["centre"], b["axes"], b["name"])
        else:   # P-clip band round the wishbone leg under the Grid-EYE pod
            ax = unitv(b["ax"])
            e = unitv(sub(sub(b["b"], b["c"]), mul(ax, dot(sub(b["b"], b["c"]), ax))))
            n = cross(ax, e)
            Rc = b["r_tube"] + TIE_D / 2 + 0.1
            M = [[e[i], n[i], ax[i], b["c"][i]] for i in range(3)]
            cmds.append({"command": "solid.torus", "params": {"major": round(Rc, 3), "minor": TIE_D / 2, "center": [0, 0, 0],
                                                              "name": b["name"], "body_name": b["name"]}})
            cmds.append({"command": "solid.move", "params": {"bodies": [b["name"]], "matrix": [[round(x, 10) for x in row] for row in M],
                                                             "tolerance": 1e-6}})
        brackets.append(b["name"])
    cmds.append({"command": "appearance.assign", "params": {"components": [comp], "color": COL[hn]}})
    if boxes or obox:
        cmds.append({"command": "appearance.assign", "params": {"bodies": [b[0] for b in boxes] + [b[0] for b in obox], "color": CONN_COLOR}})
    if brackets:
        cmds.append({"command": "appearance.assign", "params": {"bodies": brackets, "color": BRACKET_COLOR}})
    if ties:
        cmds.append({"command": "appearance.assign", "params": {"bodies": [t[1] for t in ties], "color": TIE_COLOR}})
    for sname in ([sk] if pipes else []):
        cmds.append({"command": "browser.visibility", "params": {"items": [sname], "visible": False}})
    stats[hn] = {"pipes": len(pipes), "entities": nw, "ties": len(ties), "joints": len(joints), "connectors": len(boxes) + len(obox),
                 "brackets": len(brackets)}
    return cmds


def firewall_batch(m):
    fx, fz = m.grommet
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
    # batch 00 is a legacy no-op: the car assembly already holds FW-A with the harness hole and the grommet
    # (built by CAD, "FW-A harness grommet"), so the harness batches must not add a second panel, hole or grommet.
    # firewall_batch() is kept for a stand-alone harness model only (HARNESS_FIREWALL=1).
    fw = firewall_batch(m) if os.environ.get("HARNESS_FIREWALL") == "1" else []
    json.dump({"_comment": "LEGACY, skip when the car assembly holds FW-A (it does): the firewall panel, the harness "
                           "hole (D%.1f at X %.0f Z %.0f) and the grommet are built in the car assembly. Empty unless "
                           "regenerated with HARNESS_FIREWALL=1 for a stand-alone harness model."
                           % (m.hole, m.grommet[0], m.grommet[1]),
               "commands": fw}, open(os.path.join(OUT_DIR, "00-firewall.json"), "w"), indent=1)
    tight, stats = [], {}
    for i, hn in enumerate(defs.ORDER, 1):
        cmds = harness_batch(m, hn, tight, stats)
        json.dump({"commands": cmds}, open(os.path.join(OUT_DIR, "%02d-%s.json" % (i, hn)), "w"), indent=1)
    R = routes()["cables"]
    rows = []
    for hn in defs.ORDER:
        for k, c in defs.H[hn].cables.items():
            rc = R.get("%s/%s" % (hn, k))
            l3 = rc["length_mm"] / 1000 if rc else 0.0
            mode = rc["mode"] if rc else "local"
            rows.append([hn, k, len(c["colors"]), awg(c), mode, "%.3f" % l3, "%.3f" % route_m(clean(c["_route"])),
                         "%.2f" % c["length"],
                         "fixed" if c["_fixed"] else ("OK" if 1.10 * l3 + 0.10 <= c["length"] + 1e-9 else "SHORT")])
    with open(OUT_TSV, "w") as f:
        f.write("harness\tcable\twires\tawg\troute\tpath_3d_m\tmanhattan_m\tcut_length_m\tcut_covers_1.1x3d+0.1\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    through = sorted(k for k, v in R.items() if int(m.gin) in v.get("path", ()))
    print("per harness:", json.dumps(stats))
    print("firewall: %d cables in %d looms, bundle ODs %s mm, pack %.1f mm, hole %.1f mm, grommet OD %.1f mm"
          % (len(through), len(m.fw_ods), {k: round(v, 1) for k, v in m.fw_ods.items()}, m.fw_pack_od, m.hole,
             m.hole + 2 * GROMMET_WALL))
    short = [r[:2] for r in rows if r[-1] == "SHORT"]
    print("3D path total %.1f m; cut lengths short of 1.1 x 3D + 0.1 m: %s" % (sum(float(r[5]) for r in rows), short or "none"))
    print("ties moved off the suspension: %s" % (m.tie_moved or "none"))
    print("ties left out (no clear place within %d mm): %s" % (TIE_SHIFT, m.tie_skipped or "none"))
    print("bends under 3 x OD or split: %d" % len(tight))
    for t in tight:
        print("  TIGHT " + t)


if __name__ == "__main__":
    main()
