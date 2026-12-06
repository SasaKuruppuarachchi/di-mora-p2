"""PCB generator for the DAQ boards (runs inside the kicad/kicad:9.0 image, uses the pcbnew API).

  pcbgen.py place  <board-dir>   netlist -> placed board with outline, net classes, zones and
                                 hand-routed power copper; writes exports/route/<board>.dsn
  pcbgen.py finish <board-dir>   imports exports/route/<board>.ses (Freerouting), fills the
                                 GND pours, adds stitching vias, saves <board>.kicad_pcb

Placement and hand routes are data in layouts.py. Everything here is 2026 work.
"""
import math
import os
import re
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kinet import read_netlist, pin_nets, parse_sexpr  # noqa: E402
import layouts  # noqa: E402

FPLIB = os.environ.get("KICAD9_FOOTPRINT_DIR", "/usr/share/kicad/footprints")
OX, OY = 100.0, 60.0          # board top-left corner on the drawing sheet (mm)
F, B = pcbnew.F_Cu, pcbnew.B_Cu


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def local(v):
    return (pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY)


def write_stackup(path, oz):
    """Write a 2-layer 1.6 mm stackup with the given copper weight into the saved .kicad_pcb.

    The pcbnew Python API does not expose the stackup layer thicknesses (BOARD_STACKUP is not usable
    through SWIG), so the (stackup ...) block is written into the file's (setup ...) section as text
    (same approach as hardware/gear-shift-controller/generator/pcb_build.py). KiCad keeps it on later
    load/save cycles, and the Gerber job file takes the copper thickness from it. Idempotent."""
    cu = round(0.035 * oz, 4)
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
        f'\t\t\t(layer "dielectric 1" (type "core") (thickness {core:g}) (material "FR4") (epsilon_r 4.5) '
        '(loss_tangent 0.02))\n'
        f'\t\t\t(layer "B.Cu" (type "copper") (thickness {cu:g}))\n'
        '\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))\n'
        '\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))\n'
        '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))\n'
        '\t\t\t(copper_finish "HAL lead-free")\n'
        "\t\t\t(dielectric_constraints no)\n"
        "\t\t)\n")
    assert txt.count("\t(setup\n") == 1, "unexpected .kicad_pcb layout"
    open(path, "w").write(txt.replace("\t(setup\n", block, 1))


class Gen:
    def __init__(self, bdir):
        self.bdir = os.path.abspath(bdir)
        self.name = os.path.basename(self.bdir)
        self.L = layouts.BOARDS[self.name]
        self.pcb = os.path.join(self.bdir, self.name + ".kicad_pcb")
        self.rdir = os.path.join(self.bdir, "exports", "route")
        os.makedirs(self.rdir, exist_ok=True)
        self.placed = os.path.join(self.rdir, self.name + "-placed.kicad_pcb")

    # ------------------------------------------------------------------ helpers
    def pad(self, spec):
        ref, num = spec.split(".")
        fp = self.board.FindFootprintByReference(ref)
        pads = [p for p in fp.Pads() if p.GetNumber() == num]
        if not pads:
            raise KeyError(spec)
        return pads[0]

    def xy(self, p):
        if isinstance(p, str):
            return local(self.pad(p).GetPosition())
        return p

    def net(self, name):
        n = self.board.FindNet(name)
        if n is None:
            raise KeyError(name)
        return n

    def track(self, net, layer, width, pts):
        pts = [self.xy(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(P(*a))
            t.SetEnd(P(*b))
            t.SetWidth(mm(width))
            t.SetLayer(layer)
            t.SetNet(net)
            t.SetLocked(True)
            self.board.Add(t)

    def via(self, net, x, y, d=0.6, drill=0.3, locked=True):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(P(x, y))
        v.SetWidth(mm(d))
        v.SetDrill(mm(drill))
        v.SetNet(net)
        v.SetLocked(locked)
        self.board.Add(v)
        return v

    def zone(self, net, layer, poly, prio=0, clearance=0.3, full=False, name=""):
        z = pcbnew.ZONE(self.board)
        z.SetLayer(layer)
        z.SetNet(net)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in poly:
            ol.Append(mm(OX + x), mm(OY + y))
        z.SetLocalClearance(mm(clearance))
        z.SetMinThickness(mm(0.25))
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if full else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetAssignedPriority(prio)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        if name:
            z.SetZoneName(name)
        self.board.Add(z)
        return z

    def edge_line(self, a, b):
        s = pcbnew.PCB_SHAPE(self.board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a))
        s.SetEnd(P(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        self.board.Add(s)

    def edge_arc(self, c, start, ang):
        s = pcbnew.PCB_SHAPE(self.board, pcbnew.SHAPE_T_ARC)
        s.SetCenter(P(*c))
        s.SetStart(P(*start))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T), True)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        self.board.Add(s)

    def text(self, s, x, y, size=1.0, layer="F.SilkS", bold=False, rot=0):
        layer = {"F.SilkS": pcbnew.F_SilkS, "B.SilkS": pcbnew.B_SilkS, "F.Fab": pcbnew.F_Fab}[layer]
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(P(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * (0.2 if bold else 0.15)))
        t.SetTextAngleDegrees(rot)
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        self.board.Add(t)
        if layer in (pcbnew.B_SilkS, pcbnew.F_SilkS):
            # no vias under board texts (the mask opening would clip the legend)
            bb = t.GetBoundingBox()
            bb.Inflate(mm(0.5))
            z = pcbnew.ZONE(self.board)
            z.SetIsRuleArea(True)
            z.SetLayerSet(pcbnew.LSET.AllCuMask())
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowCopperPour(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetZoneName("no vias under text")
            ol = z.Outline()
            ol.NewOutline()
            for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()),
                         (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
                ol.Append(x, y)
            self.board.Add(z)

    # ------------------------------------------------------------------ build
    def place(self):
        L = self.L
        comps, nets = read_netlist(os.path.join(self.bdir, "exports", self.name + ".net"))
        pn = pin_nets(nets)
        if os.path.exists(self.pcb):
            os.remove(self.pcb)
        b = self.board = pcbnew.NewBoard(self.pcb)
        b.SetCopperLayerCount(2)
        self.rules()
        tb = b.GetTitleBlock()
        tb.SetTitle(L["title"])
        tb.SetRevision("R1-2026")
        tb.SetDate("2026-12-05")
        tb.SetCompany("Team SHARK Racing - DI-MORA P2 (FSUK 2018)")
        tb.SetComment(0, "DI-MORA P2 DAQ, 2026 reconstruction. PCB layout is entirely a 2026 design")
        tb.SetComment(1, "Generated by daq/hardware/generator/pcbgen.py + Freerouting; see README")
        for n in nets:
            b.Add(pcbnew.NETINFO_ITEM(b, n))
        missing = set(comps) - set(L["place"])
        if missing:
            raise SystemExit(f"{self.name}: no placement for {sorted(missing)}")
        for ref, c in sorted(comps.items()):
            lib, fpn = c["footprint"].split(":")
            path = os.path.join(self.bdir, lib + ".pretty") if lib == "DAQ_2026" else os.path.join(FPLIB, lib + ".pretty")
            fp = pcbnew.FootprintLoad(path, fpn)
            if fp is None:
                raise SystemExit(f"footprint {c['footprint']} not found")
            fp.SetFPID(pcbnew.LIB_ID(lib, fpn))
            fp.SetReference(ref)
            fp.SetValue(c["value"])
            fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
            fp.SetSheetfile(self.name + ".kicad_sch")
            fp.SetSheetname("")
            for k, v in c["fields"].items():
                if k in ("Provenance", "MPN"):
                    fp.SetField(k, v)
                    fp.GetFieldByName(k).SetVisible(False)
                    fp.GetFieldByName(k).SetLayer(pcbnew.F_Fab)
            b.Add(fp)
            for p in fp.Pads():
                n = pn.get((ref, p.GetNumber()))
                if n is not None:
                    p.SetNet(self.net(n))
            self.put(fp, *L["place"][ref])
            ft = fp.Reference()
            ft.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
            ft.SetTextThickness(mm(0.12))
        self.outline()
        for label, x0, y0, x1, y1 in L.get("bodies", []):
            for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                sh = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
                sh.SetStart(P(*a))
                sh.SetEnd(P(*c))
                sh.SetLayer(pcbnew.F_Fab)
                sh.SetWidth(mm(0.1))
                b.Add(sh)
            self.text(label, (x0 + x1) / 2, y0 + 1.2, 0.8, "F.Fab")
        # silkscreen labels
        for t in L.get("texts", []):
            self.text(*t)
        for spec in L.get("ref_moves", {}).items():
            ref, (dx, dy, *r) = spec
            fp = b.FindFootprintByReference(ref)
            rt = fp.Reference()
            pos = fp.GetPosition()
            rt.SetPosition(pcbnew.VECTOR2I(pos.x + mm(dx), pos.y + mm(dy)))
            if r:
                rt.SetTextAngleDegrees(r[0])
        # hidden / moved reference texts that would sit on pads
        for ref in L.get("hide_refs", []):
            b.FindFootprintByReference(ref).Reference().SetVisible(False)
        self.edge_keepout()
        self.auto_refs()
        self.hand_routes()
        self.zones()
        pcbnew.SaveBoard(self.pcb, b)
        pcbnew.SaveBoard(self.placed, b)
        self.export_dsn()

    def auto_refs(self):
        """Put each reference designator where it touches no pad, no other silk and stays on the
        board; parts with no free spot get their reference on F.Fab only (assembly drawing)."""
        b = self.board
        W, H = self.L["size"]
        lim = pcbnew.BOX2I(P(0.6, 0.6), pcbnew.VECTOR2I(mm(W - 1.2), mm(H - 1.2)))
        obst = []
        for fp in b.GetFootprints():
            for p in fp.Pads():
                bb = p.GetBoundingBox()
                bb.Inflate(mm(0.2))
                obst.append(bb)
            for g in fp.GraphicalItems():
                if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() != "PCB_FIELD":
                    bb = g.GetBoundingBox()
                    bb.Inflate(mm(0.15))
                    obst.append(bb)
        for d in b.GetDrawings():
            if d.GetLayer() in (pcbnew.F_SilkS,):
                obst.append(d.GetBoundingBox())
        fixed = set(self.L.get("ref_moves", {}))
        # big parts first: they have fewer choices
        fps = sorted(b.GetFootprints(), key=lambda f: -f.GetBoundingBox(False).GetArea())
        for fp in fps:
            ref = fp.GetReference()
            ft = fp.Reference()
            ft.SetKeepUpright(True)
            if ref in fixed or ref.startswith("H"):
                if ref.startswith("H"):
                    ft.SetVisible(False)
                continue
            cy_ = fp.GetCourtyard(pcbnew.F_CrtYd)
            cb = cy_.BBox() if cy_.OutlineCount() else fp.GetBoundingBox(False)
            c = cb.GetCenter()
            hw, hh = cb.GetWidth() / 2, cb.GetHeight() / 2
            cands = []
            for g in (mm(0.2), mm(0.6), mm(1.2)):
                cands += [(c.x, c.y - hh - g, 0), (c.x, c.y + hh + g, 0), (c.x - hw - g, c.y, 90),
                          (c.x + hw + g, c.y, 90)]
            cands += [(c.x, c.y, 0), (c.x, c.y, 90)]
            for g in (mm(1.2), mm(2.0)):
                cands += [(c.x - hw - g, c.y, 0), (c.x + hw + g, c.y, 0),
                          (c.x - hw / 2, c.y - hh - g / 2, 0), (c.x + hw / 2, c.y - hh - g / 2, 0),
                          (c.x - hw / 2, c.y + hh + g / 2, 0), (c.x + hw / 2, c.y + hh + g / 2, 0)]
            ok = False
            for x, y, rot in cands:
                ft.SetTextAngleDegrees(rot)
                ft.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
                bb = ft.GetBoundingBox()
                if not lim.Contains(bb):
                    continue
                if any(bb.Intersects(o) for o in obst):
                    continue
                ok = True
                break
            if ok:
                bb = ft.GetBoundingBox()
                bb.Inflate(mm(0.1))
                obst.append(bb)
            else:
                ft.SetTextAngleDegrees(0)
                ft.SetPosition(c)
                ft.SetLayer(pcbnew.F_Fab)

    def put(self, fp, cx, cy, rot=0, side="F"):
        fp.SetOrientationDegrees(rot)
        if side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        cy_ = fp.GetCourtyard(pcbnew.F_CrtYd if side == "F" else pcbnew.B_CrtYd)
        bb = cy_.BBox() if cy_.OutlineCount() else fp.GetBoundingBox(False)
        c = bb.GetCenter()
        t = P(cx, cy)
        fp.Move(pcbnew.VECTOR2I(t.x - c.x, t.y - c.y))

    def outline(self):
        W, H = self.L["size"]
        r = self.L.get("corner", 2.0)
        self.edge_line((r, 0), (W - r, 0))
        self.edge_line((W, r), (W, H - r))
        self.edge_line((W - r, H), (r, H))
        self.edge_line((0, H - r), (0, r))
        self.edge_arc((r, r), (0, r), 90)
        self.edge_arc((W - r, r), (W - r, 0), 90)
        self.edge_arc((W - r, H - r), (W, H - r), 90)
        self.edge_arc((r, H - r), (r, H), 90)
        ds = self.board.GetDesignSettings()
        ds.SetAuxOrigin(P(0, H))      # drill / placement origin = bottom-left corner
        ds.SetGridOrigin(P(0, H))

    def rules(self):
        ds = self.board.GetDesignSettings()
        # JLCPCB standard 2-layer capability with margin
        ds.m_MinClearance = mm(0.15)
        ds.m_TrackMinWidth = mm(0.15)
        ds.m_ViasMinSize = mm(0.5)
        ds.m_ViasMinAnnularWidth = mm(0.13)
        ds.m_MinThroughDrill = mm(0.3)
        ds.m_HoleToHoleMin = mm(0.5)
        ds.m_HoleClearance = mm(0.25)
        ds.m_CopperEdgeClearance = mm(0.4)
        ds.m_SilkClearance = mm(0.0)
        ds.m_MinSilkTextHeight = mm(0.8)
        ds.m_MinSilkTextThickness = mm(0.12)
        ns = ds.m_NetSettings
        d = ns.GetDefaultNetclass()
        d.SetTrackWidth(mm(0.25))
        d.SetClearance(mm(0.2))
        d.SetViaDiameter(mm(0.6))
        d.SetViaDrill(mm(0.3))
        d.SetDiffPairWidth(mm(0.25))
        d.SetDiffPairGap(mm(0.25))
        for cname, c in self.L["classes"].items():
            nc = pcbnew.NETCLASS(cname)
            nc.SetTrackWidth(mm(c["width"]))
            nc.SetClearance(mm(c.get("clearance", 0.2)))
            nc.SetViaDiameter(mm(c.get("via", 0.6)))
            nc.SetViaDrill(mm(c.get("drill", 0.3)))
            nc.SetDiffPairWidth(mm(c.get("dp_width", c["width"])))
            nc.SetDiffPairGap(mm(c.get("dp_gap", 0.25)))
            nc.SetPriority(c.get("priority", 10))
            nc.SetDescription(c.get("descr", ""))
            ns.SetNetclass(cname, nc)
            for n in c["nets"]:
                ns.SetNetclassPatternAssignment(n, cname)
        ns.RecomputeEffectiveNetclasses()

    def hand_routes(self):
        for r in self.L.get("routes", []):
            layer = {"F": F, "B": B}[r.get("layer", "F")]
            pts = r["pts"]
            netname = r.get("net") or self.pad(pts[0]).GetNetname()
            self.track(self.net(netname), layer, r["w"], pts)
        for v in self.L.get("vias", []):
            net, x, y = v[:3]
            d, drl = (v[3], v[4]) if len(v) > 3 else (0.6, 0.3)
            self.via(self.net(net), x, y, d, drl)

    def gnd_pours(self):
        W, H = self.L["size"]
        full = [(0, 0), (W, 0), (W, H), (0, H)]
        for layer in (F, B):
            self.zone(self.net("GND"), layer, full, prio=0, clearance=0.3, full=True, name="GND")

    def edge_keepout(self, w=0.5):
        """Track/via keep-out strips along the edges: Freerouting only keeps the normal clearance
        to the outline, KiCad wants the 0.4 mm copper-to-edge rule."""
        W, H = self.L["size"]
        r = self.L.get("corner", 2.0)
        strips = [[(0, 0), (W, 0), (W, w), (0, w)], [(0, H - w), (W, H - w), (W, H), (0, H)],
                  [(0, 0), (w, 0), (w, H), (0, H)], [(W - w, 0), (W, 0), (W, H), (W - w, H)]]
        c = r + w   # corner squares cover the rounded corners
        strips += [[(0, 0), (c * 0.6, 0), (c * 0.6, c * 0.6), (0, c * 0.6)],
                   [(W - c * 0.6, 0), (W, 0), (W, c * 0.6), (W - c * 0.6, c * 0.6)],
                   [(0, H - c * 0.6), (c * 0.6, H - c * 0.6), (c * 0.6, H), (0, H)],
                   [(W - c * 0.6, H - c * 0.6), (W, H - c * 0.6), (W, H), (W - c * 0.6, H)]]
        for poly in strips:
            z = pcbnew.ZONE(self.board)
            z.SetIsRuleArea(True)
            z.SetLayerSet(pcbnew.LSET.AllCuMask())
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowCopperPour(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetZoneName("edge keep-out")
            ol = z.Outline()
            ol.NewOutline()
            for x, y in poly:
                ol.Append(mm(OX + x), mm(OY + y))
            self.board.Add(z)

    def zones(self):
        for z in self.L.get("zones", []):
            for lay in z["layers"]:
                self.zone(self.net(z["net"]), {"F": F, "B": B}[lay], z["poly"], prio=z.get("prio", 5),
                          clearance=z.get("clearance", 0.3), full=z.get("full", True),
                          name=z.get("name", z["net"]))
            if z.get("via_pitch"):
                self.via_grid(z)

    def no_via_areas(self):
        out = []
        for z in self.board.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowVias():
                bb = z.GetBoundingBox()
                bb.Inflate(mm(0.5))
                out.append(bb)
        return out

    def via_grid(self, z, d=0.8, drill=0.4, inset=1.0):
        """Via array tying the F.Cu and B.Cu copies of a high-current pour together."""
        b = self.board
        poly = pcbnew.SHAPE_POLY_SET()
        poly.NewOutline()
        for x, y in z["poly"]:
            poly.Append(mm(OX + x), mm(OY + y))
        net = self.net(z["net"])
        pads = list(b.GetPads())
        xs = [p[0] for p in z["poly"]]
        ys = [p[1] for p in z["poly"]]
        pitch = z["via_pitch"]
        ring = [(inset * math.cos(a * math.pi / 4), inset * math.sin(a * math.pi / 4)) for a in range(8)]
        noplace = self.no_via_areas()
        n = 0
        y = min(ys) + inset
        while y <= max(ys) - inset + 1e-6:
            x = min(xs) + inset
            while x <= max(xs) - inset + 1e-6:
                ok = all(poly.Contains(P(x + dx, y + dy)) for dx, dy in [(0, 0)] + ring)
                ok = ok and not any(a.Contains(P(x, y)) for a in noplace)
                if ok:
                    for p in pads:
                        bb = p.GetBoundingBox()
                        bb.Inflate(mm(d / 2 + (0.15 if p.GetNetname() == z["net"] and not p.HasHole() else 0.6)))
                        if bb.Contains(P(x, y)):
                            ok = False
                            break
                if ok:
                    self.via(net, x, y, d, drill)
                    n += 1
                x += pitch
            y += pitch
        print(f"{self.name}: {n} vias in {z.get('name', z['net'])} pour")

    # ------------------------------------------------------------------ Specctra
    def export_dsn(self):
        dsn = os.path.join(self.rdir, self.name + ".dsn")
        if not pcbnew.ExportSpecctraDSN(self.board, dsn):
            raise SystemExit("DSN export failed")
        txt = open(dsn).read()
        txt = txt.replace(f'(pcb "{dsn}"', f'(pcb "{os.path.basename(dsn)}"', 1)   # no absolute path
        # 20 um extra clearance for the router: Freerouting approximates rounded / custom pads
        # with polygons and can otherwise end a few um inside KiCad's clearance
        txt = re.sub(r"\(clearance (\d+(?:\.\d+)?)", lambda m: f"(clearance {float(m.group(1)) + 20:g}", txt)
        # nets fully done by hand (zones / hand routes) are removed from the autorouter's net list
        for n in self.L.get("no_autoroute", []):
            pat = re.compile(r'\(net "?' + re.escape(n) + r'"?\s*\n\s*\(pins[^)]*\)\s*\)', re.M)
            txt, k = pat.subn("", txt)
            if k != 1:
                raise SystemExit(f"could not strip net {n} from DSN ({k})")
            # and from the class lists
            txt = re.sub(r'(\(class [^\n]*?)\s"?' + re.escape(n) + r'"?(?=[\s)])', r"\1", txt)
        open(dsn, "w").write(txt)

    # ------------------------------------------------------------------ finish
    def finish(self):
        b = self.board = pcbnew.LoadBoard(self.placed)
        ses = os.path.join(self.rdir, self.name + ".ses")
        self.import_ses(ses)
        self.gnd_pours()
        self.fill()
        self.stitch()
        self.fill()
        b.BuildConnectivity()
        un = b.GetConnectivity().GetUnconnectedCount(True)
        ntr = sum(1 for t in b.GetTracks() if t.GetClass() == "PCB_TRACK")
        nvia = sum(1 for t in b.GetTracks() if t.GetClass() == "PCB_VIA")
        print(f"{self.name}: unconnected={un} tracks={ntr} vias={nvia}")
        pcbnew.SaveBoard(self.pcb, b)
        write_stackup(self.pcb, self.L.get("copper_oz", 1))


    def import_ses(self, path):
        """Read the Freerouting session (pcbnew.ImportSpecctraSES needs the GUI app object)."""
        root = parse_sexpr(open(path).read())
        routes = [c for c in root if isinstance(c, list) and c[0] == "routes"][0]
        res = [c for c in routes if isinstance(c, list) and c[0] == "resolution"][0]
        k = {"um": 1e-3, "mm": 1.0, "mil": 0.0254, "inch": 25.4}[res[1]] / float(res[2])
        layers = {"F.Cu": F, "B.Cu": B}

        def xy(x, y):
            return (float(x) * k - OX, -float(y) * k - OY)
        nnet, nw, nv = 0, 0, 0
        for sec in routes:
            if not (isinstance(sec, list) and sec[0] == "network_out"):
                continue
            for net in sec[1:]:
                netinfo = self.net(net[1])
                nnet += 1
                for item in net[2:]:
                    if item[0] == "wire":
                        path = [c for c in item[1:] if isinstance(c, list) and c[0] == "path"][0]
                        layer, w = layers[path[1]], float(path[2]) * k
                        pts = [xy(path[i], path[i + 1]) for i in range(3, len(path) - 1, 2)]
                        w = max(w, 0.15)
                        for a, c in zip(pts, pts[1:]):
                            t = pcbnew.PCB_TRACK(self.board)
                            t.SetStart(P(*a))
                            t.SetEnd(P(*c))
                            t.SetWidth(mm(w))
                            t.SetLayer(layer)
                            t.SetNet(netinfo)
                            self.board.Add(t)
                            nw += 1
                    elif item[0] == "via":
                        m = re.search(r"_(\d+):(\d+)_um", item[1])
                        d, drl = (int(m.group(1)) / 1000, int(m.group(2)) / 1000) if m else (0.6, 0.3)
                        self.via(netinfo, *xy(item[2], item[3]), d=d, drill=drl, locked=False)
                        nv += 1
        print(f"{self.name}: SES {nnet} nets, {nw} segments, {nv} vias")
        self.split_tees()

    def split_tees(self):
        """Freerouting may end a wire in the middle of a hand-routed track (a T). KiCad counts that
        as connected but reports a dangling end, so split the hand track at the T."""
        tracks = [t for t in self.board.GetTracks() if t.GetClass() == "PCB_TRACK"]
        ends = [(t.GetNetCode(), t.GetLayer(), e) for t in tracks for e in (t.GetStart(), t.GetEnd())]
        n = 0
        for net, layer, e in ends:
            for t in [t for t in self.board.GetTracks() if t.GetClass() == "PCB_TRACK"]:
                if t.GetNetCode() != net or t.GetLayer() != layer:
                    continue
                a, c = t.GetStart(), t.GetEnd()
                if (a - e).EuclideanNorm() < 1000 or (c - e).EuclideanNorm() < 1000:
                    continue
                dx, dy = c.x - a.x, c.y - a.y
                L2 = dx * dx + dy * dy
                if L2 == 0:
                    continue
                u = ((e.x - a.x) * dx + (e.y - a.y) * dy) / L2
                if not 0 < u < 1:
                    continue
                px, py = a.x + u * dx, a.y + u * dy
                if math.hypot(px - e.x, py - e.y) > 2000:     # 2 um
                    continue
                t2 = pcbnew.PCB_TRACK(self.board)
                t2.SetStart(e)
                t2.SetEnd(c)
                t2.SetWidth(t.GetWidth())
                t2.SetLayer(layer)
                t2.SetNetCode(net)
                t2.SetLocked(t.IsLocked())
                t.SetEnd(e)
                self.board.Add(t2)
                n += 1
                break
        # drop hand-routed tails that now lead nowhere
        removed = 0
        changed = True
        while changed:
            changed = False
            items = list(self.board.GetTracks())
            for t in items:
                if t.GetClass() != "PCB_TRACK":
                    continue
                for e in (t.GetStart(), t.GetEnd()):
                    hit = any(o is not t and o.GetNetCode() == t.GetNetCode() and (
                        (o.GetClass() == "PCB_VIA" and (o.GetPosition() - e).EuclideanNorm() < 1000) or
                        (o.GetClass() == "PCB_TRACK" and ((o.GetStart() - e).EuclideanNorm() < 1000 or
                                                          (o.GetEnd() - e).EuclideanNorm() < 1000)))
                        for o in items)
                    hit = hit or any(p.GetNetCode() == t.GetNetCode() and p.HitTest(e) for p in self.board.GetPads())
                    if not hit:
                        self.board.Remove(t)
                        removed += 1
                        changed = True
                        break
                if changed:
                    break
        if n or removed:
            print(f"{self.name}: split {n} tracks at T junctions, removed {removed} dangling stubs")

    def fill(self):
        pcbnew.ZONE_FILLER(self.board).Fill(self.board.Zones())

    def stitch(self):
        """GND stitching vias on a grid wherever both GND pours have room, plus one next to
        every SMD GND pad whose pour connection is weak."""
        b = self.board
        W, H = self.L["size"]
        pitch = self.L.get("stitch_pitch", 5.0)
        gnd = self.net("GND")
        polys = {}
        for z in b.Zones():
            if z.GetNetname() == "GND" and z.GetZoneName() == "GND":
                polys[z.GetLayer()] = z.GetFilledPolysList(z.GetLayer())
        r = 0.3 + 0.15          # via radius + margin to the fill edge
        ring = [(r * math.cos(a * math.pi / 6), r * math.sin(a * math.pi / 6)) for a in range(12)]

        def fits(x, y):
            for poly in polys.values():
                for dx, dy in [(0, 0)] + ring:
                    if not poly.Contains(P(x + dx, y + dy)):
                        return False
            return True
        texts = []
        for d in b.GetDrawings():
            if d.GetClass() == "PCB_TEXT":
                bb = d.GetBoundingBox()
                bb.Inflate(mm(0.8))
                texts.append(bb)
        keep = [local(v.GetPosition()) for v in b.GetTracks() if v.GetClass() == "PCB_VIA"]
        keep += [local(p.GetPosition()) for p in b.GetPads() if p.HasHole()]
        n = 0
        y = pitch / 2
        while y < H:
            x = pitch / 2
            while x < W:
                if not any(t.Contains(P(x, y)) for t in texts) and fits(x, y) and all(math.hypot(x - hx, y - hy) > 2.0 for hx, hy in keep):
                    self.via(gnd, x, y, locked=False)
                    n += 1
                x += pitch
            y += pitch
        print(f"{self.name}: {n} stitching vias")


if __name__ == "__main__":
    g = Gen(sys.argv[2])
    {"place": g.place, "finish": g.finish}[sys.argv[1]]()
