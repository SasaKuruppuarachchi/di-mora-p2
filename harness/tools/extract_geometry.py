#!/usr/bin/env python3
"""Extract the harness-relevant geometry of DI-MORA P2 from the recovered CAD.

Inputs (from the CAD recovery, not in this repo):
  eval.json      per-body bounding boxes of the exact STEP (cad/step), mm, STEP frame
  chassis STL    cached SolidWorks tessellation of the whole car (first N triangles = 'chassis 5.8')

Output: harness/geometry/car_geometry.json with
  components: bbox (min/max/centre) of every electrical component in the STEP frame
  frame_top / frame_side: chassis occupancy grids (5 mm cells, run-length encoded) for plotting

STEP frame: X lateral (+X = vehicle LEFT, centreline X = 381), Y longitudinal (-Y = forward,
front bulkhead at Y = -3116), Z up (bottom of the floor tubes at Z = 711).
STL frame of the cached mesh: (x, y, z)_stl = (X, Z, -Y)_step.

Usage: python3 -I extract_geometry.py <eval.json> <Chassis_ColumnMount.stl> <out.json>
"""
import json
import struct
import sys

WANTED = {  # CAD body name prefix -> component key
    "Battery box-1": "battery_box", "rectifier-1": "rectifier", "FuseBoc-1": "fuse_box",
    "MCB-1": "mcb_enclosure", "ETCB-1": "etc_box", "Haltech Elite 1500-1": "ecu",
    "HaltechIgnighter-1": "igniter", "HaltechWB-1": "wideband_controller",
    "GearController-1": "gear_controller", "Outer-1": "dash", "Wheel quick connector-5": "steering_quick_release",
    "Final Pedal Box Assembly-1": "pedal_box", "IgnitionCoils-1": "ignition_coil_1",
    "IgnitionCoils-1 (2)": "ignition_coil_2", "AlternatorWire-1": "alternator_wire",
    "5.16 intake part-1": "intake", "EngineAssembly-1 (3)": "engine_block", "Drivetrain assembly-1": "drivetrain",
    "OuterCasing-1": "gear_actuator", "Seat-new-1": "seat", "Cable^Cable_1_E-Stop_Assembled-1": "dash_estop",
    "housing clutch cover side-1": "drysump_pump",
}
CHASSIS_TRIS = 52727  # 'chassis 5.8-1' triangles at the start of the merged STL (instances.csv)
CELL = 5.0


def bbox_union(a, b):
    return [min(x, y) for x, y in zip(a[0], b[0])], [max(x, y) for x, y in zip(a[1], b[1])]


def rle(grid):
    out = []
    for row in grid:
        runs, cur, n = [], row[0], 0
        for v in row:
            if v == cur:
                n += 1
            else:
                runs.append(n)
                cur, n = v, 1
        runs.append(n)
        out.append([row[0]] + runs)
    return out


def main(eval_path, stl_path, out_path):
    d = json.load(open(eval_path))
    comps = {}
    for b in d["bodies"]:
        if "bbox" not in b:
            continue
        name = b["name"]
        key = None
        for pre, k in WANTED.items():
            if name == pre or name.startswith(pre + "__") or (pre == "Seat-new-1" and name.startswith("Seat-new-1")):
                key = k
        if key is None:
            continue
        bb = (b["bbox"]["min"], b["bbox"]["max"])
        comps[key] = bbox_union(comps[key], bb) if key in comps else bb
    comp_out = {}
    for k, (mn, mx) in sorted(comps.items()):
        comp_out[k] = {"min": [round(v) for v in mn], "max": [round(v) for v in mx],
                       "centre": [round((a + b) / 2) for a, b in zip(mn, mx)], "src": "CAD eval.json bbox"}
    # chassis occupancy grids
    pts = []
    with open(stl_path, "rb") as f:
        f.seek(84)
        for _ in range(CHASSIS_TRIS):
            t = struct.unpack("<12fH", f.read(50))
            v = [(t[i], -t[i + 2], t[i + 1]) for i in (3, 6, 9)]  # STEP frame
            for a, b in ((v[0], v[1]), (v[1], v[2]), (v[2], v[0])):  # sample the edges every ~CELL mm
                n = max(1, int(max(abs(a[k] - b[k]) for k in range(3)) / CELL))
                for j in range(n + 1):
                    f_ = j / n
                    pts.append(tuple(a[k] + f_ * (b[k] - a[k]) for k in range(3)))
    xmin, ymin, zmin = (min(p[i] for p in pts) for i in range(3))
    xmax, ymax, zmax = (max(p[i] for p in pts) for i in range(3))

    def grid(ia, ib, amin, amax, bmin, bmax):
        na, nb = int((amax - amin) / CELL) + 1, int((bmax - bmin) / CELL) + 1
        g = [[0] * na for _ in range(nb)]
        for p in pts:
            g[int((p[ib] - bmin) / CELL)][int((p[ia] - amin) / CELL)] = 1
        return {"origin": [round(amin, 1), round(bmin, 1)], "cell_mm": CELL, "rows": nb, "cols": na, "rle": rle(g)}

    out = {
        "frame": "STEP frame, mm: +X = vehicle left (centreline X=381), -Y = forward, +Z = up",
        "sources": {"bbox": "cad_recovery/step_out/eval.json (exact STEP)", "frame_grid": "cad_recovery/mesh/Chassis_ColumnMount.stl, first %d triangles (chassis 5.8)" % CHASSIS_TRIS},
        "chassis_bbox": {"min": [round(xmin), round(ymin), round(zmin)], "max": [round(xmax), round(ymax), round(zmax)]},
        "components": comp_out,
        "frame_top": grid(0, 1, xmin, xmax, ymin, ymax),    # cols along X, rows along Y
        "frame_side": grid(1, 2, ymin, ymax, zmin, zmax),   # cols along Y, rows along Z
    }
    json.dump(out, open(out_path, "w"), separators=(",", ":"))
    print("components:", len(comp_out), "chassis bbox:", out["chassis_bbox"])


if __name__ == "__main__":
    main(*sys.argv[1:4])
