"""Build the gear-shift controller PCB from the kicad-cli netlist (KiCad 9 pcbnew API).

Runs INSIDE the kicad/kicad:9.0 container. Adapted from the DAQ board builder.
usage: python3 pcb_build.py <kicad_dir> <name> <layout.json> <stage>
  place  : new <name>.kicad_pcb from exports netlist: footprints placed (centre of courtyard),
           outline, mounting holes, texts, net classes + DRC rules into <name>.kicad_pro
  hand   : add the hand-routed high-current tracks/vias of layout["routes"] and lock them
  dsn    : export <name>.dsn (Specctra) for Freerouting
  ses    : import <name>.ses, add copper pours, refill, save
  fill   : refill zones only
  hash   : print a hash of the copper (tracks, arcs, vias) to compare two routes
"""
import json
import os
import sys

import pcbnew

FPROOT = "/usr/share/kicad/footprints"
OX, OY = 100.0, 100.0          # board origin offset inside the KiCad canvas (mm)


# ------------------------------------------------------------ sexpr (netlist)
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
        props = {kid(p, "name")[1]: (kid(p, "value")[1] if kid(p, "value") else "") for p in kids(c, "property")}
        comps[ref] = dict(value=kid(c, "value")[1], fp=kid(c, "footprint")[1] if kid(c, "footprint") else "",
                          tstamp=kid(c, "tstamps")[1] if kid(c, "tstamps") else "", dnp="dnp" in props)
    nets = {}
    for n in kids(kid(t, "nets"), "net"):
        name = kid(n, "name")[1]
        for nd in kids(n, "node"):
            nets.setdefault(name, []).append((kid(nd, "ref")[1], kid(nd, "pin")[1]))
    return comps, nets


def mm(v):
    return pcbnew.FromMM(v)


def V(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def load_fp(fpid, kdir):
    lib, name = fpid.split(":")
    path = os.path.join(kdir, lib + ".pretty") if lib == "GCU_2026" else os.path.join(FPROOT, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise RuntimeError("footprint not found: " + fpid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def court(fp):
    cy = fp.GetCourtyard(pcbnew.F_CrtYd if fp.GetLayer() == pcbnew.F_Cu else pcbnew.B_CrtYd)
    b = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
    return pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight())


def place_center(fp, cx, cy, rot, side="F"):
    if side == "B" and fp.GetLayer() == pcbnew.F_Cu:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    bx, by, bw, bh = court(fp)
    fp.SetPosition(pcbnew.VECTOR2I(mm(OX + cx - (bx + bw / 2)), mm(OY + cy - (by + bh / 2))))


# ------------------------------------------------------------ net classes / rules
def write_project(kdir, name, layout):
    pro = os.path.join(kdir, name + ".kicad_pro")
    d = json.load(open(pro))

    def cls(nm, tw, clr=0.2, via=0.8, drill=0.4, prio=0):
        return {"bus_width": 12, "clearance": clr, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "name": nm, "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": prio,
                "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": tw, "via_diameter": via,
                "via_drill": drill, "wire_width": 6}
    classes = [cls("Default", 0.2, prio=2147483647)]
    pats = []
    for i, c in enumerate(layout["netclasses"]):
        classes.append(cls(c["name"], c["width"], c["clearance"], c.get("via", 0.8), c.get("drill", 0.4), prio=i))
        pats += [{"netclass": c["name"], "pattern": p} for p in c["nets"]]
    d["net_settings"] = {"classes": classes, "meta": {"version": 4}, "net_colors": None,
                         "netclass_assignments": None, "netclass_patterns": pats}
    d.setdefault("board", {})["design_settings"] = {
        "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2, "copper_text_size_h": 1.5,
                     "copper_text_size_v": 1.5, "copper_text_thickness": 0.3, "silk_line_width": 0.12,
                     "silk_text_size_h": 1.0, "silk_text_size_v": 1.0, "silk_text_thickness": 0.15},
        "rules": {"min_clearance": 0.2, "min_copper_edge_clearance": 0.4, "min_hole_clearance": 0.25,
                  "min_hole_to_hole": 0.25, "min_through_hole_diameter": 0.3, "min_track_width": 0.2,
                  "min_via_annular_width": 0.13, "min_via_diameter": 0.6, "min_silk_clearance": 0.0,
                  "min_text_height": 0.8, "min_text_thickness": 0.08, "solder_mask_to_copper_clearance": 0.0,
                  "max_error": 0.005, "min_connection": 0.0, "min_microvia_diameter": 0.2,
                  "min_microvia_drill": 0.1, "min_groove_width": 0.0, "min_resolved_spokes": 1,
                  "use_height_for_length_calcs": True},
        "track_widths": [0.0, 0.25, 0.5, 1.0, 2.0, 3.0],
        "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.8, "drill": 0.4},
                           {"diameter": 1.2, "drill": 0.6}],
        "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore",
                            "silk_overlap": "ignore", "silk_over_copper": "ignore", "silk_edge_clearance": "ignore",
                            "text_height": "ignore", "text_thickness": "ignore"}}
    json.dump(d, open(pro, "w"), indent=2)


def set_stackup(board, layout):
    board.GetDesignSettings().SetCopperLayerCount(2)


def write_stackup(path, layout):
    """Write a 2-layer stackup with the layout's copper weight into the saved .kicad_pcb.

    The pcbnew Python API does not expose the stackup layer thickness, so the (stackup ...) block is
    written into the file's (setup ...) section directly. KiCad keeps it on later load/save cycles, and the
    Gerber job file and fab drawings take the copper weight from it. 1.6 mm total. Idempotent.
    """
    oz = layout.get("copper_oz", 2)
    cu = 0.035 * oz
    core = round(1.6 - 2 * cu - 2 * 0.01, 4)
    txt = open(path).read()
    if "(stackup" in txt:
        return
    block = (
        "\t(setup\n\t\t(stackup\n"
        '\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))\n'
        '\t\t\t(layer "F.Paste" (type "Top Solder Paste"))\n'
        '\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))\n'
        f'\t\t\t(layer "F.Cu" (type "copper") (thickness {cu:g}))\n'
        f'\t\t\t(layer "dielectric 1" (type "core") (thickness {core:g}) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))\n'
        f'\t\t\t(layer "B.Cu" (type "copper") (thickness {cu:g}))\n'
        '\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))\n'
        '\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))\n'
        '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))\n'
        '\t\t\t(copper_finish "HAL lead-free")\n'
        "\t\t\t(dielectric_constraints no)\n"
        "\t\t)\n")
    assert txt.count("\t(setup\n") == 1, "unexpected .kicad_pcb layout"
    open(path, "w").write(txt.replace("\t(setup\n", block, 1))


# ------------------------------------------------------------ stages
def stage_place(kdir, name, layout):
    comps, nets = read_netlist(os.path.join(kdir, "gcu.net"))
    board = pcbnew.BOARD()
    W, H = layout["size"]
    netitems = {}
    for n in nets:
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        netitems[n] = ni
    padnet = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
    fps = {}
    for ref, c in sorted(comps.items()):
        if not c["fp"]:
            continue
        fp = load_fp(c["fp"], kdir)
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        if c["tstamp"]:
            fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
        if c["dnp"]:
            fp.SetDNP(True)
            fp.SetExcludedFromBOM(False)
        board.Add(fp)
        for pad in fp.Pads():
            n = padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(netitems[n])
        fp.Value().SetVisible(False)
        fps[ref] = fp
    placed = set()
    for ref, p in layout.get("fixed", {}).items():
        if ref not in fps:
            print("WARNING layout ref not on board:", ref)
            continue
        place_center(fps[ref], p[0], p[1], p[2], p[3] if len(p) > 3 else "F")
        placed.add(ref)
    for reg in layout.get("regions", []):
        x0, y0, w, h = reg["rect"]
        gap = reg.get("gap", 0.6)
        vertical = reg.get("dir", "h") == "v"
        cx, cy, rowh = x0, y0, 0.0
        for ref in reg["refs"]:
            if ref in placed:
                print("WARNING placed twice:", ref)
            fp = fps[ref]
            side = reg.get("side", "F")
            rot = reg.get("rot", {}).get(ref, reg.get("default_rot", 0))
            place_center(fp, 0, 0, rot, side)
            bx, by, bw, bh = court(fp)
            bw, bh = bw, bh
            if not vertical:
                if cx + bw > x0 + w + 0.01 and cx > x0:
                    cx, cy, rowh = x0, cy + rowh + gap, 0.0
                place_center(fp, cx + bw / 2, cy + bh / 2, rot, side)
                cx += bw + gap
                rowh = max(rowh, bh)
            else:
                if cy + bh > y0 + h + 0.01 and cy > y0:
                    cx, cy, rowh = cx + rowh + gap, y0, 0.0
                place_center(fp, cx + bw / 2, cy + bh / 2, rot, side)
                cy += bh + gap
                rowh = max(rowh, bw)
            placed.add(ref)
        over = (cy + rowh - (y0 + h)) if not vertical else (cx + rowh - (x0 + w))
        if over > 0.01:
            print(f"WARNING region {reg.get('name')} overflow by {over:.1f} mm")
    missing = set(fps) - placed
    if missing:
        print("WARNING unplaced:", sorted(missing))
    # outline with rounded corners
    r = layout.get("corner", 3.0)
    segs = [((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))]
    for a, b2 in segs:
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*a))
        s.SetEnd(V(*b2))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)
    for cx, cy, sx, sy in [(r, r, 0, r), (W - r, r, W - r, 0), (W - r, H - r, W, H - r), (r, H - r, r, H)]:
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(V(cx, cy))
        s.SetStart(V(sx, sy))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)
    for t in layout.get("texts", []):
        tx = pcbnew.PCB_TEXT(board)
        tx.SetText(t[0])
        tx.SetPosition(V(t[1], t[2]))
        layer = t[4] if len(t) > 4 else "F.SilkS"
        tx.SetLayer({"F.SilkS": pcbnew.F_SilkS, "B.SilkS": pcbnew.B_SilkS, "F.Fab": pcbnew.F_Fab}[layer])
        if layer.startswith("B"):
            tx.SetMirrored(True)
        if len(t) > 5:
            tx.SetTextAngleDegrees(t[5])
        tx.SetTextSize(pcbnew.VECTOR2I(mm(t[3]), mm(t[3])))
        tx.SetTextThickness(mm(t[3] * 0.15))
        board.Add(tx)
    set_stackup(board, layout)
    board.Save(os.path.join(kdir, name + ".kicad_pcb"))
    write_stackup(os.path.join(kdir, name + ".kicad_pcb"), layout)
    write_project(kdir, name, layout)
    print("placed", len(placed), "footprints")


def pad_pos(board, spec):
    ref, num = spec.split(".")
    fp = board.FindFootprintByReference(ref)
    pads = [p for p in fp.Pads() if p.GetNumber() == num]
    if not pads:
        raise KeyError(spec)
    p = pads[0].GetPosition()
    return pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY


def resolve(board, p):
    """"REF.PAD" | [x, y] | ["REF.PAD"] | ["REF.PAD", y] | [x, "REF.PAD"]"""
    if isinstance(p, str):
        return pad_pos(board, p)
    if len(p) == 1:
        return pad_pos(board, p[0])
    x = pad_pos(board, p[0])[0] if isinstance(p[0], str) else p[0]
    y = pad_pos(board, p[1])[1] if isinstance(p[1], str) else p[1]
    return x, y


def stage_hand(kdir, name, layout):
    path = os.path.join(kdir, name + ".kicad_pcb")
    board = pcbnew.LoadBoard(path)
    layers = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
    nt = 0
    for r in layout.get("routes", []):
        net = board.FindNet(r["net"])
        if net is None:
            raise KeyError(r["net"])
        pts = [resolve(board, p) for p in r["pts"]]
        for a, b2 in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(V(*a))
            t.SetEnd(V(*b2))
            t.SetWidth(mm(r["w"]))
            t.SetLayer(layers[r.get("layer", "F")])
            t.SetNet(net)
            t.SetLocked(True)
            board.Add(t)
            nt += 1
        for vp in r.get("vias", []):
            p = resolve(board, vp)
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(V(*p))
            v.SetWidth(mm(r.get("via", 1.2)))
            v.SetDrill(mm(r.get("drill", 0.6)))
            v.SetNet(net)
            v.SetLocked(True)
            board.Add(v)
    for vd in layout.get("vias", []):
        net = board.FindNet(vd["net"])
        for p in vd["at"]:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(V(*resolve(board, p)))
            v.SetWidth(mm(vd.get("via", 1.2)))
            v.SetDrill(mm(vd.get("drill", 0.6)))
            v.SetNet(net)
            v.SetLocked(True)
            board.Add(v)
    board.Save(path)
    print("hand-routed", nt, "segments")


def stage_dsn(kdir, name, layout):
    board = pcbnew.LoadBoard(os.path.join(kdir, name + ".kicad_pcb"))
    # temporary edge keepout strips (not saved): Freerouting ignores the copper-to-edge rule
    W, H = layout["size"]
    e = 0.45
    for x0, y0, x1, y1 in [(0, 0, W, e), (0, H - e, W, H), (0, 0, e, H), (W - e, 0, W, H)]:
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowCopperPour(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetLayer(layer)
            ol = z.Outline()
            ol.NewOutline()
            for px, py in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
                ol.Append(mm(OX + px), mm(OY + py))
            board.Add(z)
    print("dsn", pcbnew.ExportSpecctraDSN(board, os.path.join(kdir, name + ".dsn")))


def add_zones(board, layout):
    for z in layout.get("zones", []):
        zone = pcbnew.ZONE(board)
        zone.SetLayer({"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}[z["layer"]])
        zone.SetNet(board.FindNet(z["net"]))
        zone.SetLocalClearance(mm(z.get("clearance", 0.3)))
        zone.SetMinThickness(mm(0.25))
        zone.SetAssignedPriority(z.get("priority", 0))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if z.get("solid") else pcbnew.ZONE_CONNECTION_THERMAL)
        zone.SetThermalReliefGap(mm(0.3))
        zone.SetThermalReliefSpokeWidth(mm(z.get("spoke", 0.5)))
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = zone.Outline()
        ol.NewOutline()
        for px, py in z["poly"]:
            ol.Append(mm(OX + px), mm(OY + py))
        zone.SetZoneName(z.get("name", z["net"]))
        board.Add(zone)


def stage_ses(kdir, name, layout):
    path = os.path.join(kdir, name + ".kicad_pcb")
    board = pcbnew.LoadBoard(path)
    print("ses", pcbnew.ImportSpecctraSES(board, os.path.join(kdir, name + ".ses")))
    # Freerouting necks tracks down at fine-pitch pins; bring them back to the 0.2 mm minimum
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T and t.GetWidth() < mm(0.2):
            t.SetWidth(mm(0.2))
    for z in list(board.Zones()):
        board.Remove(z)
    add_zones(board, layout)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)


def stage_fill(kdir, name, layout):
    path = os.path.join(kdir, name + ".kicad_pcb")
    board = pcbnew.LoadBoard(path)
    for z in list(board.Zones()):
        board.Remove(z)
    add_zones(board, layout)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)


def track_hash(board):
    """sha256 over the sorted copper list (tracks, arcs, vias: net, layer, width, end points in nm).
    UUIDs and file order are left out, so two routes of the same placement compare equal only if their
    copper is the same."""
    import hashlib
    rows = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            rows.append(f"via {t.GetNetname()} {p.x} {p.y} {t.GetWidth(pcbnew.F_Cu)} {t.GetDrill()}")
        else:
            a, e = sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)])
            rows.append(f"{t.GetClass()} {t.GetNetname()} {t.GetLayerName()} {t.GetWidth()} {a} {e}")
    rows.sort()
    return hashlib.sha256("\n".join(rows).encode()).hexdigest(), len(rows)


def stage_hash(kdir, name, layout):
    h, n = track_hash(pcbnew.LoadBoard(os.path.join(kdir, name + ".kicad_pcb")))
    print(f"track hash {h} ({n} tracks + vias)")


if __name__ == "__main__":
    kdir, name, layoutf, stage = sys.argv[1:5]
    layout = json.load(open(layoutf))
    {"place": lambda: stage_place(kdir, name, layout), "hand": lambda: stage_hand(kdir, name, layout),
     "dsn": lambda: stage_dsn(kdir, name, layout), "ses": lambda: stage_ses(kdir, name, layout),
     "fill": lambda: stage_fill(kdir, name, layout), "hash": lambda: stage_hash(kdir, name, layout)}[stage]()
