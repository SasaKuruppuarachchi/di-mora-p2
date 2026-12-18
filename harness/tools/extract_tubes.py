#!/usr/bin/env python3
"""Frame-tube centrelines of DI-MORA P2 from the exact STEP, for routing the harness along the tubes.

Reads the car STEP (DI-MORA_P2_Chassis_ColumnMount.step; not in the repository, the car CAD is kept
private) and, for every
solid of the space frame ('chassis 5.8'), takes its outer cylindrical faces (straight tube
sections) and toroidal faces (bends) and writes their centrelines as polylines:

  harness/geometry/chassis_tubes.json   {"tubes": [{"id", "body", "r", "pts": [[x, y, z], ...]}]}

STEP frame, mm: +X = vehicle left (centreline X = 381), -Y = forward, +Z = up.
Needs build123d (OpenCASCADE). The output is committed, so the router does not need it.
Usage: python3 -I harness/tools/extract_tubes.py <car.step>
"""
import json
import math
import os
import sys

from build123d import import_step
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Torus

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "geometry", "chassis_tubes.json")


def walk(node, path=()):
    for k in getattr(node, "children", None) or []:
        yield k, path + (k.label or "",)
        yield from walk(k, path + (k.label or "",))


def v(p):
    return [p.X(), p.Y(), p.Z()]


def main(step):
    car = import_step(step)
    tubes = []
    n = 0
    for shape, path in walk(car):
        if type(shape).__name__ != "Solid" or not any(p.startswith("chassis 5.8") for p in path):
            continue
        n += 1
        faces = []
        for f in shape.faces():
            s = BRepAdaptor_Surface(f.wrapped)
            if s.GetType() == GeomAbs_Cylinder:
                c = s.Cylinder()
                faces.append(("cyl", c.Radius(), c, f))
            elif s.GetType() == GeomAbs_Torus:
                t = s.Torus()
                faces.append(("tor", t.MinorRadius(), t, f))
        if not faces:
            continue
        r_out = max(x[1] for x in faces)
        for kind, r, g, f in faces:
            if r < r_out - 0.5:
                continue                     # inner wall of the tube
            verts = [[p.X, p.Y, p.Z] for p in (vv.center() for vv in f.vertices())]
            if kind == "cyl":
                ax = g.Axis()
                o, d = v(ax.Location()), [ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()]
                # extent along the axis from the face's vertices and a bounding-box sample
                bb = f.bounding_box()
                cand = verts + [[bb.min.X, bb.min.Y, bb.min.Z], [bb.max.X, bb.max.Y, bb.max.Z]]
                ts = [sum((p[i] - o[i]) * d[i] for i in range(3)) for p in cand]
                t0, t1 = min(ts), max(ts)
                if t1 - t0 < 5:
                    continue
                pts = [[o[i] + d[i] * t for i in range(3)] for t in (t0, t1)]
            else:
                ax = g.Axis()
                cen = v(ax.Location())
                zd = [ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()]
                R = g.MajorRadius()
                # sample the face, project the samples onto the torus spine circle
                us = []
                srf = BRepAdaptor_Surface(f.wrapped)
                u0, u1 = srf.FirstUParameter(), srf.LastUParameter()
                k = max(2, int(abs(u1 - u0) * R / 40) + 1)
                pts = []
                for i in range(k + 1):
                    u = u0 + (u1 - u0) * i / k
                    p = srf.Value(u, (srf.FirstVParameter() + srf.LastVParameter()) / 2)
                    q = [p.X() - cen[0], p.Y() - cen[1], p.Z() - cen[2]]
                    h = sum(q[j] * zd[j] for j in range(3))
                    q = [q[j] - h * zd[j] for j in range(3)]
                    nq = math.sqrt(sum(x * x for x in q)) or 1
                    pts.append([cen[j] + q[j] / nq * R for j in range(3)])
            tubes.append({"body": path[-1] if path else "", "r": round(r, 2),
                          "pts": [[round(x, 1) for x in p] for p in pts]})
    for i, t in enumerate(tubes):
        t["id"] = i
    json.dump({"source": "cad/step DI-MORA_P2_Chassis_ColumnMount (exact STEP), 'chassis 5.8' solids",
               "frame": "STEP frame, mm: +X = vehicle left (centreline X = 381), -Y = forward, +Z = up",
               "tubes": tubes}, open(OUT, "w"), indent=0)
    print("chassis solids %d, tube sections %d -> %s" % (n, len(tubes), OUT))


if __name__ == "__main__":
    main(sys.argv[1])
