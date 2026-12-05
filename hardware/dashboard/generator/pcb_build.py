"""Build the dashboard PCB from the schematic netlist (2026 reconstruction).

Runs with KiCad 9's pcbnew Python (e.g. inside the kicad/kicad:9.0 docker image).
usage: python3 pcb_build.py <project_dir> dashboard <stage>
  place : create dashboard.kicad_pcb from exports/dashboard.net: outline, holes, placement, net classes
  dsn   : export dashboard.dsn for Freerouting
  ses   : import dashboard.ses, add the GND pours on both layers, fill, save

Coordinates in this file are PANEL coordinates (u, v) in mm, derived from the 2018 dash CAD
(Dash.SLDASM, see panel_geometry.py and ../README.md#pcb-outline):
  u = across the panel, positive to the driver's right, 0 = the panel's centre crease
  v = up the panel face (in the panel's mean plane), larger = higher
Board coordinates: x = OX + (u - U0), y = OY + (V0 - v).
"""
import json
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout import (OUTLINE, HOLES, FIXED, REGIONS, LED_ROW, LED_CAPS, TEXTS, NETCLASSES)  # noqa: E402

FPROOT = os.environ.get("KICAD_FOOTPRINT_DIR", "/usr/share/kicad/footprints")
OX, OY = 100.0, 100.0
U0 = min(p[0] for p in OUTLINE)
V0 = max(p[1] for p in OUTLINE)


def mm(v):
    return pcbnew.FromMM(v)


def bxy(u, v):
    return OX + (u - U0), OY + (V0 - v)


def V(u, v):
    x, y = bxy(u, v)
    return pcbnew.VECTOR2I(mm(x), mm(y))


# ------------------------------------------------------------ netlist (s-expression)
def parse(s):
    stack, i, n = [[]], 0, len(s)
    while i < n:
        c = s[i]
        if c in " \t\r\n":
            i += 1
        elif c == "(":
            stack.append([])
            i += 1
        elif c == ")":
            x = stack.pop()
            stack[-1].append(x)
            i += 1
        elif c == '"':
            j, buf = i + 1, []
            while s[j] != '"':
                if s[j] == "\\":
                    buf.append(s[j + 1])
                    j += 2
                else:
                    buf.append(s[j])
                    j += 1
            stack[-1].append("".join(buf))
            i = j + 1
        else:
            j = i
            while j < n and s[j] not in ' \t\r\n()"':
                j += 1
            stack[-1].append(s[i:j])
            i = j
    return stack[0][0]


def kids(node, key):
    return [e for e in node if isinstance(e, list) and e and e[0] == key]


def kid(node, key):
    k = kids(node, key)
    return k[0] if k else None


def read_netlist(path):
    t = parse(open(path).read())
    comps = {}
    for c in kids(kid(t, "components"), "comp"):
        ref = kid(c, "ref")[1]
        comps[ref] = dict(value=kid(c, "value")[1], fp=kid(c, "footprint")[1] if kid(c, "footprint") else "",
                          tstamp=kid(c, "tstamps")[1] if kid(c, "tstamps") else "")
    nets = {}
    for n in kids(kid(t, "nets"), "net"):
        name = kid(n, "name")[1]
        for nd in kids(n, "node"):
            nets.setdefault(name, []).append((kid(nd, "ref")[1], kid(nd, "pin")[1]))
    return comps, nets


# ------------------------------------------------------------ footprints
def load_fp(fpid, projdir):
    lib, name = fpid.split(":")
    path = os.path.join(projdir, lib + ".pretty") if lib == "DASH_2026" else os.path.join(FPROOT, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise RuntimeError("footprint not found: " + fpid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def court_bbox(fp):
    """courtyard bbox (x, y, w, h) in mm of the footprint as currently placed"""
    for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        c = fp.GetCourtyard(layer)
        if c.OutlineCount():
            b = c.BBox()
            return pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight())
    b = fp.GetBoundingBox(False)
    return pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight())


def pad_xy(fp, num):
    for p in fp.Pads():
        if p.GetNumber() == num:
            q = p.GetPosition()
            return pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)
    raise KeyError(num)


def orient(fp, side, rot):
    if side == "B" and not fp.IsFlipped():
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))


def solve_rot(fp, side, rule):
    """pick the rotation (0/90/180/270) that satisfies rule(fp) -> bool"""
    for r in (0, 90, 180, 270):
        orient(fp, side, r)
        if rule(fp):
            return r
    raise RuntimeError("no rotation satisfies the rule for " + fp.GetReference())


def place_center(fp, u, v):
    """move so the courtyard centre lands on panel point (u, v)"""
    bx, by, bw, bh = court_bbox(fp)
    cx, cy = bx + bw / 2, by + bh / 2
    tx, ty = bxy(u, v)
    p = fp.GetPosition()
    fp.SetPosition(pcbnew.VECTOR2I(p.x + mm(tx - cx), p.y + mm(ty - cy)))


RULES = {
    # gear digit upright: pin 1 bottom-left, pins 1..5 along the bottom
    "gear_upright": lambda fp: pad_xy(fp, "1")[1] > pad_xy(fp, "6")[1] + 30 and pad_xy(fp, "1")[0] < pad_xy(fp, "5")[0],
    # Teensy horizontal, USB end (pad 1) on the left
    "usb_left": lambda fp: pad_xy(fp, "1")[0] < pad_xy(fp, "24")[0] - 50,
}


def stage_place(projdir, name):
    comps, nets = read_netlist(os.path.join(projdir, "exports", name + ".net"))
    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    netitems = {}
    for n in nets:
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        netitems[n] = ni
    padnet = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
    fps = {}
    for ref, c in comps.items():
        if not c["fp"]:
            continue
        fp = load_fp(c["fp"], projdir)
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        if c["tstamp"]:
            fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
        board.Add(fp)
        for pad in fp.Pads():
            n = padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(netitems[n])
        fp.Value().SetVisible(False)
        if ref.startswith("TP"):
            fp.SetExcludedFromBOM(False)   # match the schematic symbol (parity check)
        if ref == "U1":
            fp.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)   # buck exposed pad: solid to the GND pours
        fps[ref] = fp

    # shift-light LEDs: found by their data-in net so the order follows the chain
    din = {n: r for n, nodes in nets.items() for r, p in nodes if n.startswith("/NEO_D") and fps[r].GetValue() == "WS2812B" and p == "4"}
    fixed = dict(FIXED)
    for k, (u, v) in enumerate(LED_ROW):
        ref = din["/NEO_D%d" % (k + 1)]
        fixed[ref] = dict(side="F", rot=0, at=(u, v))
        # its decoupling cap: the cap on the back, right behind the LED
        if k < len(LED_CAPS):
            fixed[LED_CAPS[k]] = dict(side="B", rot=90, at=(u, v))

    placed = set()
    for ref, f in fixed.items():
        fp = fps[ref]
        if "rule" in f:
            solve_rot(fp, f["side"], RULES[f["rule"]])
        else:
            orient(fp, f["side"], f.get("rot", 0))
        place_center(fp, *f["at"])
        placed.add(ref)

    # shelf packing inside each region rectangle (u0, v0, u1, v1), rows from the top down
    for reg in REGIONS:
        u0, v0, u1, v1 = reg["rect"]
        gap = reg.get("gap", 0.6)
        cu, cv, rowh = u0, v1, 0.0
        for ref in reg["refs"]:
            fp = fps[ref]
            orient(fp, reg.get("side", "B"), reg.get("rot", {}).get(ref, reg.get("default_rot", 0)))
            bx, by, bw, bh = court_bbox(fp)
            if cu + bw > u1 + 0.01 and cu > u0:
                cu, cv, rowh = u0, cv - rowh - gap, 0.0
            place_center(fp, cu + bw / 2, cv - bh / 2)
            cu += bw + gap
            rowh = max(rowh, bh)
            placed.add(ref)
        if cv - rowh < v0 - 0.01:
            print(f"WARNING region {reg['name']} overflow: needs {v1 - (cv - rowh):.1f} mm of {v1 - v0:.1f}")
    missing = set(fps) - placed - set(HOLES)
    if missing:
        print("WARNING unplaced:", sorted(missing))

    for ref, (u, v) in HOLES.items():
        fp = fps[ref]
        orient(fp, "F", 0)
        fp.SetPosition(V(u, v))

    # outline
    for i in range(len(OUTLINE)):
        a, b = OUTLINE[i], OUTLINE[(i + 1) % len(OUTLINE)]
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(V(*a))
        seg.SetEnd(V(*b))
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        board.Add(seg)
    for txt, u, v, size, side in TEXTS:
        tx = pcbnew.PCB_TEXT(board)
        tx.SetText(txt)
        tx.SetPosition(V(u, v))
        tx.SetLayer(pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS)
        if side == "B":
            tx.SetMirrored(True)
        tx.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        tx.SetTextThickness(mm(size * 0.15))
        board.Add(tx)
    # drill / place origin at the board's bottom-left corner
    ox, oy = bxy(U0, min(p[1] for p in OUTLINE))
    ds.SetAuxOrigin(pcbnew.VECTOR2I(mm(ox), mm(oy)))
    out = os.path.join(projdir, name + ".kicad_pcb")
    board.Save(out)
    write_project_rules(projdir, name)
    print("placed", len(placed) + len(HOLES), "footprints")


def write_project_rules(projdir, name):
    pro = os.path.join(projdir, name + ".kicad_pro")
    d = json.load(open(pro))

    def cls(nm, tw, clr=0.2, via=0.8, drill=0.4):
        return {"bus_width": 12, "clearance": clr, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "name": nm, "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 0 if nm != "Default" else 2147483647,
                "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": tw, "via_diameter": via,
                "via_drill": drill, "wire_width": 6}
    classes = [cls("Default", 0.25)]
    patterns = []
    for nm, spec in NETCLASSES.items():
        classes.append(cls(nm, spec["width"], spec.get("clearance", 0.2), spec.get("via", 0.8), spec.get("drill", 0.4)))
        patterns += [{"netclass": nm, "pattern": p} for p in spec["nets"]]
    d["net_settings"] = {"classes": classes, "meta": {"version": 4}, "net_colors": None,
                         "netclass_assignments": None, "netclass_patterns": patterns}
    d.setdefault("board", {})["design_settings"] = {
        "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2, "copper_text_size_h": 1.5,
                     "copper_text_size_v": 1.5, "copper_text_thickness": 0.3, "silk_line_width": 0.12,
                     "silk_text_size_h": 1.0, "silk_text_size_v": 1.0, "silk_text_thickness": 0.15},
        "rules": {"min_clearance": 0.2, "min_copper_edge_clearance": 0.4, "min_hole_clearance": 0.25,
                  "min_hole_to_hole": 0.25, "min_through_hole_diameter": 0.3, "min_track_width": 0.15,
                  "min_via_annular_width": 0.13, "min_via_diameter": 0.6, "min_silk_clearance": 0.0,
                  "min_text_height": 0.8, "min_text_thickness": 0.08, "solder_mask_to_copper_clearance": 0.0,
                  "max_error": 0.005, "min_connection": 0.0, "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1,
                  "min_groove_width": 0.0, "min_resolved_spokes": 1, "use_height_for_length_calcs": True},
        "track_widths": [0.0, 0.25, 0.5, 0.8, 1.2], "via_dimensions": [{"diameter": 0.0, "drill": 0.0},
                                                                       {"diameter": 0.8, "drill": 0.4}],
        "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore",
                            "silk_overlap": "ignore", "silk_over_copper": "ignore", "silk_edge_clearance": "ignore",
                            "text_height": "ignore"}}
    json.dump(d, open(pro, "w"), indent=2)


def stage_dsn(projdir, name):
    board = pcbnew.LoadBoard(os.path.join(projdir, name + ".kicad_pcb"))
    ok = pcbnew.ExportSpecctraDSN(board, os.path.join(projdir, name + ".dsn"))
    print("dsn", ok)


def stage_ses(projdir, name):
    path = os.path.join(projdir, name + ".kicad_pcb")
    board = pcbnew.LoadBoard(path)
    ok = pcbnew.ImportSpecctraSES(board, os.path.join(projdir, name + ".ses"))
    print("ses", ok)
    gnd = board.FindNet("GND")
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for u, v in OUTLINE:
            x, y = bxy(u, v)
            ol.Append(mm(x), mm(y))
        z.SetZoneName("GND_" + ("F" if layer == pcbnew.F_Cu else "B"))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)
    # report what the router left
    unrouted = board.GetConnectivity().GetUnconnectedCount(False)
    print("unrouted connections after SES + pour:", unrouted)


if __name__ == "__main__":
    projdir, name, stage = sys.argv[1:4]
    {"place": lambda: stage_place(projdir, name), "dsn": lambda: stage_dsn(projdir, name),
     "ses": lambda: stage_ses(projdir, name)}[stage]()
