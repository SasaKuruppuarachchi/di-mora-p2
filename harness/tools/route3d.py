#!/usr/bin/env python3
"""Route every cable of the DI-MORA P2 harness along the chassis tubes, in 3D.

The 2018 frame (harness/geometry/chassis_tubes.json, tube centrelines from the exact STEP) is
turned into a routing graph: each tube section carries one "lane", a line on the tube surface on
the side that is clear (towards the inside of the frame, away from the floor and side panels, the
driver and every other part), sampled about every 40 mm. Lanes of tubes that meet are joined by
short jog edges. Cable ends ("anchors": connector lead points, splices and tees) drop onto the
nearest clear lane points. Each cable is then routed with Dijkstra, largest first, with edges that
already carry cables made cheaper so that cables bundle into looms.

Also: a second lane on the opposite half of a tube where that is clear too (the loom changes sides at
a joint where a clamp or hose blocks the first); panel runs (PANEL_RUNS: the loom P-clipped to the
firewall face, no tube); short straight jumpers between parts under JUMPER mm apart; other parts'
lead points are ends, never ways through. After each pass the tube layering of harness3d.py is
rebuilt and checked against the parts; a harness whose outer layer touches a part is charged
PENALTY x on that tube and everything is routed again (LAYER_PASSES), keeping the best pass.

Kept out of:
  * the driver: the seat shell's convex hull (the driver sits in it), plus boxes for the legs,
    the feet and the shoulders (DRIVER boxes below);
  * every other part of the car (surface samples of every non-frame mesh of the car GLB,
    CLEAR mm of clearance plus the nominal bundle radius);
  * the frame itself (no edge may cut through a tube);
  * the firewall: no edge crosses the main-hoop plane inside the frame, except the one grommet.

Cables between two engine-mounted points (the engine sub-harness, tied to the engine) and the
wheel-corner leads (along the wishbones) run straight; they are outside the frame lanes.

Writes harness/geometry/routes3d.json: the lanes (graph nodes on tubes, with tube axis point and
side), and per cable the node path, its polyline and its 3D length. harness3d.py builds the
SolidCraft model from it and model.py takes the cut lengths from it.

Needs numpy, scipy and trimesh (the output is committed, so the rest of the tools do not).
Usage: python3 -I harness/tools/route3d.py [--glb CAR.glb]

The car mesh: --glb, else the environment variable DIMORA_CAR_GLB, else cad/mesh/DI-MORA_P2_exact.glb (the
2018 car). The car model is not in the repository (the CAD is kept private), so a run needs a car GLB from
outside it. The 2026 reconstruction is routed against the whole-car assembly of the reconstruction
(suspension, steering, body, floor shear panels, sidepods, radiator and shroud, dry-sump tank and lines, clutch
actuator, GCU / boost / clutch-control-unit enclosures), which is not published: pass its GLB (glTF, metres,
Y up) from outside the repository. Bodies of an earlier harness model in that file (names starting with a harness
name, "Firewall", "Route") are ignored, and so is the frame ("chassis 5.8"; the tubes come from chassis_tubes.json).
"""
import heapq
import json
import math
import os
import sys

import numpy as np
import trimesh
from scipy.spatial import ConvexHull, Delaunay, cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import defs                                   # noqa: E402
from geometry import CORNERS3D, LOC, NODES, STEER_AX, STEER_C0, STEER_ROT    # noqa: E402
import harness3d as h3                        # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
TUBES = os.path.join(REPO, "harness", "geometry", "chassis_tubes.json")
GLB_DEFAULT = os.path.join(REPO, "cad", "mesh", "DI-MORA_P2_exact.glb")
GLB = GLB_DEFAULT
# bodies of a harness model already in the car file: not obstacles (the harness is being re-routed)
# the harness's own bodies in a car mesh that already holds it (not obstacles). The firewall panel is the car's
# (FW-A, built by CAD) and is an obstacle; the grommet the looms pass through is not
HARNESS_BODIES = ("main ", "ecu ", "chassis-front ", "rear-gear ", "steering-wheel ", "corner-", "Route ", "Harness ",
                  "IR bracket", "Grid-EYE clamp", "Firewall grommet", "FW-A harness grommet", "FW-A grommet")
OUT = os.path.join(REPO, "harness", "geometry", "routes3d.json")
SUSP = os.path.join(REPO, "harness", "geometry", "suspension_keepout.json")

RB = 6.0                 # nominal bundle radius for the lanes, mm
CLEAR = 4.0              # clearance to other parts, mm
# exhaust primaries, collector, silencer, slip joint and tailpipe: the harness keeps HOT_CLEAR from them; where it
# cannot (a connector on a part next to the exhaust), the run is let through and reported for a DR-1 heat sleeve
HOT_BODIES = ("EX Primary", "EX Collector 2-into-1", "EX Silencer 100", "EX Tailpipe", "EX Collector-silencer")
HOT_CLEAR = 50.0
# the engine: the engine sub-harness is tied to it, so its runs may follow the engine's surface
ENGINE_BODIES = ("engine_mt07", "EngineAssembly")
LAYER_CLEAR = 3.0        # a layered bundle keeps this far from every part (not its own tube), mm
FLOOR_Z = 760.0          # tubes wholly below this are floor tubes (panel underneath)
TUBE_TOL = 0.5           # a lane-to-lane jog may graze a tube by this much (mm)
SPACING = 40.0           # lane sample spacing, mm
JOG = 110.0              # longest jog between lanes of two tubes, mm
DROP = 350.0             # longest drop from an anchor onto a lane, mm
K_DROP = 8
SHARE = 0.55             # cost factor of an edge that already carries cables (bundling)
HOOP_Y = -1523.5         # main-hoop / firewall plane
FW_PANEL = (-1512.0, -1509.0)       # the 1 mm panel at Y -1511..-1510, with 1 mm either side
# X, Z extent the router treats as closed in the main-hoop plane: the firewall opening (X 40-690, Z 722-1260) and
# round the hoop's outside and over the seat back, so a cable from the cockpit to the engine bay crosses the hoop
# plane only at the grommet
FW_BARRIER = ((-120, 600), (880, 1600))       # FW-B upper rear firewall reaches Z 1545
# panel runs (a lane with no tube, the loom P-clipped to a panel). Iteration 7 had one up the firewall's engine face;
# in iteration 8 that face carries the exhaust heat shield and the boost and CCU sit on the cockpit face (Z 755-875),
# so the run is across the cockpit face above them, from beside the CCU to the grommet (without it the CCU cables
# lie on the hoop's bottom tube under the boost, as the outer layer of four, and touch it). It is held 27 mm off the
# panel on standoff P-clips at Z 925: on the panel itself it would be 34 mm from primary P1 behind the firewall
PANEL_RUNS = {"fw-cockpit": ((490.0, -1539.0, 925.0), (240.0, -1539.0, 925.0), (0.0, -1.0, 0.0))}
PANEL_JOG = 250.0        # a panel run reaches the tube lanes around it this far (the loom leaves the panel there)
GROMMET = (225.0, 856.0)                   # X, Z of the one pass-through. Iteration 8: moved from X 381, Z 770, where
# the L coolant cold branch sits 4 mm behind the panel; here a 33 mm radius is clear on both faces (boost terminals,
# seat, hoop leg, coolant hoses) and the exhaust is 119 mm away
# straight lead either side of the grommet, square to the firewall. The engine-side lead ends 20 mm off FW-A: the
# oil feed hose (tank to engine) runs 38 mm behind the panel below the grommet, and the looms turn down in front of it
# (at -1475 a loom from the 2 x 2 pack ran 4 mm into it)
G_IN, G_OUT = -1550.0, -1490.0
DRIVER = [  # boxes (min, max): legs, feet, shoulders; the seat hull is added from the mesh
    ((232, -2700, 822), (530, -1960, 1090)),
    ((250, -3010, 800), (512, -2700, 1010)),
    ((205, -1760, 1000), (557, -1560, 1760)),
]
# Parts that may be missing from the car mesh, as boxes (min, max) grown by RB + CLEAR: the dry-sump oil tank over
# the diff (2026-12, from the team's photos; not in the 2018 car GLB).
KEEPOUT = [
    ((324 - 10, -1035 - 10, 905 - 10), (472 + 10, -886 + 10, 1110 + 10)),
]
ENGINE = {"ENG", "ENG_TOP", "INJ1", "INJ2", "CRANK", "CAM", "CLT", "IAT", "MAP", "OILT", "OILP", "STARTER",
          "ENG_GND", "GPOS", "NSW", "COIL1", "COIL2", "STATOR", "TB", "GA", "DRYSUMP", "LAMBDA"}
CORNER = ("U", "WS", "IR", "TT")
HUBS = {"EB", "RF_L", "DASH_T", "FWX", "FWC", "XFL", "XFR", "XRL", "XRR"}   # splices, tees, inline joints: on the harness itself
HUB_CLEAR = 14.0         # a hub (inline connector on the loom) keeps this far from every part, mm
E_EXEMPT = 0.0           # the drop from the corner exit point (beside the wishbone pivot) to the frame lanes: checked all the way
# a part on the same bracket as another: its lead runs down beside the other part's lead and joins that loom there
# (the side shutdown button above the LVMS: the FW-D liner and closing strip box in the hoop leg above the LVMS)
LEAD_VIA = {"SDB_SIDE": ("LVMS", (12.0, 0.0, 0.0))}
EXEMPT = {"TERM0": 80, "IGN": 70, "APPS": 160, "BSE": 160, "BOTS": 160, "BLSW": 160, "SWQR": 120, "DASH": 80, "ESTOP": 80,
          "SWCB": 5}     # the column bracket: the lead is checked against the steering sweep from the connector on


def corner(k):
    return k.startswith(CORNER) and k[-2:] in ("FL", "FR", "RL", "RR") and not k.startswith("X")


def susp_points(step=2.0):
    """Surface samples of the 2026 suspension (wishbones, rod ends, chassis tabs, pushrods, tie rods, rockers,
    dampers): cylinders and oriented boxes from geometry/suspension_keepout.json."""
    if not os.path.exists(SUSP):
        return np.zeros((0, 3))
    pts = []
    for b in json.load(open(SUSP))["bodies"]:
        if "cyl" in b:
            a, c = np.array(b["cyl"][0]), np.array(b["cyl"][1])
            m = trimesh.creation.cylinder(radius=b["r"], segment=[a, c], sections=24)
        else:
            T = np.eye(4)
            T[:3, :3] = np.array(b["axes"]).T
            T[:3, 3] = b["centre"]
            m = trimesh.creation.box(extents=2 * np.array(b["half"]), transform=T)
        p, _ = trimesh.sample.sample_surface_even(m, int(max(50, m.area / (step * step))), seed=1)
        pts.append(np.vstack([p, m.vertices]))
    return np.vstack(pts)


# ---------------------------------------------------------------------------- obstacles
def cache_file():
    import hashlib
    tag = hashlib.sha1(("v6|%s|%d|%d" % (os.path.abspath(GLB), os.path.getsize(GLB), int(os.path.getmtime(GLB)))).encode())
    return os.path.join(os.environ.get("TMPDIR", "/tmp"), "di-mora-p2-obstacles-%s.npz" % tag.hexdigest()[:12])


def load_obstacles():
    """Surface samples (2 mm grid) of every non-frame, non-harness mesh, and the seat's convex hull.
    Returns (other parts, engine, exhaust (hot), seat hull)."""
    CACHE = cache_file()
    if os.path.exists(CACHE):
        z = np.load(CACHE)
        P, E, H, seat = z["P"], z["E"], z["H"], z["seat"]
    else:
        scene = trimesh.load(GLB)
        # glb -> STEP frame (mm, Z up)
        T = np.diag([1000.0, 1000.0, 1000.0, 1]) @ trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0])
        pts, eng, hot, seat, steer = [], [], [], [], []
        for node in scene.graph.nodes_geometry:
            if node.startswith("chassis 5.8") or node.startswith(HARNESS_BODIES):
                continue
            M, g = scene.graph[node]
            m = scene.geometry[g].copy()
            v = m.vertices
            if np.abs(v).max() > 2000 and np.array_equal(v, np.round(v)):   # KHR_mesh_quantization: normalized int16
                m.vertices = v / 32767.0                                   # (float mm meshes, e.g. a re-meshed seat, stay)
            m.apply_transform(T @ M)
            n = int(min(300000, max(50, m.area / 2.0)))
            p, _ = trimesh.sample.sample_surface_even(m, n, seed=1)
            if len(p) < 0.9 * n:                     # sample_surface_even falls short on thin faces: top up
                p = np.vstack([p, trimesh.sample.sample_surface(m, n - len(p), seed=2)[0]])
            (hot if node.startswith(HOT_BODIES) else eng if node.startswith(ENGINE_BODIES) else pts).append(
                np.vstack([p, m.vertices]))
            if node.startswith(STEER_ROT):
                steer.append(np.vstack([p, m.vertices]))
            if node.startswith("Seat-new"):
                seat.append(m.vertices)
        grid = lambda L: np.unique(np.round(np.vstack(L) / 2.0), axis=0) * 2.0 if L else np.zeros((0, 3))
        P, E, H = grid(pts), grid(eng), grid(hot)
        if steer:
            P = np.unique(np.vstack([P, np.round(steer_sweep(np.vstack(steer)) / 2.0) * 2.0]), axis=0)
        seat = np.vstack(seat)
        np.savez_compressed(CACHE, P=P, E=E, H=H, seat=seat)
    # the driver sits in front of the seat back: the hull stops 30 mm ahead of the firewall, so the space between the
    # seat back and the firewall (boost, CCU and the cockpit-face panel run since iteration 8) is not "driver"; the
    # seat's own surfaces stay obstacles like every other part
    seat = seat[seat[:, 1] < FW_PANEL[0] - 34.0]
    seat = seat[ConvexHull(seat).vertices]          # the hull's corners only (the meshed 2026 seat has 1 M vertices)
    return P, E, H, Delaunay(seat)


def steer_sweep(S):
    """Surface samples (about 2 mm) of the volume the steering wheel, quick release and column sweep when the wheel
    turns (a full turn: more than the +-141 deg lock, and simpler): per 2 mm along the column axis, a ring at the
    largest radius any turning part reaches there, plus the annular steps between neighbouring rings. A static
    harness run then keeps RB from the sweep, not only from the parts at rest."""
    c, ax = np.array(STEER_C0), np.array(STEER_AX) / np.linalg.norm(STEER_AX)
    e1 = np.cross(ax, [0, 0, 1.0]); e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    d = S - c
    s = d @ ax
    r = np.linalg.norm(d - np.outer(s, ax), axis=1)
    lo = math.floor(s.min() / 2.0)
    rmax = {}
    for b, rr in zip(np.floor(s / 2.0).astype(int) - lo, r):
        rmax[b] = max(rmax.get(b, 0.0), rr)
    out = []
    def ring(sc, R):
        n = max(8, int(2 * math.pi * R / 2.0))
        a = np.linspace(0, 2 * math.pi, n, endpoint=False)
        return c + sc * ax + R * (np.outer(np.cos(a), e1) + np.outer(np.sin(a), e2))
    keys = sorted(rmax)
    for b in keys:
        out.append(ring((b + lo + 0.5) * 2.0, rmax[b]))
        nb = rmax.get(b + 1, 0.0)
        for R in np.arange(min(rmax[b], nb), max(rmax[b], nb), 2.0):       # the step to the next ring
            out.append(ring((b + lo + 1) * 2.0, R))
        if b - 1 not in rmax:                                                # the end face
            for R in np.arange(0, rmax[b], 2.0):
                out.append(ring((b + lo) * 2.0, R))
    return np.vstack(out)


class World:
    def __init__(self):
        P, E, H, self.seat = load_obstacles()
        S = susp_points()
        self.Pne = np.vstack([P, S]) if len(S) else P          # every part but the engine and the exhaust
        self.P = np.vstack([self.Pne, E])
        self.susp = (len(P), len(P) + len(S))                   # index range of the suspension samples in P
        self.H = H
        self.kd = cKDTree(self.P)
        self.kd_ne = cKDTree(self.Pne)
        self.kd_hot = cKDTree(H if len(H) else np.array([[1e6, 1e6, 1e6]]))
        T = json.load(open(TUBES))["tubes"]
        self.segs = []                           # (tube id, a, b, r)
        for t in T:
            for a, b in zip(t["pts"], t["pts"][1:]):
                self.segs.append((t["id"], np.array(a, float), np.array(b, float), t["r"]))
        self.A = np.array([s[1] for s in self.segs])
        self.B = np.array([s[2] for s in self.segs])
        self.R = np.array([s[3] for s in self.segs])

    def tube_dist(self, p):
        """Distance from points p (n, 3) to every tube axis segment (n, m)."""
        d = self.B - self.A
        L2 = (d * d).sum(1)
        t = np.clip(((p[:, None, :] - self.A[None]) * d[None]).sum(2) / L2[None], 0, 1)
        q = self.A[None] + t[..., None] * d[None]
        return np.linalg.norm(p[:, None, :] - q, axis=2)

    def in_driver(self, p):
        # in the seat bucket: inside its hull and at least 25 mm above the shell's underside (the
        # boxes of the electronics bay touch the shell's underside in the 2018 CAD)
        ins = (self.seat.find_simplex(p) >= 0) & (self.seat.find_simplex(p - np.array([0, 0, 25.0])) >= 0)
        for lo, hi in DRIVER + KEEPOUT:
            ins |= np.all((p >= lo) & (p <= hi), axis=1)
        return ins

    def hot_dist(self, p):
        return self.kd_hot.query(np.atleast_2d(p))[0]

    def clear(self, a, b, rb=RB, exempt_a=0.0, exempt_b=0.0, tubes=True, hot=True, engine=True):
        """Is the straight run a -> b clear of parts, driver and tubes (bundle radius rb)?
        The first exempt_a / last exempt_b mm are not checked against parts and driver (the run
        ends on a part there); the tubes are checked all the way but the last 10 mm. hot: keep HOT_CLEAR
        from the exhaust (all but the last 15 mm). engine=False: the run may touch the engine (tied to it)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        n = max(2, int(L / 4) + 1)
        s = np.linspace(0, 1, n)
        p_all = a[None] + s[:, None] * (b - a)[None]
        if tubes:
            near_end = (s * L < 10) | ((1 - s) * L < 10)
            q = p_all[~near_end]
            if len(q) and (self.tube_dist(q) - self.R[None] < rb - TUBE_TOL).any():
                return False
        if hot:
            q = p_all[(s * L >= 15) & ((1 - s) * L >= 15)]
            if len(q) and (self.kd_hot.query(q)[0] < rb + HOT_CLEAR).any():
                return False
        keep = (s * L >= exempt_a - 1e-9) & ((1 - s) * L >= exempt_b - 1e-9)
        if not keep.any():
            return True
        p = p_all[keep]
        d, _ = (self.kd if engine else self.kd_ne).query(p)
        if (d < rb + CLEAR).any():
            return False
        if self.in_driver(p).any():
            return False
        return True


def fw_side(y):
    return -1 if y < FW_PANEL[0] else (1 if y > FW_PANEL[1] else 0)


def crosses_firewall(a, b):
    """Does the run a -> b pass through the firewall panel (anywhere but the grommet)?"""
    sa, sb = fw_side(a[1]), fw_side(b[1])
    if sa == sb and sa != 0:
        return False
    y = (FW_PANEL[0] + FW_PANEL[1]) / 2
    t = 0.5 if abs(b[1] - a[1]) < 1e-6 else min(1, max(0, (y - a[1]) / (b[1] - a[1])))
    x, z = a[0] + t * (b[0] - a[0]), a[2] + t * (b[2] - a[2])
    (x0, z0), (x1, z1) = FW_BARRIER
    return x0 <= x <= x1 and z0 <= z <= z1


# ---------------------------------------------------------------------------- lanes
def unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def lanes(W):
    """One lane per tube segment: the clear side, preferring the inside of the frame."""
    nodes, edges, info = [], {}, []
    fw_poly = h3.FW_OUTLINE
    for si, (tid, a, b, r) in enumerate(W.segs):
        ax = unit(b - a)
        L = np.linalg.norm(b - a)
        mid = (a + b) / 2
        ref = np.array([0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0])
        e1 = unit(np.cross(ax, ref))
        e2 = np.cross(ax, e1)
        # inside of the frame: towards the car's centre line at mid height of the bay
        zc = 960.0
        pref = np.array([381.0 - mid[0], 0.0, zc - mid[2]])
        if mid[1] > HOOP_Y - 15 and mid[1] < HOOP_Y + 15 and abs(ax[1]) < 0.3:
            pref += np.array([0, -250.0, 0])          # hoop tubes: driver side (firewall on the engine side)
        pref = unit(pref - ax * pref.dot(ax))
        n_s = max(2, int(L / 10) + 1)
        s = np.linspace(0, 1, n_s)
        inner = (s * L > 30) & ((1 - s) * L > 30)
        if not inner.any():
            inner = np.ones_like(s, bool)
        cand = []
        for k in range(24):
            th = 2 * math.pi * k / 24
            u = math.cos(th) * e1 + math.sin(th) * e2
            if max(a[2], b[2]) < FLOOR_Z and u[2] < -0.35:
                continue                      # under a floor tube: outside the car, on the floor panel
            p = a[None] + s[inner, None] * (b - a)[None] + (r + RB) * u[None]
            d, _ = W.kd.query(p)
            hits = int((d < RB + CLEAR).sum()) + 3 * int(W.in_driver(p).sum())
            hits += int((W.kd_hot.query(p)[0] < RB + HOT_CLEAR).sum())
            td = W.tube_dist(p) - W.R[None]
            td[:, si] = 99
            hits += int((td < RB - TUBE_TOL).sum())
            # a thin bundle sits closer to its tube: check that position against the other tubes too
            p2 = a[None] + s[inner, None] * (b - a)[None] + (r + 2.0) * u[None]
            td2 = W.tube_dist(p2) - W.R[None]
            td2[:, si] = 99
            hits += int((td2 < 2.0 - TUBE_TOL).sum())
            # firewall panel: engine side of the hoop plane, inside the outline
            for q in p:
                if -1511.5 < q[1] < -1509 + RB and inside(fw_poly, q[0], q[2]):
                    hits += 1
            score = hits * 1000 - u.dot(pref)
            cand.append((score, k, u, hits))
        cand.sort(key=lambda x: (x[0], x[1]))
        _, _, u, hits = cand[0]
        sides = [(u, hits, 0)]
        # a second lane on the opposite half of the tube, where a part clamped to the tube or a hose beside it
        # cuts the first one: the loom can change sides at a tube joint
        other = [c for c in cand if c[2].dot(u) < -0.2 and c[3] == 0]
        if other and hits == 0:
            sides.append((other[0][2], other[0][3], 1))
        n = max(2, int(math.ceil(L / SPACING)) + 1)
        for u, hits, ln in sides:
            ids = []
            t_ = np.linspace(0, 1, n)
            cs = a[None] + t_[:, None] * (b - a)[None]
            # a lane node at a tube joint can sit inside the neighbouring tube (the lane check above skips the
            # last 30 mm): drop such nodes, at the lane radius and where a thin bundle would sit
            ok = np.ones(n, bool)
            for rr in (RB, 2.0):
                td = W.tube_dist(cs + (r + rr) * u[None]) - W.R[None]
                td[:, si] = 99
                ok &= td.min(1) >= rr - TUBE_TOL
            for c, good in zip(cs, ok):
                if not good:
                    ids.append(None)
                    continue
                ids.append(len(nodes))
                nodes.append(c + (r + RB) * u)
                info.append({"seg": si, "tube": tid, "c": c, "u": u, "ax": ax, "r": r, "blocked": hits > 0, "lane": ln})
            for i, j in zip(ids, ids[1:]):
                if i is None or j is None:
                    continue
                if W.clear(nodes[i], nodes[j]) and not crosses_firewall(nodes[i], nodes[j]):
                    edges[(i, j)] = ("tube", np.linalg.norm(nodes[i] - nodes[j]))
    # panel runs: the loom P-clipped to a panel (no tube there); a lane on the panel face, c on the face,
    # u its normal, r 0. harness3d places the bundles on it like on a tube and puts no cable ties on it
    for name, (a, b, u) in PANEL_RUNS.items():
        a, b, u = np.array(a, float), np.array(b, float), unit(np.array(u, float))
        L = np.linalg.norm(b - a)
        ids = []
        for t in np.linspace(0, 1, max(2, int(math.ceil(L / SPACING)) + 1)):
            c = a + t * (b - a)
            ids.append(len(nodes))
            nodes.append(c + RB * u)
            info.append({"seg": name, "tube": name, "c": c, "u": u, "ax": unit(b - a), "r": 0.0, "blocked": False,
                         "lane": 0, "panel": True})
        for i, j in zip(ids, ids[1:]):
            if W.clear(nodes[i], nodes[j]):
                edges[(i, j)] = ("tube", np.linalg.norm(nodes[i] - nodes[j]))
            else:
                print("  WARNING: panel run %s blocked at %s" % (name, np.round(nodes[i]).tolist()))
    return nodes, edges, info


def inside(poly, x, y):
    c = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def jogs(W, nodes, edges, info):
    P = np.array(nodes)
    kd = cKDTree(P)
    pairs = set(kd.query_pairs(JOG))
    for i, f in enumerate(info):
        if f.get("panel"):
            pairs |= {(min(i, j), max(i, j)) for j in kd.query_ball_point(P[i], PANEL_JOG) if j != i}
    for i, j in sorted(pairs):
        if info[i]["seg"] == info[j]["seg"]:
            continue
        a, b = P[i], P[j]
        if crosses_firewall(a, b) or not W.clear(a, b):
            continue
        d = np.linalg.norm(a - b)
        edges[(min(i, j), max(i, j))] = ("jog", d)


# ---------------------------------------------------------------------------- anchors
def anchor_point(key):
    return np.array(h3.anchor_point(key), float)


class Router:
    def __init__(self):
        print("loading obstacles ...", flush=True)
        self.W = World()
        print("obstacle samples %d" % len(self.W.P), flush=True)
        nodes, edges, info = lanes(self.W)
        print("lane nodes %d, tube edges %d" % (len(nodes), len(edges)), flush=True)
        jogs(self.W, nodes, edges, info)
        print("edges with jogs %d" % len(edges), flush=True)
        self.nodes, self.edges, self.info = nodes, edges, info
        self.kd = cKDTree(np.array(nodes))
        self.adj = {}
        for (i, j), (kind, d) in edges.items():
            self.adj.setdefault(i, []).append(j)
            self.adj.setdefault(j, []).append(i)
        self.kind = {k: v[0] for k, v in edges.items()}
        self.base = {k: v[1] * (1.0 if v[0] == "tube" else 1.4) + (0 if v[0] == "tube" else 12) for k, v in edges.items()}
        self.load = {}
        self.anchor = {}
        self.add_grommet()
        self.add_hubs()
        self.main = self.component(self.g[0])     # the connected lane network (both sides of the grommet)
        self.penalty = {}                          # (harness, seg) -> cost factor: layered bundle would hit a part

    def new_node(self, p, inf):
        self.nodes.append(np.asarray(p, float))
        self.info.append(inf)
        return len(self.nodes) - 1

    def link(self, i, j, kind, cost):
        k = (min(i, j), max(i, j))
        self.edges[k] = (kind, float(np.linalg.norm(self.nodes[i] - self.nodes[j])))
        self.kind[k] = kind
        self.base[k] = cost
        self.adj.setdefault(i, []).append(j)
        self.adj.setdefault(j, []).append(i)

    def drops(self, i, p, exempt=0.0, radius=DROP, k=K_DROP, factor=1.6, allow_fw=False, only=None, hot=True,
              engine=True):
        d, idx = self.kd.query(p, k=200 if only is not None else 60, distance_upper_bound=radius)
        n = 0
        for dd, j in zip(d, idx):
            if not np.isfinite(dd) or j == i or j >= len(self.nodes):
                continue
            if only is not None and j not in only:
                continue
            q = self.nodes[j]
            if not allow_fw and crosses_firewall(p, q):
                continue
            if not self.W.clear(p, q, exempt_a=exempt, hot=hot, engine=engine):
                continue
            self.link(i, j, "drop", factor * dd + 25 + (0 if hot else 400))
            n += 1
            if n >= k:
                break
        return n

    def add_grommet(self):
        x, z = GROMMET
        gi = self.new_node((x, G_IN, z), {"grommet": "in"})
        go = self.new_node((x, G_OUT, z), {"grommet": "out"})
        self.link(gi, go, "grommet", G_OUT - G_IN)
        a = self.drops(gi, self.nodes[gi], radius=300)
        b = self.drops(go, self.nodes[go], radius=300)
        self.g = (gi, go)
        print("grommet links: driver side %d, engine side %d" % (a, b))

    def add_hubs(self):
        """Splices, tees and inline joints sit on a lane point near their nominal place."""
        main = self.component(self.g[0])
        lane = [i for i, f in enumerate(self.info) if "seg" in f and not f["blocked"] and i in main]
        P = np.array([self.nodes[i] for i in lane])
        for k in sorted(HUBS):
            want = np.array(LOC[k][0], float)
            if k == "FWX":
                want = np.array([GROMMET[0], G_OUT + 50, GROMMET[1] + 40])
            if k == "FWC":                       # XFW1: inline on the cockpit side, just ahead of the grommet
                want = np.array([GROMMET[0], G_IN - 50, GROMMET[1] + 30])
            side = fw_side(want[1])
            outb = math.copysign(1, want[0] - 381.0)
            dist = np.linalg.norm(P - want, axis=1)
            ok = [i for i in np.argsort(dist)[:120]
                  if self.adj.get(lane[i]) and fw_side(P[i][1]) == side and self.W.kd.query(P[i])[0] > HUB_CLEAR
                  and self.W.hot_dist(P[i])[0] > HOT_CLEAR + 10]
            # corner connectors: on the outboard side of the tube if that costs under 60 mm, else the nearest lane
            out_ok = [i for i in ok if not k.startswith("X") or self.info[lane[i]]["u"][0] * outb > 0.0]
            if k in ("FWX", "FWC"):                 # inline joints at the firewall: on the grommet's straight lead
                j = self.g[0] if side < 0 else self.g[1]
                self.anchor[k] = j
                print("hub %-7s -> grommet lead node %d %s" % (k, j, np.round(self.nodes[j]).tolist()))
                continue
            j = lane[out_ok[0] if out_ok and dist[out_ok[0]] < dist[ok[0]] + 60 else ok[0]]
            self.anchor[k] = j
            print("hub %-7s -> lane node %d %s (%.0f mm from nominal)" % (
                k, j, np.round(self.nodes[j]).tolist(), np.linalg.norm(self.nodes[j] - want)))

    def component(self, s):
        """Nodes reachable from s; other parts' anchors are ends, not ways through (as in dijkstra)."""
        seen, st = {s}, [s]
        while st:
            u = st.pop()
            for v in self.adj.get(u, ()):
                if v not in seen and "anchor" in self.info[v]:
                    seen.add(v)
                    continue
                if v not in seen:
                    seen.add(v)
                    st.append(v)
        return seen

    def anchor_of(self, key):
        if key in self.anchor:
            return self.anchor[key]
        p = anchor_point(key)
        if key in LEAD_VIA:
            via, off = LEAD_VIA[key]
            v = self.anchor_of(via)
            i = self.new_node(p, {"anchor": key})
            w = self.new_node(self.nodes[v] + np.array(off), {"free": True})
            self.link(i, w, "drop", float(np.linalg.norm(self.nodes[w] - p)))
            for j in list(self.adj.get(v, ())):
                if "anchor" not in self.info[j]:
                    self.link(w, j, "drop", self.base[(min(v, j), max(v, j))])
            print("  anchor %s %s: lead down beside %s" % (key, np.round(p).tolist(), via))
            self.anchor[key] = i
            return i
        i = self.new_node(p, {"anchor": key})
        ex = EXEMPT.get(key, 30)
        eng = key not in ENGINE                 # engine points: the sub-harness is tied to the engine, may touch it
        n = self.drops(i, p, exempt=ex, engine=eng)
        if (n == 0 or not (self.component(i) & self.main)) and key in ENGINE:
            # engine-mounted parts sit among the intake, exhaust and hoses: a clean run round them with a waypoint
            # before a longer drop that may cut through a part near the connector
            n += self.bridge(i, p, ex, eng, key, 400)
        if n == 0 or not (self.component(i) & self.main):
            n += self.drops(i, p, exempt=ex + 60, radius=2 * DROP, factor=2.5, only=self.main, engine=eng)
        if n == 0 or not (self.component(i) & self.main):
            # next to the exhaust: let the drop through, it gets a heat sleeve
            m = self.drops(i, p, exempt=ex + 60, radius=2 * DROP, factor=2.5, only=self.main, engine=eng, hot=False)
            if m:
                print("  anchor %s %s: drop within %.0f mm of the exhaust (heat sleeve)" % (key, np.round(p).tolist(), HOT_CLEAR))
            n += m
        if not (self.component(i) & self.main):
            # boxed in (a panel or a bracket between the part and the nearest lanes): one free-air waypoint
            n += self.bridge(i, p, ex, eng, key, 200)
        if n == 0:
            print("  WARNING: anchor %s %s has no clear drop" % (key, np.round(p).tolist()))
        self.anchor[key] = i
        return i

    def bridge(self, i, p, ex, eng, key, nmax):
        """Join anchor i to the nearest lane node it can reach in free air with one waypoint; 1 if done."""
        d, idx = self.kd.query(p, k=nmax, distance_upper_bound=2 * DROP)
        tried = 0
        for dd, j in zip(d, idx):
            if not np.isfinite(dd) or j not in self.main or j >= len(self.nodes) or crosses_firewall(p, self.nodes[j]):
                continue
            tried += 1
            if tried > 40:
                break
            way = free_path(self, p, self.nodes[j], RB, engine=eng, exempt=ex)
            if way is not None:
                ids = [i] + [self.new_node(w, {"free": True}) for w in way] + [j]
                for u, v in zip(ids, ids[1:]):
                    self.link(u, v, "drop", 2.5 * float(np.linalg.norm(self.nodes[u] - self.nodes[v])) + 25)
                print("  anchor %s %s: free-air run to the lanes via %s" % (
                    key, np.round(p).tolist(), [np.round(w).tolist() for w in way]))
                return 1
        return 0

    # ------------------------------------------------------------------ corners (2026 suspension model)
    def corner_node(self, name, tag):
        """A node of a corner path (geometry/corners3d.json): an anchor (connector lead point), a free point
        (breakout, service loop) or a point on a wishbone leg (carries tube data, so the loom is tied to the leg)."""
        key = ("corner", name)
        if key in self.anchor:
            return self.anchor[key]
        cn = CORNERS3D[tag]
        if name in cn["nodes"]:
            n = cn["nodes"][name]
            if "seg" in n:
                inf = {"seg": n["seg"], "tube": n["seg"], "c": np.array(n["c"]), "u": np.array(n["u"]),
                       "ax": np.array(n["ax"]), "r": n["r"], "blocked": False, "corner": name}
            else:
                inf = {"corner": name}
            i = self.new_node(n["p"], inf)
        else:
            i = self.new_node(anchor_point(name), {"anchor": name})
        self.anchor[key] = i
        return i

    def corner_path(self, hn, k, a, b):
        """Corner cables: the explicit path from the wheel end along the wishbone leg (corners3d.json), then, for
        cables that go on to the frame (chassis connector, damper pot), Dijkstra on the frame lanes from the
        leg's frame end."""
        if not hn.startswith("corner-"):
            return None
        tag = hn[-2:].upper()
        names = CORNERS3D.get(tag, {}).get("paths", {}).get(k)
        if not names:
            return None
        path = [self.corner_node(nm, tag) for nm in names]
        other = b if names[0] == a else a
        if names[-1] != other:                     # on to the frame: from the leg end E
            e = path[-1]
            if ("drops", e) not in self.anchor:
                n = self.drops(e, self.nodes[e], exempt=E_EXEMPT)
                if n == 0 or not (self.component(e) & self.main):
                    # the lanes next to the leg end may be cut off (a part clamped to the tube): drop into the network
                    n += self.drops(e, self.nodes[e], exempt=E_EXEMPT, radius=2 * DROP, factor=2.5, only=self.main)
                print("  corner %s: leg end %s, %d drops to the frame lanes" % (tag, np.round(self.nodes[e]).tolist(), n))
                self.anchor[("drops", e)] = n
            t = self.anchor_of(other)
            tail = self.dijkstra(e, t, hn)
            if tail is None:
                print("  WARNING: %s/%s: no lane path from the wishbone to %s" % (hn, k, other))
                return None
            for u, v in zip(tail, tail[1:]):
                kk = (min(u, v), max(u, v))
                self.load[kk] = self.load.get(kk, 0) + 1
            path = path + tail[1:]
        if names[0] != a:
            path = path[::-1]
        pts = [self.nodes[i] for i in path]
        L = sum(float(np.linalg.norm(q - p)) for p, q in zip(pts, pts[1:]))
        return {"from": a, "to": b, "mode": "corner", "path": [int(i) for i in path],
                "pts": [np.round(p, 1).tolist() for p in pts], "length_mm": round(L, 1)}

    def cost(self, k, hn=None):
        c = self.base[k]
        c = c * SHARE if self.load.get(k) else c
        if hn and self.penalty:
            f = max(self.penalty.get((hn, self.info[i].get("seg")), 1.0) for i in k)
            c = c * f + (150.0 if f > 1 else 0.0)
        return c

    def dijkstra(self, s, t, hn=None):
        dist = {s: 0.0}
        prev = {}
        pq = [(0.0, s)]
        while pq:
            d, u = heapq.heappop(pq)
            if u == t:
                break
            if d > dist.get(u, 1e18):
                continue
            for v in self.adj.get(u, ()):
                if v != t and "anchor" in self.info[v]:
                    continue                     # another part's connector is an end, not a way through
                k = (min(u, v), max(u, v))
                nd = d + self.cost(k, hn)
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(pq, (nd, v))
        if t not in dist:
            return None
        path = [t]
        while path[-1] != s:
            path.append(prev[path[-1]])
        return path[::-1]


def free_path(R, pa, pb, rb, engine=False, exempt=20):
    """Engine sub-harness run pa -> pb in free air, tied to the engine: [] if the straight run is clear of every part
    but the engine (and HOT_CLEAR from the exhaust), else one or two waypoints round the obstacle; None if nothing
    clear was found (then the run stays straight and shows in the clash report)."""
    ok = lambda a, b, hot: (not crosses_firewall(a, b) and
                            R.W.clear(a, b, rb=rb, exempt_a=exempt if a is pa else 0, exempt_b=20, hot=hot,
                                      engine=engine))
    for hot in (True, False):
        if ok(pa, pb, hot):
            return []
        m = (pa + pb) / 2
        g = np.arange(-240, 241, 30.0)
        W = m[None] + np.array([[x, y, z] for x in g for y in g for z in g])
        L = np.linalg.norm(W - pa, axis=1) + np.linalg.norm(W - pb, axis=1)
        for i in np.argsort(L)[:1500]:
            if ok(pa, W[i], hot) and ok(W[i], pb, hot):
                return [W[i]]
    return None


def direct(a, b):
    return (a in ENGINE and b in ENGINE) or corner(a) or corner(b)


def main():
    global GLB
    if "--glb" in sys.argv:
        GLB = os.path.abspath(sys.argv[sys.argv.index("--glb") + 1])
    elif os.environ.get("DIMORA_CAR_GLB"):
        GLB = os.path.abspath(os.environ["DIMORA_CAR_GLB"])
    print("car mesh: %s" % (os.path.relpath(GLB, REPO) if GLB == GLB_DEFAULT else os.path.basename(GLB)), flush=True)
    R = Router()
    best = None
    for it in range(LAYER_PASSES):
        out, fails = route_all(R)
        hits, bad = layer_hits(R, out)
        print("pass %d: %.1f m, %d failed, layered bundles hitting parts on %d (harness, tube) places: %s" % (
            it + 1, sum(v["length_mm"] for v in out.values()) / 1000, len(fails), len(hits),
            ", ".join("%s@%s" % (h, R.info[i]["tube"]) for (h, _), i in sorted(hits.items())[:12]) or "none"))
        # fewest failures, then fewest layer hits, but a hit is only worth 2 m of extra harness: the penalty passes
        # can push a loom a long way round for one tube, where a standoff clip would do
        score = (len(fails), len(hits) + sum(v["length_mm"] for v in out.values()) / 2000.0)
        if best is None or score < best[4]:
            best = (out, fails, hits, dict(R.load), score)
        if not hits:
            break
        for k in bad:
            R.penalty[k] = R.penalty.get(k, 1.0) * PENALTY
    out, fails, hits, R.load, _ = best
    write(R, out, fails, hits)


LAYER_PASSES = 6
JUMPER = 300.0            # a cable between two parts this close, with a clear straight run, goes straight (W02)
PENALTY = 40.0
GAP3D = 0.3               # harness3d.GAP: bundle to tube surface


def route_all(R):
    R.load = {}
    jobs = []
    for hn in defs.ORDER:
        for k, c in defs.H[hn].cables.items():
            r = c["_route"]
            if len(r) < 2 or r[0] == r[-1]:
                continue
            od = h3.bundle_od(h3.cable_items(c))
            jobs.append((-od, -len(r), hn, k, r[0], r[-1]))
    jobs.sort()
    out = {}
    fails = []
    hn_of = {}
    for _, _, hn, k, a, b in jobs:
        cp = R.corner_path(hn, k, a, b)
        if cp is not None:
            out["%s/%s" % (hn, k)] = cp
            continue
        pa = R.nodes[R.anchor[a]] if a in HUBS else anchor_point(a)
        pb = R.nodes[R.anchor[b]] if b in HUBS else anchor_point(b)
        jumper = (a not in HUBS and b not in HUBS and np.linalg.norm(pb - pa) < JUMPER and not crosses_firewall(pa, pb)
                  and R.W.clear(pa, pb, exempt_a=30, exempt_b=30))
        if direct(a, b) and not jumper:
            # engine sub-harness: straight if that is clear of everything but the engine, else round the obstacle
            od = h3.bundle_od(h3.cable_items(defs.H[hn].cables[k]))
            way = free_path(R, pa, pb, od / 2)
            if way:
                ids = [R.anchor_of(a)] + [R.new_node(w, {"free": True}) for w in way] + [R.anchor_of(b)]
                for u, v in zip(ids, ids[1:]):
                    R.kind[(min(u, v), max(u, v))] = "free"
                pts = [R.nodes[i] for i in ids]
                out["%s/%s" % (hn, k)] = {"from": a, "to": b, "mode": "lanes", "path": [int(i) for i in ids],
                                          "pts": [np.round(q, 1).tolist() for q in pts],
                                          "length_mm": round(sum(float(np.linalg.norm(q - p)) for p, q in zip(pts, pts[1:])), 1)}
                continue
        if direct(a, b) or jumper:
            out["%s/%s" % (hn, k)] = {"from": a, "to": b, "mode": "direct",
                                      "pts": [np.round(pa, 1).tolist(), np.round(pb, 1).tolist()],
                                      "length_mm": round(float(np.linalg.norm(pb - pa)), 1)}
            continue
        s, t = R.anchor_of(a), R.anchor_of(b)
        path = R.dijkstra(s, t, hn)
        if path is None:
            fails.append((hn, k, a, b))
            continue
        for u, v in zip(path, path[1:]):
            kk = (min(u, v), max(u, v))
            R.load[kk] = R.load.get(kk, 0) + 1
        pts = [R.nodes[i] for i in path]
        L = sum(float(np.linalg.norm(q - p)) for p, q in zip(pts, pts[1:]))
        out["%s/%s" % (hn, k)] = {"from": a, "to": b, "mode": "lanes", "path": [int(i) for i in path],
                                  "pts": [np.round(p, 1).tolist() for p in pts], "length_mm": round(L, 1)}
    return out, fails


def _hn(f):
    """A lane node's tube data as harness3d.py sees it (plain lists)."""
    return {"seg": f["seg"], "tube": f["tube"], "u": [float(x) for x in f["u"]], "ax": [float(x) for x in f["ax"]]}


def layer_hits(R, out):
    """Build the tube layering the way harness3d.py does (harnesses sharing a tube stacked outward in the order
    main, ecu, chassis-front, rear-gear, each layer the bundle OD of that harness there) and check each layer's
    bundle against the car's parts and the other tubes. Returns {(harness, seg): example node} of the hits and the
    set of (harness, seg) to push off: the outermost hitting layer of each seg."""
    items = {}                                   # (hn, node) -> cable items on edges at that node
    for key, v in out.items():
        hn, k = key.split("/")
        c = defs.H[hn].cables[k]
        for i in v.get("path", []):
            items.setdefault((hn, i), []).extend(h3.cable_items(c))
    node_od = {}
    seg_od = {}
    for (hn, i), it in items.items():
        f = R.info[i]
        if "seg" not in f or "corner" in f or "panel" in f:
            continue
        od = h3.bundle_od(it)
        node_od[(hn, i)] = od
        if h3.standoff(_hn(f), hn):
            continue
        d = seg_od.setdefault(h3.lane_key(_hn(f)), {})
        d[hn] = max(d.get(hn, 0), od)
    layer = {}
    for seg, d in seg_od.items():
        off = 0.0
        for h in sorted(d, key=lambda h: (h3.OFF.get(h, 0), h)):
            layer[(seg, h)] = off
            off += d[h] + 0.4
    hits = {}
    for (hn, i), od in node_od.items():
        f = R.info[i]
        so = h3.standoff(_hn(f), hn)
        lay = 0.0 if so else layer[(h3.lane_key(_hn(f)), hn)]
        gap = h3.lane_gap(_hn(f))
        rr = f["r"] + gap + lay + od / 2
        if lay == 0 and od / 2 + gap <= RB and not so:
            continue                             # within the lane radius the lanes were cleared for
        p = (f["c"] + (np.array(so) if so else f["u"]) * rr)[None]
        d, _ = R.W.kd.query(p)
        td = R.W.tube_dist(p) - R.W.R[None]
        td[0, f["seg"]] = 99
        if (d[0] < od / 2 + LAYER_CLEAR or td.min() < od / 2 - TUBE_TOL or R.W.in_driver(p)[0]
                or R.W.hot_dist(p)[0] < od / 2 + HOT_CLEAR):
            hits.setdefault((hn, f["seg"]), i)
    bad = set()
    for seg in {s for _, s in hits}:
        hs = [h for h, s2 in hits if s2 == seg]
        bad.add((max(hs, key=lambda h: h3.OFF.get(h, 0)), seg))
    return hits, bad


def write(R, out, fails, hits):
    used = sorted({i for v in out.values() for i in v.get("path", [])} | {R.anchor[k] for k in HUBS})
    nodes = {}
    for i in used:
        f = R.info[i]
        d = {"p": np.round(R.nodes[i], 2).tolist()}
        if "seg" in f:
            d.update(tube=f["tube"], seg=f["seg"], c=np.round(f["c"], 2).tolist(), u=np.round(f["u"], 4).tolist(),
                     ax=np.round(f["ax"], 4).tolist(), r=f["r"])
            if f.get("panel"):
                d["panel"] = True
        else:
            d.update({kk: vv for kk, vv in f.items()})
        nodes[str(i)] = d
    kinds = {}
    for v in out.values():
        for u, w in zip(v.get("path", []), v.get("path", [])[1:]):
            kinds["%d-%d" % (min(u, w), max(u, w))] = R.kind.get((min(u, w), max(u, w)), "corner")
    src = ("cad/mesh/DI-MORA_P2_exact.glb" if GLB == GLB_DEFAULT else
           "the 2026 whole-car assembly %s (not published)" % os.path.basename(GLB))
    json.dump({"source": "harness/tools/route3d.py: chassis_tubes.json lanes, obstacles from " + src,
               "frame": "STEP frame, mm: +X = vehicle left (centreline X = 381), -Y = forward, +Z = up",
               "params": {"RB": RB, "CLEAR": CLEAR, "SPACING": SPACING, "SHARE": SHARE, "GROMMET": GROMMET,
                          "G_IN": G_IN, "G_OUT": G_OUT, "DRIVER": DRIVER, "KEEPOUT": KEEPOUT},
               "grommet": [int(R.g[0]), int(R.g[1])],
               "hubs": {k: int(R.anchor[k]) for k in sorted(HUBS)},
               "nodes": nodes, "edge_kind": kinds, "cables": dict(sorted(out.items()))},
              open(OUT, "w"), indent=None, separators=(",", ":"))
    # the car's parts near the harness, for harness3d.py's cable-tie check (DIMORA_OBSTACLES); not committed
    S = []
    for v in out.values():
        for a, b in zip(v["pts"], v["pts"][1:]):
            a, b = np.array(a), np.array(b)
            S.extend(a + (b - a) * t for t in np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 20) + 1)))
    s0, s1 = R.W.susp                    # not the suspension: harness3d checks the ties against that itself
    near = sorted({j for L in R.W.kd.query_ball_point(np.array(S), 80.0) for j in L if not s0 <= j < s1})
    side = os.path.join(os.environ.get("TMPDIR", "/tmp"), "di-mora-p2-near-obstacles.npz")
    np.savez_compressed(side, P=R.W.P[near], H=R.W.H)
    print("parts near the harness (for the tie check): %d points -> %s" % (len(near), side))
    tot = sum(v["length_mm"] for v in out.values()) / 1000
    nd = sum(v["mode"] == "direct" for v in out.values())
    nc = sum(v["mode"] == "corner" for v in out.values())
    print("routed %d cables (%d direct, %d corner), total %.1f m; failed: %s" % (len(out), nd, nc, tot, fails or "none"))
    through = [k for k, v in out.items() if R.g[0] in v.get("path", ())]
    print("through the grommet: %d cables" % len(through))
    print("layered bundles still touching a part: %d (harness, tube) places" % len(hits))


if __name__ == "__main__":
    main()
