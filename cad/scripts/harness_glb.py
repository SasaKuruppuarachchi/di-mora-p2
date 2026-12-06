#!/usr/bin/env python3
"""Light-weight GLB of the 3D harness model, and the car GLB with the harness added.

Reads the SolidCraft batch files cad/harness/batch/*.json (written by harness/tools/harness3d.py)
and rebuilds the same solids as coarse meshes: pipes swept along their lines and arcs (12-sided),
breakout spheres, connector boxes, cable-tie rings,
the firewall panel with its one pass-through and the grommet. SolidCraft's own GLB export of the
harness is about 32 MB because it tessellates finely; this one is a few hundred kB.

Writes, in the frame of cad/mesh/DI-MORA_P2_exact.glb (metres, Y up: the root node turns the STEP
frame -90 deg about X and scales mm to m, as SolidCraft's exports do):
  cad/mesh/DI-MORA_P2_harness.glb               harness and firewall only
  cad/mesh/DI-MORA_P2_exact_with_harness.glb    the exact car GLB with the harness appended

Needs numpy, trimesh, shapely and mapbox-earcut (pip install trimesh shapely mapbox-earcut).
Usage: python3 -I cad/scripts/harness_glb.py
"""
import glob
import json
import math
import os
import struct

import numpy as np
import trimesh
from shapely.geometry import Point, Polygon

CAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BATCH = os.path.join(CAD, "harness", "batch")
CAR = os.path.join(CAD, "mesh", "DI-MORA_P2_exact.glb")
OUT = os.path.join(CAD, "mesh", "DI-MORA_P2_harness.glb")
OUT_CAR = os.path.join(CAD, "mesh", "DI-MORA_P2_exact_with_harness.glb")
SECTIONS = 12


def rgba(hexcol):
    return [int(hexcol[i:i + 2], 16) for i in (1, 3, 5)] + [255]


def build():
    groups = {}            # name -> (colour, [meshes])
    ties = []
    for f in sorted(glob.glob(os.path.join(BATCH, "*.json"))):
        cmds = json.load(open(f))["commands"]
        comp = next(c["params"]["name"] for c in cmds if c["command"] == "component.create")
        col = next((c["params"]["color"] for c in cmds if c["command"] == "appearance.assign"
                    and c["params"].get("components")), "#808080")
        conn_col = next((c["params"]["color"] for c in cmds if c["command"] == "appearance.assign"
                         and c["params"].get("bodies") and len(c["params"]["bodies"]) > 2), "#2b2b2b")
        ents, body, conn, named = [], [], [], {}
        for c in cmds:
            p = c["params"] if isinstance(c.get("params"), dict) else {}
            if c["command"] == "sketch.create":
                ents = []                                    # wire ids w1, w2... count per sketch
            elif c["command"] == "sketch.line3d":
                ents.append(("line", p["points"]))
            elif c["command"] == "sketch.arc3d":
                ents.append(("arc", (p["start"], p["through"], p["end"])))
            elif c["command"] == "solid.pipe":
                pts = []
                for w in p["path"]:
                    kind, g = ents[int(w[1:]) - 1]
                    seg = [np.array(x, float) for x in g] if kind == "line" else arc_points(*g)
                    pts.extend(seg if not pts else seg[1:])
                body.append(tube(np.array(pts), p["diameter"] / 2))
            elif c["command"] == "solid.sphere":
                body.append(trimesh.creation.icosphere(subdivisions=1, radius=p["radius"]).apply_translation(p["center"]))
            elif c["command"] == "solid.box":
                conn.append(trimesh.creation.box(extents=[p["length"], p["width"], p["height"]]).apply_translation(p["center"]))
            elif c["command"] == "solid.torus":                   # cable tie, placed by the solid.move after it
                named[p["body_name"]] = trimesh.creation.torus(p["major"], p["minor"], major_sections=24, minor_sections=6)
            elif c["command"] == "solid.move" and p["bodies"][0] in named:
                T = np.vstack([np.array(p["matrix"], float), [0, 0, 0, 1]])
                ties.append(named.pop(p["bodies"][0]).apply_transform(T))
        if comp == "Firewall":
            body, conn = firewall(cmds)
            col, conn_col = "#b8bcc2", "#111111"
        if body:
            groups[comp] = (col, body)
        if conn:
            groups[comp + " connectors"] = (conn_col, conn)
    if ties:
        groups["Cable ties"] = ("#1a1a1a", ties)
    root = trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]) @ np.diag([1e-3, 1e-3, 1e-3, 1])
    scene = trimesh.Scene()
    for name, (col, meshes) in groups.items():
        m = trimesh.util.concatenate(meshes)
        m.apply_transform(root)
        m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
            name=name, baseColorFactor=rgba(col), metallicFactor=0.0, roughnessFactor=0.7))
        scene.add_geometry(m, node_name=name, geom_name=name)
    return trimesh.exchange.gltf.export_glb(scene)


def arc_points(a, m, b, step_deg=15):
    """Points along the circular arc from a through m to b."""
    a, m, b = (np.array(x, float) for x in (a, m, b))
    u, v = a - m, b - m
    w = np.cross(u, v)
    c = m + (np.cross(w, u) * v.dot(v) + np.cross(v, w) * u.dot(u)) / (2 * w.dot(w))
    e1 = (a - c) / np.linalg.norm(a - c)
    e2 = np.cross(w / np.linalg.norm(w), e1)
    r = np.linalg.norm(a - c)
    ang = lambda q: math.atan2((q - c).dot(e2), (q - c).dot(e1))
    tb, tm = ang(b), ang(m)
    if not (0 <= tm <= tb if tb >= 0 else tb <= tm <= 0):
        tb += -2 * math.pi if tb > 0 else 2 * math.pi
    n = max(2, int(abs(math.degrees(tb)) / step_deg) + 1)
    return [c + r * (math.cos(t) * e1 + math.sin(t) * e2) for t in np.linspace(0, tb, n)]


def tube(pts, r):
    """A round tube along a polyline (straight lines and sampled arcs)."""
    keep = [pts[0]] + [q for p_, q in zip(pts, pts[1:]) if np.linalg.norm(q - p_) > 1e-6]
    pts = np.array(keep)
    if len(pts) == 2:
        return trimesh.creation.cylinder(radius=r, segment=pts, sections=SECTIONS)
    return trimesh.creation.sweep_polygon(Point(0, 0).buffer(r, SECTIONS // 4), pts)


def firewall(cmds):
    """Panel (outline minus the pass-through) and grommet ring, from the firewall batch."""
    sk = next(c["params"] for c in cmds if c["command"] == "sketch.create")
    y0 = sk["plane"]["origin"][1]
    pts = next(c["params"]["points"] for c in cmds if c["command"] == "sketch.line")[:-1]
    ext = next(c["params"] for c in cmds if c["command"] == "solid.extrude")
    cyl = [c["params"] for c in cmds if c["command"] == "solid.cylinder"]
    hole, ring, bore = cyl
    cx, cz = hole["base"][0], hole["base"][2]
    t = ext["distance"]
    panel = Polygon(pts).difference(Point(cx, cz).buffer(hole["diameter"] / 2, 32))
    grom = Point(cx, cz).buffer(ring["diameter"] / 2, 32).difference(Point(cx, cz).buffer(bore["diameter"] / 2, 32))

    def place(poly, depth, y_start):
        m = trimesh.creation.extrude_polygon(poly, depth)            # in XY, extruded along +Z
        # sketch (x, y) -> world (X, Z); extrusion -> world +Y from y_start
        T = np.array([[1, 0, 0, 0], [0, 0, 1, y_start], [0, 1, 0, 0], [0, 0, 0, 1]], float)
        m.apply_transform(T)
        m.fix_normals()
        return m
    return [place(panel, t, y0)], [place(grom, ring["height"], ring["base"][1])]


def read_glb(b):
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    off = 20 + n
    ln = struct.unpack("<I", b[off:off + 4])[0]
    return j, b[off + 8:off + 8 + ln]


def merge(car, extra):
    """Append every node and mesh of GLB `extra` to the scene of GLB `car` (one buffer each)."""
    a, abin = read_glb(car)
    b, bbin = read_glb(extra)
    pad = (-len(abin)) % 4
    base = len(abin) + pad
    nbv, nacc, nmat, nmesh, nnode = (len(a.get(k, [])) for k in ("bufferViews", "accessors", "materials", "meshes", "nodes"))
    for bv in b["bufferViews"]:
        a["bufferViews"].append(dict(bv, buffer=0, byteOffset=bv.get("byteOffset", 0) + base))
    for acc in b["accessors"]:
        a["accessors"].append(dict(acc, bufferView=acc["bufferView"] + nbv))
    a.setdefault("materials", []).extend(b.get("materials", []))
    for m in b["meshes"]:
        for p in m["primitives"]:
            p["attributes"] = {k: v + nacc for k, v in p["attributes"].items()}
            if "indices" in p:
                p["indices"] += nacc
            if "material" in p:
                p["material"] += nmat
        a["meshes"].append(m)
    for nd in b["nodes"]:
        nd = dict(nd)
        if "mesh" in nd:
            nd["mesh"] += nmesh
        if "children" in nd:
            nd["children"] = [c + nnode for c in nd["children"]]
        a["nodes"].append(nd)
    a["nodes"].append({"name": "wiring harness (2026 model)",
                       "children": [r + nnode for r in b["scenes"][b.get("scene", 0)]["nodes"]]})
    a["scenes"][a.get("scene", 0)]["nodes"].append(len(a["nodes"]) - 1)
    binary = abin + b"\0" * pad + bbin
    binary += b"\0" * ((-len(binary)) % 4)
    a["buffers"] = [{"byteLength": len(binary)}]
    js = json.dumps(a, separators=(",", ":")).encode()
    js += b" " * ((-len(js)) % 4)
    return (struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binary)) +
            struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binary), 0x004E4942) + binary)


def main():
    glb = build()
    open(OUT, "wb").write(glb)
    open(OUT_CAR, "wb").write(merge(open(CAR, "rb").read(), glb))
    print("%s %d kB, %s %d kB" % (os.path.relpath(OUT, CAD), len(glb) // 1024, os.path.relpath(OUT_CAR, CAD),
                                  os.path.getsize(OUT_CAR) // 1024))


if __name__ == "__main__":
    main()
