#!/usr/bin/env python3
"""System wiring diagrams of DI-MORA P2 (2026 reconstruction) as SVG.

  schematic/1-power-distribution.svg   battery, LVMS, fuses, relays, power board, loads
  schematic/2-shutdown-circuit.svg     FS shutdown circuit in series, brake light, start interlock
  schematic/3-can-topology.svg         CAN0 and CAN1 backbones, stubs, terminations (lengths from defs.py)
build.sh converts them to PDF/PNG with rsvg-convert.
"""
import os
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import defs  # noqa: E402
import fusebox  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = "DejaVu Sans, Arial, sans-serif"
C = {"bplus": "#c62828", "eng": "#ad1457", "run": "#d81b60", "gnd": "#212121", "sdc": "#1565c0", "can": "#2e7d32",
     "logic": "#ef6c00", "hv": "#6a1b9a", "alt": "#f9a825", "box": "#fffdf0", "pcb": "#e8f4fd", "ext": "#f4f4f4"}


class Svg:
    def __init__(self, w, h, title, subtitle):
        self.w, self.h, self.e = w, h, []
        self.text(20, 32, title, 20, weight="bold")
        self.text(20, 54, subtitle, 12, color="#555")
        self.text(w - 20, h - 12, "DI-MORA P2 (Team SHARK Racing, FSUK 2018). 2026 RECONSTRUCTION - the 2018 harness drawings "
                  "are lost. Not built or tested.", 10, anchor="end", color="#a00")

    def text(self, x, y, s, size=11, anchor="start", weight="normal", color="#000", italic=False):
        self.e.append('<text x="%g" y="%g" font-family="%s" font-size="%g" text-anchor="%s" font-weight="%s" fill="%s"%s>%s</text>'
                      % (x, y, FONT, size, anchor, weight, color, ' font-style="italic"' if italic else "", escape(s)))

    def box(self, x, y, w, h, lines, fill=C["box"], stroke="#333", size=11, bold_first=True, dash=False):
        self.e.append('<rect x="%g" y="%g" width="%g" height="%g" rx="4" fill="%s" stroke="%s" stroke-width="1.2"%s/>'
                      % (x, y, w, h, fill, stroke, ' stroke-dasharray="5,3"' if dash else ""))
        n = len(lines)
        for i, s in enumerate(lines):
            yy = y + h / 2 - (n - 1) * (size + 2) / 2 + i * (size + 2) + size * 0.35
            self.text(x + w / 2, yy, s, size if i else size + (1 if bold_first else 0), "middle",
                      "bold" if (i == 0 and bold_first) else "normal")
        return (x, y, w, h)

    def line(self, pts, color="#000", width=1.6, dash=False, arrow=False):
        d = " ".join("%g,%g" % p for p in pts)
        self.e.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%g"%s%s/>'
                      % (d, color, width, ' stroke-dasharray="6,4"' if dash else "",
                         ' marker-end="url(#arr)"' if arrow else ""))

    def dot(self, x, y, color="#000"):
        self.e.append('<circle cx="%g" cy="%g" r="3.2" fill="%s"/>' % (x, y, color))

    def label(self, x, y, s, color="#000", size=9.5, anchor="middle"):
        self.e.append('<rect x="%g" y="%g" width="%g" height="%g" fill="white" opacity="0.85"/>'
                      % (x - (len(s) * size * 0.3 if anchor == "middle" else 0) - 2, y - size, len(s) * size * 0.6 + 4, size + 3))
        self.text(x, y, s, size, anchor, color=color)

    def gnd(self, x, y):
        self.line([(x, y), (x, y + 8)], C["gnd"])
        for i, wd in enumerate((14, 9, 4)):
            self.line([(x - wd / 2, y + 8 + i * 3.5), (x + wd / 2, y + 8 + i * 3.5)], C["gnd"], 1.4)

    def save(self, name):
        head = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
                '<defs><marker id="arr" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
                '<path d="M0,0 L8,4 L0,8 z" fill="#333"/></marker></defs>'
                '<rect width="100%%" height="100%%" fill="white"/>' % (self.w, self.h, self.w, self.h))
        os.makedirs(os.path.join(ROOT, "schematic"), exist_ok=True)
        with open(os.path.join(ROOT, "schematic", name), "w") as f:
            f.write(head + "\n".join(self.e) + "</svg>\n")


def fuse(s, x, y, fid, amps, color):
    w = 8 + 6.2 * len("%s %s" % (fid, amps))
    s.e.append('<rect x="%g" y="%g" width="%g" height="18" rx="2" fill="white" stroke="%s" stroke-width="1.4"/>' % (x, y - 9, w, color))
    s.text(x + w / 2, y + 4, "%s %s" % (fid, amps), 9, "middle", "bold", color)
    return x + w


def relay(s, x, y, kid, color, note=""):
    s.e.append('<rect x="%g" y="%g" width="40" height="22" rx="2" fill="#fff3e0" stroke="%s" stroke-width="1.4"/>' % (x, y - 11, color))
    s.text(x + 20, y + 4, kid, 9.5, "middle", "bold")
    if note:
        s.text(x + 20, y + 22, note, 8, "middle", color="#555")
    return x + 40


def sheet_power():
    s = Svg(1700, 1180, "1. Power distribution (12 V)",
            "Fuse/relay box = 'FuseBoc' in the 2018 CAD (content: 2026). Wire gauge on each branch; full calculation in calc/wire-gauge.tsv")
    # battery, LVMS, starter
    s.box(30, 110, 150, 60, ["Battery", "Antigravity AG-801", "8-cell Li, 12.8 V"], fill=C["ext"])
    s.box(250, 110, 150, 60, ["LVMS", "rotary master switch", "right side, main hoop"], fill="#e3f2fd")
    s.line([(180, 130), (250, 130)], C["bplus"], 4)
    s.label(215, 124, "6 AWG", C["bplus"])
    s.line([(400, 130), (470, 130)], C["bplus"], 4)
    s.box(470, 100, 150, 50, ["Starter relay", "MT-07 OEM"], fill=C["ext"])
    s.line([(620, 125), (690, 125)], C["bplus"], 4)
    s.box(690, 100, 120, 50, ["Starter motor"], fill=C["ext"])
    s.label(655, 119, "6 AWG", C["bplus"])
    s.line([(105, 170), (105, 210)], C["gnd"], 4)
    s.text(112, 200, "6 AWG to engine block (starter return)", 9.5)
    s.text(112, 214, "8 AWG to fuse-box star ground S2", 9.5)
    s.gnd(105, 210)
    s.line([(325, 170), (325, 230)], C["bplus"], 3)
    s.label(325, 205, "8 AWG")
    s.box(270, 230, 110, 34, ["MF1 50 A MIDI"], fill="white")
    s.line([(325, 264), (325, 300)], C["bplus"], 3)
    # fuse box outline
    s.e.append('<rect x="250" y="300" width="760" height="830" rx="8" fill="none" stroke="#999" stroke-width="2" stroke-dasharray="8,4"/>')
    s.text(262, 320, "FUSE / RELAY BOX (FuseBoc)", 13, weight="bold", color="#666")
    # B+MAIN bus
    s.line([(325, 300), (325, 720)], C["bplus"], 5)
    s.text(332, 345, "B+MAIN (S1)", 11, weight="bold", color=C["bplus"])
    rows = [
        ("F01", "30 A", None, "Power board J1 (battery node, XT60)", "12 AWG", 360),
        ("F02", "10 A", "K3", "Radiator fan (K3 coil - from ECU DPO)", "16 AWG", 396),
        ("F03", "10 A", "K5", "IBT-2 bridge -> Bosch DV-E5 motor", "18/16 AWG", 432),
        ("F04", "25 A", None, "12->48 V boost -> GCU J5 -> gear solenoids", "12 AWG", 468),
        ("F05", "5 A", None, "Brake-light pressure switch -> brake light", "20 AWG", 504),
        ("F06", "3 A", None, "Shutdown circuit (sheet 2) -> K1 coil", "20 AWG", 540),
        ("F08", "3 A", None, "Dashboard J1.4 (DASH_12V)", "18 AWG", 576),
        ("F09", "2 A", None, "Gear-shift controller J1.4 (logic)", "14->20 AWG", 612),
        ("F10", "1 A", None, "ETC + BSPD J1.4 (logic)", "20 AWG", 648),
        ("F07", "2 A", None, "Clutch control unit J1.4 (logic, FB-E3)", "14->20 AWG", 684),
        ("F17", "20 A", None, "Clutch control unit J2 H-bridge -> clutch actuator motor (FB-E1)", "14 AWG", 720),
    ]
    for fid, a, k, load, g, y in rows:
        s.dot(325, y, C["bplus"])
        s.line([(325, y), (380, y)], C["bplus"], 1.8)
        x = fuse(s, 380, y, fid, a, C["bplus"])
        if k:
            s.line([(x, y), (x + 25, y)], C["bplus"], 1.8)
            x = relay(s, x + 25, y, k, C["bplus"])
        s.line([(x, y), (1040, y)], C["bplus"], 1.8, arrow=True)
        s.label(1000, y - 4, g, "#555", 8.5, "end")
        s.text(1048, y + 4, load, 10.5)
    # alternator / power board
    s.box(30, 800, 150, 56, ["Stator", "MT-07 (3-phase AC)"], fill=C["ext"])
    s.line([(180, 828), (270, 828)], C["alt"], 3)
    s.label(225, 822, "3 x 14 AWG")
    s.box(270, 800, 120, 56, ["Regulator/", "rectifier (OEM)"], fill=C["ext"])
    s.line([(390, 828), (430, 828)], C["alt"], 3)
    x = fuse(s, 430, 828, "F_ALT", "30 A", C["alt"])
    s.line([(x, 828), (x + 20, 828)], C["alt"], 3)
    x = relay(s, x + 20, 828, "K_ALT", C["alt"], "NC; coil = PB J5 (ALT_CUT)")
    s.line([(x, 828), (1100, 828)], C["alt"], 3, arrow=True)
    s.label(1000, 822, "12 AWG", "#555", 8.5, "end")
    s.box(1100, 770, 560, 190, [], fill=C["pcb"])
    s.text(1110, 790, "Power management board (in the MCB enclosure)", 12, weight="bold")
    s.text(1110, 812, "J2 ALT_IN -> ACS713 #1 (ALT_CURRENT) -> battery node <- J1 (F01)", 10)
    s.text(1110, 830, "battery node -> ACS713 #2 (TOT_CURRENT) -> VLOAD", 10)
    s.text(1110, 848, "VLOAD -> PB-F1 15 A -> J3 ECU_12V (XT30)  ==> ENG bus", 10)
    s.text(1110, 866, "VLOAD -> F2 3 A -> LC filter -> 12VFIL, LT3501 5 V/3.3 V", 10)
    s.text(1110, 884, "J4 -> main board J_PWR (IDC ribbon): 12VFIL, 5 V, 3.3 V, currents, ALT_CUT", 10)
    s.text(1110, 902, "main board: 12VFIL -> 1.1 A PTC -> 12V_NODES (CAN1 pin 4, wheel boards)", 10)
    s.text(1110, 920, "J5 -> K_ALT coil (open alternator path when ALT_CUT is high)", 10)
    s.text(1110, 945, "J1/J2 12 AWG XT60, J3 14 AWG XT30 (see daq/hardware/power-management-board)", 9, color="#555")
    # ENG bus
    s.line([(1100, 900), (1060, 900), (1060, 1000), (325, 1000), (325, 980)], C["eng"], 3)
    s.text(1065, 990, "14 AWG", 9, color="#555")
    s.line([(325, 1000), (325, 1100)], C["eng"], 5)
    s.text(332, 1018, "ENG bus (S6) - measured by TOT_CURRENT", 10.5, weight="bold", color=C["eng"])
    s.dot(325, 1040, C["eng"])
    s.line([(325, 1040), (380, 1040)], C["eng"], 1.8)
    x = fuse(s, 380, 1040, "F11", "5 A", C["eng"])
    s.line([(x, 1040), (600, 1040)], C["eng"], 1.8, arrow=True)
    s.text(606, 1044, "Haltech Elite 1500 power (18 AWG)", 10.5)
    s.dot(325, 1090, C["eng"])
    s.line([(325, 1090), (400, 1090)], C["eng"], 2.5)
    relay(s, 400, 1090, "K1", C["eng"], "coil = end of shutdown circuit")
    s.line([(440, 1090), (560, 1090)], C["run"], 3)
    s.text(470, 1084, "ENG_RUN", 10, weight="bold", color=C["run"])
    runs = [("F12", "10 A", "K2", "Fuel pump (K2 coil - from ECU DPO), 16 AWG"), ("F13", "10 A", None, "Igniter + 2 coils, 18 AWG"),
            ("F14", "5 A", None, "2 injectors, 20 AWG"), ("F15", "5 A", None, "Wideband controller + LSU heater, 20 AWG"),
            ("F16", "5 A", None, "Relay coils K2/K4/K5, start button -> K4 -> starter relay coil")]
    s.e.append('<rect x="1100" y="980" width="560" height="140" rx="4" fill="#fde7ef" stroke="%s"/>' % C["run"])
    s.text(1110, 1000, "ENG_RUN loads (dead whenever the shutdown circuit is open):", 11, weight="bold", color=C["run"])
    for i, (fid, a, k, load) in enumerate(runs):
        s.text(1110, 1022 + i * 19, "%s %s%s -> %s" % (fid, a, (" -> " + k) if k else "", load), 10.5)
    s.line([(560, 1090), (1100, 1090)], C["run"], 3, arrow=True)
    s.save("1-power-distribution.svg")


def sheet_sdc():
    s = Svg(1700, 760, "2. Shutdown circuit (FS), brake light and start interlock",
            "All devices in series. Any open device drops K1 -> ignition, injectors, fuel pump, wideband, start circuit and the "
            "throttle-motor bridge (K5) lose power")
    y = 200
    items = [("F06 3 A", "fuse box", C["box"]), ("Side shutdown", "button (NC)", "#ffebee"), ("Inertia", "switch (NC)", "#ffebee"),
             ("Cockpit E-stop", "dash (NC)", "#ffebee"), ("BOTS", "pedal box (NC)", "#ffebee"),
             ("ETC J6: BSPD relay", "+ ETC-MCU relay", "#e8f4fd"), ("K1 coil", "main relay", "#fff3e0")]
    x = 90
    xs = []
    s.line([(20, y), (90, y)], C["bplus"], 2)
    s.text(20, y - 10, "B+MAIN", 10, color=C["bplus"])
    for i, (a, b, f) in enumerate(items):
        w = 175 if i == 5 else 145
        s.box(x, y - 32, w, 64, [a, b], fill=f)
        xs.append((x, w))
        if i < len(items) - 1:
            s.line([(x + w, y), (x + w + 45, y)], C["sdc"], 3)
            s.label(x + w + 22, y - 6, "SDC_%d" % (i + 1), C["sdc"], 9)
        x += w + 45
    gx = xs[-1][0] + xs[-1][1]
    s.line([(gx, y), (gx + 30, y)], C["gnd"], 2)
    s.gnd(gx + 30, y)
    # where each segment runs
    s.text(40, 120, "Harness: SDC_1-SDC_3 in 'main' (FB-B8 > side button > inertia switch > FB-B9); SDC_3-SDC_6 in 'chassis-front' "
           "(FB-C1 > E-stop > BOTS > ETC J6 > FB-C2). 20 AWG blue, loop current ~0.3 A.", 11)
    ex = xs[3][0] + 75
    s.line([(ex + 75, y), (ex + 100, y), (ex + 100, y + 120)], C["sdc"], 1.4, dash=True)
    s.box(ex + 40, y + 120, 150, 50, ["Dash J4 SDC_SENSE", "via 0.5 A in-line fuse"], fill=C["pcb"], size=10)
    s.text(ex + 200, y + 150, "read-only display of the loop state", 10, italic=True)
    ex = xs[5][0]
    s.text(ex, y + 60, "BSPD latch (non-programmable)", 9.5)
    s.text(ex, y + 74, "and ETC MCU plausibility, two", 9.5)
    s.text(ex, y + 88, "G5Q relays in series on the ETC", 9.5)
    s.text(ex, y + 102, "board (hardware/etc-bspd/rev-2026)", 9.5)
    # brake light
    y2 = 470
    s.text(40, y2 - 40, "Brake light", 14, weight="bold")
    xx = 40
    for i, (a, b) in enumerate([("F05 5 A", "fuse box"), ("FB-C9 > pressure", "switch (NO, pedal box)"), ("FB-C10 > link", "> FB-B5"), ("Brake light", "LED, red, centreline")]):
        s.box(xx, y2 - 28, 170, 56, [a, b], fill=C["box"] if i != 1 else "#ffebee")
        if i < 3:
            s.line([(xx + 170, y2), (xx + 210, y2)], C["bplus"], 2.4)
        xx += 210
    s.line([(xx - 40, y2), (xx - 10, y2)], C["gnd"], 2)
    s.gnd(xx - 10, y2)
    s.text(xx + 20, y2 + 4, "On B+MAIN, not on the shutdown circuit: it works with the engine off.", 10.5)
    # start interlock
    y3 = 620
    s.text(40, y3 - 40, "Start interlock", 14, weight="bold")
    xx = 40
    for i, (a, b) in enumerate([("ENG_RUN > F16", "only when SDC closed"), ("Start button", "dash panel (NO)"), ("K4 coil", "fuse box"),
                                ("K4 contact", "> FB-B7"), ("Starter relay coil", "MT-07 OEM")]):
        s.box(xx, y3 - 28, 170, 56, [a, b], fill="#fde7ef" if i == 0 else C["box"])
        if i < 4:
            s.line([(xx + 170, y3), (xx + 210, y3)], C["run"], 2.4)
        xx += 210
    s.text(40, y3 + 60, "The starter cannot crank with the shutdown circuit open; LVMS off removes everything including the "
           "alternator path (rectifier output is on the switched side).", 10.5)
    s.save("2-shutdown-circuit.svg")


def L(h, c):
    return defs.H[h].cables[c]["length"]


def sheet_can():
    s = Svg(1700, 700, "3. CAN topology",
            "Lengths are harness cut lengths from the CAD estimate (calc/branch-lengths.tsv). Linear backbone, stubs <= 0.3 m, "
            "120 R at both physical ends only")
    # CAN0
    y = 150
    s.text(30, y - 40, "CAN0: ECU bus, 1 Mbit/s (main board listens only)", 13, weight="bold", color=C["can"])
    s.box(30, y - 30, 170, 60, ["Main control board", "J1, 120 R (JP1)"], fill=C["pcb"])
    s.line([(200, y), (1000, y)], C["can"], 4)
    s.label(330, y - 8, "E21 %.2f m" % L("ecu", "E21"), C["can"])
    s.dot(450, y, C["can"])
    s.line([(450, y), (450, y + 60)], C["can"], 2.5)
    s.box(380, y + 60, 140, 46, ["Haltech Elite 1500", "stub E22 %.2f m" % L("ecu", "E22")], fill=C["ext"], size=10)
    s.label(620, y - 8, "E23 %.2f m" % L("ecu", "E23"), C["can"])
    s.dot(750, y, C["can"])
    s.line([(750, y), (750, y + 60)], C["can"], 2.5)
    s.box(670, y + 60, 160, 46, ["Wideband (CAN, assumed)", "stub E24 %.2f m" % L("ecu", "E24")], fill=C["ext"], size=10)
    s.label(880, y - 8, "E25 %.2f m" % L("ecu", "E25"), C["can"])
    s.box(1000, y - 24, 140, 48, ["TERM0", "120 R plug"], fill="#fff3e0")
    s.text(1160, y + 4, "Backbone %.2f m. Check 60 R across CANH-CANL, power off." % (L("ecu", "E21") + L("ecu", "E23") + L("ecu", "E25")), 10.5)
    # CAN1
    y = 400
    s.text(30, y - 90, "CAN1: auxiliary bus, 500 kbit/s. Backbone = 2 twisted pairs (CAN_L/H + GND/12V_NODES); "
           "wheel boards daisy-chained through their J1/J2 (no stub)", 13, weight="bold", color=C["can"])
    nodes = [("MB J2", "120 R JP2", None), ("tee", None, ("Dashboard J1", "C15", "chassis-front")),
             ("FR board", "via XFR", None), ("FL board", "via XFL", None), ("tee", None, ("ETC J1", "C16", "chassis-front")),
             ("XFW1", "firewall", None), ("tee", None, ("CCU J1", "R15", "rear-gear")),
             ("tee", None, ("GCU J1", "R12", "rear-gear")), ("RL board", "via XRL", None),
             ("RR board", "120 R JP (end)", None)]
    segs = [("chassis-front", "C10"), ("chassis-front", "C11"), ("chassis-front", "C12"), ("chassis-front", "C13"),
            ("chassis-front", "C14"), ("rear-gear", "R10"), ("rear-gear", "R14"), ("rear-gear", "R11"), ("rear-gear", "R13")]
    corner_loop = {"FR board": "corner-fr", "FL board": "corner-fl", "RL board": "corner-rl", "RR board": "corner-rr"}
    x0, dx = 110, 168
    tot = 0.0
    for i, (n, sub, stub) in enumerate(nodes):
        x = x0 + i * dx
        if i < len(segs):
            h, cname = segs[i]
            s.line([(x, y), (x + dx, y)], C["can"], 4)
            s.label(x + dx / 2, y - 34, "%s %.2f m" % (cname, L(h, cname)), C["can"])   # above the boxes
            tot += L(h, cname)
        if stub:
            s.dot(x, y, C["can"])
            s.line([(x, y), (x, y + 70)], C["can"], 2.5)
            s.box(x - 70, y + 70, 140, 46, [stub[0], "stub %s %.2f m" % (stub[1], L(stub[2], stub[1]))], fill=C["pcb"], size=10)
        else:
            fill = C["pcb"] if "board" in n or "MB" in n else "#eeeeee"
            s.box(x - 65, y - 26, 130, 52, [n, sub], fill=fill, size=10)
            if n in corner_loop:
                k = defs.H[corner_loop[n]].cables
                loop = k["K1"]["length"] + (k["K2"]["length"] if "K2" in k else 0)
                tot += loop
                s.text(x, y + 44, "out + back %.2f m" % loop, 9.5, "middle", color="#555")
    s.text(60, y + 170, "CAN1 backbone total incl. the corner loops: %.1f m (limit at 500 kbit/s ~100 m). Node supply 12V_NODES "
           "(main board, 1.1 A PTC) feeds the 4 wheel boards only; dash, ETC, GCU and CCU take a fused 12 V from the fuse box." % tot, 10.5)
    s.text(60, y + 190, "Bus pinout at every node and every inline DTM: 1 CAN_L, 2 CAN_H, 3 GND, 4 +12 V (TSR Fig.17 P4/P5). "
           "Twist rate >= 30 twists/m; splices staggered, tees under one adhesive boot.", 10.5)
    s.save("3-can-topology.svg")


if __name__ == "__main__":
    sheet_power()
    sheet_sdc()
    sheet_can()
    print("schematics written")
