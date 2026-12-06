#!/usr/bin/env python3
"""Route every cable of the DI-MORA P2 harness along the chassis tubes, in 3D.

The 2018 frame (harness/geometry/chassis_tubes.json, tube centrelines from the exact STEP) is
turned into a routing graph: each tube section carries one "lane", a line on the tube surface on
the side that is clear (towards the inside of the frame, away from the floor and side panels, the
driver and every other part), sampled about every 40 mm. Lanes of tubes that meet are joined by
short jog edges. Cable ends ("anchors": connector lead points, splices and tees) drop onto the
nearest clear lane points. Each cable is then routed with Dijkstra, largest first, with edges that
already carry cables made cheaper so that cables bundle into looms.

Kept out of:
  * the driver: the seat shell's convex hull (the driver sits in it), plus boxes for the legs,
    the feet and the shoulders (DRIVER boxes below);
  * every other part of the car (surface samples of every non-frame mesh of
    cad/mesh/DI-MORA_P2_exact.glb, CLEAR mm of clearance plus the nominal bundle radius);
  * the frame itself (no edge may cut through a tube);
  * the firewall: no edge crosses the main-hoop plane inside the frame, except the one grommet.

Cables between two engine-mounted points (the engine sub-harness, tied to the engine) and the
wheel-corner leads (along the wishbones) run straight; they are outside the frame lanes.

Writes harness/geometry/routes3d.json: the lanes (graph nodes on tubes, with tube axis point and
side), and per cable the node path, its polyline and its 3D length. harness3d.py builds the
SolidCraft model from it and model.py takes the cut lengths from it.

Needs numpy, scipy and trimesh (the output is committed, so the rest of the tools do not).
Usage: python3 -I harness/tools/route3d.py
"""
import heapq
import json
import math
import os
import sys

import numpy as np
import trimesh
from scipy.spatial import Delaunay, cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import defs                                   # noqa: E402
from geometry import LOC, NODES               # noqa: E402
import harness3d as h3                        # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
TUBES = os.path.join(REPO, "harness", "geometry", "chassis_tubes.json")
GLB = os.path.join(REPO, "cad", "mesh", "DI-MORA_P2_exact.glb")
OUT = os.path.join(REPO, "harness", "geometry", "routes3d.json")

RB = 6.0                 # nominal bundle radius for the lanes, mm
CLEAR = 4.0              # clearance to other parts, mm
FLOOR_Z = 760.0          # tubes wholly below this are floor tubes (panel underneath)
TUBE_TOL = 0.5           # a lane-to-lane jog may graze a tube by this much (mm)
SPACING = 40.0           # lane sample spacing, mm
JOG = 110.0              # longest jog between lanes of two tubes, mm
DROP = 350.0             # longest drop from an anchor onto a lane, mm
K_DROP = 8
SHARE = 0.55             # cost factor of an edge that already carries cables (bundling)
HOOP_Y = -1523.5         # main-hoop / firewall plane
FW_PANEL = (-1512.0, -1509.0)       # the 1 mm panel at Y -1511..-1510, with 1 mm either side
FW_BOX = ((40, 722), (690, 1260))          # X, Z extent of the hoop opening the firewall closes
GROMMET = (381.0, 770.0)                   # X, Z of the one pass-through (just above tube 22, top Z 737)
G_IN, G_OUT = -1580.0, -1450.0             # straight lead either side of the grommet, square to the firewall
DRIVER = [  # boxes (min, max): legs, feet, shoulders; the seat hull is added from the mesh
    ((232, -2700, 822), (530, -1960, 1090)),
    ((250, -3010, 800), (512, -2700, 1010)),
    ((205, -1760, 1000), (557, -1560, 1760)),
]
ENGINE = {"ENG", "ENG_TOP", "INJ1", "INJ2", "CRANK", "CAM", "CLT", "IAT", "MAP", "OILT", "OILP", "STARTER",
          "ENG_GND", "GPOS", "NSW", "COIL1", "COIL2", "STATOR", "TB", "GA", "DRYSUMP", "LAMBDA"}
CORNER = ("U", "WS", "IR", "TT")
HUBS = {"EB", "RF_L", "DASH_T", "FWX", "XFL", "XFR", "XRL", "XRR"}   # splices, tees, inline joints: on the harness itself
EXEMPT = {"TERM0": 80, "IGN": 70, "APPS": 160, "BSE": 160, "BOTS": 160, "BLSW": 160, "SWQR": 120, "DASH": 80, "ESTOP": 80}


def corner(k):
    return k.startswith(CORNER) and k[-2:] in ("FL", "FR", "RL", "RR") and not k.startswith("X")


# ---------------------------------------------------------------------------- obstacles
CACHE = os.path.join(os.environ.get("TMPDIR", "/tmp"), "di-mora-p2-obstacles.npz")


def load_obstacles():
    """Surface samples (2 mm grid) of every non-frame mesh, and the seat's convex hull."""
    if os.path.exists(CACHE) and os.path.getmtime(CACHE) > os.path.getmtime(GLB):
        z = np.load(CACHE)
        P, seat = z["P"], z["seat"]
    else:
        scene = trimesh.load(GLB)
        # glb -> STEP frame (mm, Z up)
        T = np.diag([1000.0, 1000.0, 1000.0, 1]) @ trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0])
        pts, seat = [], []
        for node in scene.graph.nodes_geometry:
            if node.startswith("chassis 5.8"):
                continue
            M, g = scene.graph[node]
            m = scene.geometry[g].copy()
            if np.abs(m.vertices).max() > 2000:        # KHR_mesh_quantization: normalized int16 positions
                m.vertices = m.vertices / 32767.0
            m.apply_transform(T @ M)
            n = int(min(300000, max(50, m.area / 2.0)))
            p, _ = trimesh.sample.sample_surface_even(m, n, seed=1)
            pts.append(np.vstack([p, m.vertices]))
            if node.startswith("Seat-new"):
                seat.append(m.vertices)
        P = np.vstack(pts)
        P = np.unique(np.round(P / 2.0), axis=0) * 2.0
        seat = np.vstack(seat)
        np.savez_compressed(CACHE, P=P, seat=seat)
    return cKDTree(P), Delaunay(seat), P


class World:
    def __init__(self):
        self.kd, self.seat, self.P = load_obstacles()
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
        for lo, hi in DRIVER:
            ins |= np.all((p >= lo) & (p <= hi), axis=1)
        return ins

    def clear(self, a, b, rb=RB, exempt_a=0.0, exempt_b=0.0, tubes=True):
        """Is the straight run a -> b clear of parts, driver and tubes (bundle radius rb)?
        The first exempt_a / last exempt_b mm are not checked against parts and driver (the run
        ends on a part there); the tubes are checked all the way but the last 10 mm."""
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
        keep = (s * L >= exempt_a - 1e-9) & ((1 - s) * L >= exempt_b - 1e-9)
        if not keep.any():
            return True
        p = p_all[keep]
        d, _ = self.kd.query(p)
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
    (x0, z0), (x1, z1) = FW_BOX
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
        best = None
        for k in range(24):
            th = 2 * math.pi * k / 24
            u = math.cos(th) * e1 + math.sin(th) * e2
            if max(a[2], b[2]) < FLOOR_Z and u[2] < -0.35:
                continue                      # under a floor tube: outside the car, on the floor panel
            p = a[None] + s[inner, None] * (b - a)[None] + (r + RB) * u[None]
            d, _ = W.kd.query(p)
            hits = int((d < RB + CLEAR).sum()) + 3 * int(W.in_driver(p).sum())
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
            if best is None or score < best[0]:
                best = (score, u, hits)
        _, u, hits = best
        n = max(2, int(math.ceil(L / SPACING)) + 1)
        ids = []
        for t in np.linspace(0, 1, n):
            c = a + t * (b - a)
            ids.append(len(nodes))
            nodes.append(c + (r + RB) * u)
            info.append({"seg": si, "tube": tid, "c": c, "u": u, "ax": ax, "r": r, "blocked": hits > 0})
        for i, j in zip(ids, ids[1:]):
            if W.clear(nodes[i], nodes[j]) and not crosses_firewall(nodes[i], nodes[j]):
                edges[(i, j)] = ("tube", np.linalg.norm(nodes[i] - nodes[j]))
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
    for i, j in kd.query_pairs(JOG):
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

    def drops(self, i, p, exempt=0.0, radius=DROP, k=K_DROP, factor=1.6, allow_fw=False):
        d, idx = self.kd.query(p, k=60, distance_upper_bound=radius)
        n = 0
        for dd, j in zip(d, idx):
            if not np.isfinite(dd) or j == i or j >= len(self.nodes):
                continue
            q = self.nodes[j]
            if not allow_fw and crosses_firewall(p, q):
                continue
            if not self.W.clear(p, q, exempt_a=exempt):
                continue
            self.link(i, j, "drop", factor * dd + 25)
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
            side = fw_side(want[1])
            outb = math.copysign(1, want[0] - 381.0)
            ok = [i for i in np.argsort(np.linalg.norm(P - want, axis=1))[:120]
                  if self.adj.get(lane[i]) and fw_side(P[i][1]) == side
                  and (not k.startswith("X") or self.info[lane[i]]["u"][0] * outb > 0.0)]   # corners: outboard
            j = lane[ok[0]]
            self.anchor[k] = j
            print("hub %-7s -> lane node %d %s (%.0f mm from nominal)" % (
                k, j, np.round(self.nodes[j]).tolist(), np.linalg.norm(self.nodes[j] - want)))

    def component(self, s):
        seen, st = {s}, [s]
        while st:
            u = st.pop()
            for v in self.adj.get(u, ()):
                if v not in seen:
                    seen.add(v)
                    st.append(v)
        return seen

    def anchor_of(self, key):
        if key in self.anchor:
            return self.anchor[key]
        p = anchor_point(key)
        i = self.new_node(p, {"anchor": key})
        ex = EXEMPT.get(key, 150 if key in ENGINE else 30)    # engine points: the sub-harness is tied to the engine
        n = self.drops(i, p, exempt=ex)
        if n == 0:
            n = self.drops(i, p, exempt=ex + 60, radius=2 * DROP, factor=2.5)
        if n == 0:
            print("  WARNING: anchor %s %s has no clear drop" % (key, np.round(p).tolist()))
        self.anchor[key] = i
        return i

    def cost(self, k):
        c = self.base[k]
        return c * SHARE if self.load.get(k) else c

    def dijkstra(self, s, t):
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
                k = (min(u, v), max(u, v))
                nd = d + self.cost(k)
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


def direct(a, b):
    return (a in ENGINE and b in ENGINE) or corner(a) or corner(b)


def main():
    R = Router()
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
    for _, _, hn, k, a, b in jobs:
        if direct(a, b):
            pa = R.nodes[R.anchor[a]] if a in HUBS else anchor_point(a)
            pb = R.nodes[R.anchor[b]] if b in HUBS else anchor_point(b)
            out["%s/%s" % (hn, k)] = {"from": a, "to": b, "mode": "direct",
                                      "pts": [np.round(pa, 1).tolist(), np.round(pb, 1).tolist()],
                                      "length_mm": round(float(np.linalg.norm(pb - pa)), 1)}
            continue
        s, t = R.anchor_of(a), R.anchor_of(b)
        path = R.dijkstra(s, t)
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
    used = sorted({i for v in out.values() for i in v.get("path", [])} | {R.anchor[k] for k in HUBS})
    nodes = {}
    for i in used:
        f = R.info[i]
        d = {"p": np.round(R.nodes[i], 2).tolist()}
        if "seg" in f:
            d.update(tube=f["tube"], seg=f["seg"], c=np.round(f["c"], 2).tolist(), u=np.round(f["u"], 4).tolist(),
                     ax=np.round(f["ax"], 4).tolist(), r=f["r"])
        else:
            d.update({kk: vv for kk, vv in f.items()})
        nodes[str(i)] = d
    kinds = {}
    for v in out.values():
        for u, w in zip(v.get("path", []), v.get("path", [])[1:]):
            kinds["%d-%d" % (min(u, w), max(u, w))] = R.kind[(min(u, w), max(u, w))]
    json.dump({"source": "harness/tools/route3d.py: chassis_tubes.json lanes, obstacles from cad/mesh/DI-MORA_P2_exact.glb",
               "frame": "STEP frame, mm: +X = vehicle left (centreline X = 381), -Y = forward, +Z = up",
               "params": {"RB": RB, "CLEAR": CLEAR, "SPACING": SPACING, "SHARE": SHARE, "GROMMET": GROMMET,
                          "G_IN": G_IN, "G_OUT": G_OUT, "DRIVER": DRIVER},
               "grommet": [int(R.g[0]), int(R.g[1])],
               "hubs": {k: int(R.anchor[k]) for k in sorted(HUBS)},
               "nodes": nodes, "edge_kind": kinds, "cables": dict(sorted(out.items()))},
              open(OUT, "w"), indent=None, separators=(",", ":"))
    tot = sum(v["length_mm"] for v in out.values()) / 1000
    nd = sum(v["mode"] == "direct" for v in out.values())
    print("routed %d cables (%d direct), total %.1f m; failed: %s" % (len(out), nd, tot, fails or "none"))
    through = [k for k, v in out.items() if R.g[0] in v.get("path", ())]
    print("through the grommet: %d cables" % len(through))


if __name__ == "__main__":
    main()
