"""ETC/BSPD rev 2026: build, route-import and finish the KiCad 9 board from the kicad-cli netlist.

(Adapted from the 2026 DAQ board builder.)

Runs INSIDE the kicad/kicad:9.0 container (needs pcbnew).
usage: python3 pcb_build.py <project_dir> <name> <layout.json> stage
  stage 'place'  : create <name>.kicad_pcb (placed, outline, holes), write net classes into .kicad_pro,
  stage 'dsn'    : load board + project, export <name>.dsn
  stage 'ses'    : import <name>.ses, add GND pours, fill, save
"""
import json
import os
import sys

import pcbnew

FPROOT = "/usr/share/kicad/footprints"


# ------------------------------------------------------------ sexpr
def parse(s):
    out, stack, i, n = None, [[]], 0, len(s)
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
            j = i + 1
            buf = []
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


def mm(v):
    return pcbnew.FromMM(v)


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def load_fp(fpid, projdir):
    lib, name = fpid.split(":")
    path = os.path.join(projdir, lib + ".pretty") if lib == "ETC_2026" else os.path.join(FPROOT, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise RuntimeError("footprint not found: " + fpid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def bbox(fp):
    lay = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    b = fp.GetCourtyard(lay).BBox() if fp.GetCourtyard(lay).OutlineCount() else fp.GetBoundingBox(False)
    return pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight())


def stage_place(projdir, name, layout):
    comps, nets = read_netlist(os.path.join(projdir, "exports", name + ".net"))
    board = pcbnew.BOARD()
    ox, oy = 100.0, 100.0
    W, H = layout["size"]
    netitems = {}
    for n in nets:
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        netitems[n] = ni
    padnet = {}
    for n, nodes in nets.items():
        for ref, pin in nodes:
            padnet[(ref, pin)] = n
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
        fps[ref] = fp
    placed = set()
    occ = {"F": [], "B": []}   # occupied rectangles (board coords, mm) per side

    def side_of(fp):
        return "B" if fp.IsFlipped() else "F"

    def register(fp):
        bx, by, bw, bh = bbox(fp)
        occ[side_of(fp)].append((bx, by, bx + bw, by + bh))
        for pad in fp.Pads():   # through-hole pads block both sides
            if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                pb = pad.GetBoundingBox()
                r = (pcbnew.ToMM(pb.GetX()) - 0.4, pcbnew.ToMM(pb.GetY()) - 0.4,
                     pcbnew.ToMM(pb.GetRight()) + 0.4, pcbnew.ToMM(pb.GetBottom()) + 0.4)
                occ["F" if side_of(fp) == "B" else "B"].append(r)

    def free(side, r):
        return all(r[2] <= o[0] or r[0] >= o[2] or r[3] <= o[1] or r[1] >= o[3] for o in occ[side])

    # explicit placements: ref: [x, y, rot, side]
    for ref, p in layout.get("fixed", {}).items():
        fp = fps[ref]
        if len(p) > 3 and p[3] == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(p[2])
        fp.SetPosition(V(ox + p[0], oy + p[1]))
        register(fp)
        placed.add(ref)
    # shelf-packed regions, skipping occupied spots
    for reg in layout.get("regions", []):
        x0, y0, w, h = reg["rect"]
        gap = reg.get("gap", 1.0)
        side = reg.get("side", "F")
        cx, cy, rowh = x0, y0, 0.0
        for ref in reg["refs"]:
            fp = fps[ref]
            if side == "B" and not fp.IsFlipped():
                fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientationDegrees(reg.get("rot", {}).get(ref, reg.get("default_rot", 0)))
            fp.SetPosition(V(0, 0))
            bx, by, bw, bh = bbox(fp)
            while True:
                if cx + bw > x0 + w + 0.01 and cx > x0:
                    cx, cy, rowh = x0, cy + max(rowh, 0.5) + gap, 0.0
                if cy > y0 + h + 30:
                    break
                r = (ox + cx - 0.1, oy + cy - 0.1, ox + cx + bw + 0.1, oy + cy + bh + 0.1)
                if free(side, r):
                    break
                cx += 0.5
            fp.SetPosition(V(ox + cx - bx, oy + cy - by))
            register(fp)
            cx += bw + gap
            rowh = max(rowh, bh)
            placed.add(ref)
        if cy + rowh > y0 + h + 0.01:
            print(f"WARNING region {reg.get('name')} overflow: needs {cy + rowh - y0:.1f} of {h}")
    missing = set(fps) - placed
    if missing:
        print("WARNING unplaced:", sorted(missing))
    for fp in fps.values():
        fp.Reference().SetTextSize(V(0.8, 0.8))
        fp.Reference().SetTextThickness(mm(0.12))
    # outline
    r = layout.get("corner", 2.0)
    pts = [(0, 0), (W, 0), (W, H), (0, H)]
    for i in range(4):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        a, b = pts[i], pts[(i + 1) % 4]
        seg.SetStart(V(ox + a[0], oy + a[1]))
        seg.SetEnd(V(ox + b[0], oy + b[1]))
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        board.Add(seg)
    # copper keep-out band along the board edge (Freerouting does not know the edge clearance)
    k = layout.get("edge_keepout", 0)
    if k:
        for (x1, y1, x2, y2) in [(0, 0, W, k), (0, H - k, W, H), (0, 0, k, H), (W - k, 0, W, H)]:
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetLayerSet(pcbnew.LSET.AllCuMask())
            ol = z.Outline()
            ol.NewOutline()
            for px, py in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]:
                ol.Append(mm(ox + px), mm(oy + py))
            z.SetZoneName("edge_keepout")
            board.Add(z)
    for t in layout.get("texts", []):
        tx = pcbnew.PCB_TEXT(board)
        tx.SetText(t[0])
        tx.SetPosition(V(ox + t[1], oy + t[2]))
        tx.SetLayer(pcbnew.F_SilkS if (len(t) < 5 or t[4] == "F") else pcbnew.B_SilkS)
        if len(t) > 4 and t[4] == "B":
            tx.SetMirrored(True)
        tx.SetTextSize(pcbnew.VECTOR2I(mm(t[3]), mm(t[3])))
        tx.SetTextThickness(mm(t[3] * 0.15))
        board.Add(tx)
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    out = os.path.join(projdir, name + ".kicad_pcb")
    board.Save(out)
    # project net classes
    pro = os.path.join(projdir, name + ".kicad_pro")
    d = json.load(open(pro))

    def cls(nm, tw, clr=0.2, via=0.8, drill=0.4):
        return {"bus_width": 12, "clearance": clr, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "name": nm, "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 0 if nm != "Default" else 2147483647,
                "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": tw, "via_diameter": via,
                "via_drill": drill, "wire_width": 6}
    d["net_settings"] = {"classes": [cls("Default", 0.25), cls("Power", layout.get("power_width", 0.6), 0.25),
                                     cls("SDC", layout.get("sdc_width", 1.5), 0.4, 1.0, 0.5)],
                         "meta": {"version": 4}, "net_colors": None, "netclass_assignments": None,
                         "netclass_patterns": [{"netclass": "Power", "pattern": p} for p in layout.get("power_nets", [])] +
                                              [{"netclass": "SDC", "pattern": p} for p in layout.get("sdc_nets", [])]}
    d.setdefault("board", {})["design_settings"] = {
        "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2, "copper_text_size_h": 1.5,
                     "copper_text_size_v": 1.5, "copper_text_thickness": 0.3, "silk_line_width": 0.12,
                     "silk_text_size_h": 1.0, "silk_text_size_v": 1.0, "silk_text_thickness": 0.15},
        "rules": {"min_clearance": 0.2, "min_copper_edge_clearance": 0.4, "min_hole_clearance": 0.25,
                  "min_hole_to_hole": 0.25, "min_through_hole_diameter": 0.3, "min_track_width": 0.15,
                  "min_via_annular_width": 0.13, "min_via_diameter": 0.6, "min_silk_clearance": 0.0,
                  "min_text_height": 0.8, "min_text_thickness": 0.08, "solder_mask_to_copper_clearance": 0.0,
                  "max_error": 0.005, "min_connection": 0.0, "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1,
                  "min_groove_width": 0.0, "min_resolved_spokes": 2, "use_height_for_length_calcs": True},
        "track_widths": [0.0, 0.25, 0.4, 0.6, 1.0], "via_dimensions": [{"diameter": 0.0, "drill": 0.0},
                                                                       {"diameter": 0.8, "drill": 0.4}],
        "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore"}}
    json.dump(d, open(pro, "w"), indent=2)
    print("placed", len(placed), "footprints")


def drop_pours(board):
    for z in list(board.Zones()):
        if z.GetZoneName().startswith("GND_"):
            board.Remove(z)


def stage_dsn(projdir, name):
    board = pcbnew.LoadBoard(os.path.join(projdir, name + ".kicad_pcb"))
    drop_pours(board)   # re-route of a routed board: keep its tracks, drop the GND pours (re-added after SES)
    ok = pcbnew.ExportSpecctraDSN(board, os.path.join(projdir, name + ".dsn"))
    print("dsn", ok)


def stage_ses(projdir, name, layout):
    path = os.path.join(projdir, name + ".kicad_pcb")
    board = pcbnew.LoadBoard(path)
    drop_pours(board)
    ok = pcbnew.ImportSpecctraSES(board, os.path.join(projdir, name + ".ses"))
    print("ses", ok)
    ox, oy = 100.0, 100.0
    W, H = layout["size"]
    gnd = board.FindNet("GND")
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for px, py in [(0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)]:
            ol.Append(mm(ox + px), mm(oy + py))
        z.SetZoneName("GND_" + ("F" if layer == pcbnew.F_Cu else "B"))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)


if __name__ == "__main__":
    projdir, name, layoutf, stage = sys.argv[1:5]
    layout = json.load(open(layoutf))
    if stage == "place":
        stage_place(projdir, name, layout)
    elif stage == "dsn":
        stage_dsn(projdir, name)
    elif stage == "ses":
        stage_ses(projdir, name, layout)
