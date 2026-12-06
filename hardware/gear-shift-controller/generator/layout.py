"""Placement, hand-routed high-current paths, net classes and pours for the GCU PCB.

Writes layout.json next to this file (read by pcb_build.py inside the KiCad container).
Coordinates: mm, origin = top-left board corner, x right, y down. Placement = courtyard centre.

Floor plan (100 x 80 mm, 2 layers, 2 oz):
  left 0-64 mm  : 48 V power. Top strip: XT30, 58 V blade fuse, 2x 470 uF, rail TVS; +48V bus at y=BUS.
                  Four channel columns (TVS clamp, ES3D, DPAK MOSFET, ACS724) at CX; Mini-Fit Jr J6/J7 at
                  the bottom edge. PGND pours on both layers.
  right 64-100  : logic. Teensy 3.2 (USB at the top edge), input conditioning, connectors J1-J3 on the
                  right edge, 12 V/5 V supply, CAN, drivers, opto, J4 at the bottom edge. GND pours.
"""
import json
import os

W, H = 100.0, 80.0
BUS = 18.2                      # +48 V bus centre line (F.Cu, 3 mm)
CX = [14.5, 28.5, 42.5, 56.5]   # channel column centres
CH = ["UP", "DN", "CLU", "AUX"]
# per channel refdes (from the generated schematic)
TVS = ["D16", "D18", "D20", "D22"]
FWD = ["D15", "D17", "D19", "D21"]
SLOW = ["R52", "R57", "R62", "R67"]
Q = ["Q1", "Q2", "Q3", "Q4"]
ACS = ["U10", "U11", "U12", "U13"]
RG = ["R48", "R53", "R58", "R63"]
RGPD = ["R49", "R54", "R59", "R64"]
CFLT = ["C27", "C30", "C33", "C36"]
CVCC = ["C28", "C31", "C34", "C37"]
RDIV1 = ["R50", "R55", "R60", "R65"]
RDIV2 = ["R51", "R56", "R61", "R66"]
CDIV = ["C29", "C32", "C35", "C38"]

fixed = {
    "H1": [3.5, 3.5, 0], "H2": [96.5, 3.5, 0], "H3": [3.5, 76.5, 0], "H4": [96.5, 76.5, 0],
    # 48 V input strip
    "J5": [13.0, 4.2, 0],          # XT30, pads horizontal
    "F1": [27.6, 4.6, 0],          # MINI blade holder
    "C7": [42.6, 7.6, 0],          # 470 uF 63 V (12.5 mm)
    "C8": [56.0, 7.6, 0],
    "D4": [6.0, 12.6, 90],         # SMCJ51A rail clamp, left edge
    # actuator connectors (bottom edge)
    "J6": [21.6, 70.4, 0],
    "J7": [49.6, 70.4, 0],
    # logic
    "A1": [74.4, 19.6, 0],         # Teensy 3.2, USB at the top edge
    "J1": [96.2, 16.6, 270],
    "J2": [96.2, 38.4, 270],
    "J3": [96.2, 60.2, 270],
    "J4": [86.8, 76.0, 0],
    "U1": [70.8, 43.6, 0],         # L78M05 DPAK
    "R90": [64.4, 51.1, 90],       # PGND-GND star link (2512) on the power/logic boundary
    # gate drivers (PGND domain) between the channel columns and J6/J7
    "U8": [40.4, 60.8, 0],
    "C22": [40.7, 54.6, 0], "C23": [40.7, 56.6, 0],
    "U9": [12.6, 60.6, 0],
    "C24": [6.4, 58.6, 90], "C25": [6.4, 62.0, 90],
    "R41": [6.4, 51.0, 90, "B"], "R44": [6.4, 54.6, 90, "B"],   # B side: PGND pad lands in the PGND_B pour
    "R39": [6.4, 43.4, 90], "R42": [6.4, 47.0, 90],
    # isolation option (DNP) on the bottom side between the Teensy socket rows
    "PS1": [72.4, 14.0, 0, "B"],
    "U7": [78.9, 8.0, 90, "B"],
    "U6": [72.4, 30.4, 0, "B"],
    "R34": [78.9, 15.2, 90, "B"], "R37": [78.9, 18.8, 90, "B"], "R40": [78.9, 22.4, 90, "B"],
    "R43": [78.9, 26.0, 90, "B"], "R46": [78.9, 29.6, 90, "B"],
}
for i in range(4):
    cx = CX[i]
    fixed[TVS[i]] = [cx + 3.4, BUS + 5.6, 90]       # A (+48V) on top
    fixed[SLOW[i]] = [cx - 3.6, BUS + 5.0, 90]      # pad2 (+48V) on top
    fixed[FWD[i]] = [cx + 3.4, BUS + 15.6, 270]     # K (CL) on top, A (SW) below
    fixed[Q[i]] = [cx + 0.6, BUS + 24.6, 0]         # tab (D) right, G/S legs left
    fixed[ACS[i]] = [cx + 1.5, BUS + 32.4, 180]     # IP pins right: IP- top, IP+ bottom

regions = [
    {"name": "top_small", "rect": [19.6, 9.6, 11.0, 6.0], "gap": 0.5,
     "refs": ["C9", "C10", "R2", "D5", "R3"], "rot": {"C9": 0, "C10": 0}},
]
for i in range(4):
    cx = CX[i]
    regions.append({"name": f"gate{i}", "rect": [cx - 6.6, BUS + 9.0, 3.6, 8.0], "gap": 0.6, "dir": "v",
                    "refs": [RG[i], RGPD[i]], "default_rot": 90})
    regions.append({"name": f"sense{i}", "rect": [cx - 6.6, BUS + 29.0, 4.6, 12.0], "gap": 0.4, "dir": "v",
                    "refs": [CVCC[i], CFLT[i], RDIV1[i], RDIV2[i], CDIV[i]], "default_rot": 0})
regions += [
    # input conditioning column between the Teensy and the right-edge connectors
    {"name": "cond", "rect": [84.4, 1.2, 7.6, 68.6], "gap": 0.35, "dir": "v", "default_rot": 0, "rot": {"U4": 90, "U5": 90},
     "refs": ["R11", "R12", "R13", "C14", "D9", "R14", "R15", "R16", "C15", "D10",
              "R17", "R18", "R19", "C16", "D11", "R20", "R21", "R22", "C17", "D12",
              "R23", "R24", "R25", "C18", "D13", "R26", "R27", "R28", "C19", "D14",
              "R29", "R30", "C20", "R31", "R32", "C21", "R4", "C11", "U4", "U5"]},
    {"name": "pwr12", "rect": [77.0, 39.2, 7.2, 8.0], "gap": 0.4, "dir": "v",
     "refs": ["C1", "C2", "C3"]},
    {"name": "pwr12b", "rect": [66.8, 47.8, 17.6, 10.4], "gap": 0.5,
     "refs": ["D1", "D2", "C4", "C5", "D3", "F2", "C6", "R1", "C26"]},
    {"name": "can", "rect": [66.8, 58.6, 17.6, 9.6], "gap": 0.5,
     "refs": ["U2", "C12", "C13", "R5", "D90", "JP1", "R6"]},
    {"name": "ign", "rect": [64.8, 68.8, 16.4, 10.8], "gap": 0.5,
     "refs": ["U3", "R7", "R8", "D6", "R9", "D7", "R10", "D8"]},
    {"name": "drv", "rect": [25.6, 57.4, 6.8, 6.4], "gap": 0.4,
     "refs": ["R33", "R36", "R45", "R35", "R38", "R47"]},
    # isolation-option parts (all DNP) on the bottom side, under the socketed Teensy
]

# ------------------------------------------------------------------ hand-routed high-current paths
# point forms: "REF.PAD" | [x, y] | ["REF.PAD", y] (x of pad) | [x, "REF.PAD"] (y of pad)
routes = []
POWER_SYMBOL_NETS = {"GND", "+3V3", "+5V", "+12V", "+48V"}


def N(net):
    """KiCad net name: power-symbol nets are global, labels on the root sheet get a '/' prefix"""
    return net if net in POWER_SYMBOL_NETS else "/" + net


def r(net, pts, w=3.0, layer="F", vias=()):
    routes.append({"net": N(net), "w": w, "layer": layer, "pts": pts, "vias": list(vias)})


# ACS724 current leads. The IP pads are 1.95 x 0.6 mm at 1.27 mm pitch (same y in all four channels: IP- = pads
# 3/4 at y 50.0/48.7, IP+ = pads 1/2 at y 52.5/51.2). The leads are as wide as the pads are long; their round
# ends stop at the outer edge of pad 3 (SW) and pad 2 (COIL), so the two leads keep the pads' own 0.67 mm gap
# (HV clearance 0.5 mm). Before 2026-12 these were 0.8 mm stubs (5.9 mm long on SW_x).
ACS_LEAD_W = 1.95
ACS_LEAD_SW = 50.265 - ACS_LEAD_W / 2     # SW lead end: round end on pad 3's lower edge
ACS_LEAD_COIL = 50.935 + ACS_LEAD_W / 2   # COIL lead end: round end on pad 2's upper edge
COIL_NECK_W = 2.5                # COIL_x from y 57 to 54 (was 2.0 mm): 2.5 mm = IPC-2221 10 K width for 7.7 A, 2 oz

# 48 V input: XT30 -> fuse -> bus
r("+48V_IN", ["J5.1", ["J5.1", 8.05], ["F1.1", 8.05], "F1.1"], w=2.5)   # under J5.2, above C9/C10
r("+48V", ["F1.2", ["F1.2", BUS]], w=3.0)
r("+48V", [[3.2, BUS], [62.0, BUS]], w=3.0)                         # the bus
r("+48V", ["C7.1", ["C7.1", BUS]], w=3.0)
r("+48V", ["C8.1", ["C8.1", BUS]], w=3.0)
r("+48V", ["D4.1", ["D4.1", BUS]], w=2.0)
for i in range(4):
    r("+48V", [[TVS[i] + ".2", BUS], TVS[i] + ".2"], w=2.5)
    r("+48V", [[SLOW[i] + ".2", BUS], SLOW[i] + ".2"], w=1.2)
    r("CL_" + CH[i], [TVS[i] + ".1", FWD[i] + ".1"], w=2.5)
    r("CL_" + CH[i], [SLOW[i] + ".1", [SLOW[i] + ".1", FWD[i] + ".1"], FWD[i] + ".1"], w=1.2)
    r("SW_" + CH[i], [FWD[i] + ".2", [FWD[i] + ".2", Q[i] + ".2"], Q[i] + ".2"], w=2.5)
    # drain tab -> ACS IP- (pads 3, 4): 2.5 mm trunk, then a pad-length-wide (1.95 mm) lead onto pad 4 that
    # stops 0.5 mm short of IP+ pad 2 (HV clearance); 0.6 mm link pad 4 -> pad 3 (joined inside the package too)
    r("SW_" + CH[i], [Q[i] + ".2", [ACS[i] + ".4", Q[i] + ".2"]], w=2.5)
    r("SW_" + CH[i], [[ACS[i] + ".4", Q[i] + ".2"], [ACS[i] + ".4", ACS_LEAD_SW]], w=ACS_LEAD_W)
    r("SW_" + CH[i], [ACS[i] + ".4", ACS[i] + ".3"], w=0.6)
# +48V down-lead on the left edge to J6, J6 -> J7 on B.Cu along the bottom edge
r("+48V", [[3.2, BUS], [3.2, 65.6], ["J6.1", 65.6], "J6.1"], w=3.0)
r("+48V", ["J6.1", "J6.3"], w=3.0)
r("+48V", ["J6.3", ["J6.3", 78.0], ["J7.3", 78.0], "J7.3"], w=3.0, layer="B")
r("+48V", ["J7.3", "J7.1"], w=3.0, layer="B")
# coil returns: J6/J7 -> ACS IP+ (pads 1, 2)
COILPIN = ["J6.2", "J6.4", "J7.2", "J7.4"]
for i in range(4):
    a = ACS[i]
    if i % 2 == 0:      # top-row connector pin: up, then left to the ACS
        r("COIL_" + CH[i], [COILPIN[i], [COILPIN[i], 60.6], [a + ".1", 60.6], [a + ".1", 57.0]], w=3.0)
    else:               # bottom-row pin: down, right, up past the connector
        x = CX[i] + 5.5
        r("COIL_" + CH[i], [COILPIN[i], [COILPIN[i], 76.6], [x, 76.6], [x, 57.0]], w=3.0)
    r("COIL_" + CH[i], [[a + ".1", 57.0] if i % 2 == 0 else [CX[i] + 5.5, 57.0], [a + ".1", 54.0]], w=COIL_NECK_W)
    r("COIL_" + CH[i], [[a + ".1", 54.0], [a + ".1", ACS_LEAD_COIL]], w=ACS_LEAD_W)
    r("COIL_" + CH[i], [a + ".1", a + ".2"], w=0.6)

# PGND: MOSFET sources and capacitor returns stitched to the B.Cu pour
vias = []
for i in range(4):
    # source lead -> two stitching vias just outside the pad (no via-in-pad)
    r("PGND", [Q[i] + ".3", [CX[i] - 5.9, Q[i] + ".3"]], w=1.4, vias=[[CX[i] - 5.9, Q[i] + ".3"]])
    r("PGND", [[CX[i] - 5.9, Q[i] + ".3"], [CX[i] - 5.9, 43.3]], w=1.0, vias=[[CX[i] - 5.9, 43.3]])

# U9 PGND pin and decoupling: via to the B.Cu pour
r("PGND", ["C25.2", "U9.3"], w=0.6, vias=[[8.2, "C25.2"]])

netclasses = [
    {"name": "HV", "width": 0.8, "clearance": 0.5, "via": 1.0, "drill": 0.5,
     "nets": ["+48V", "/+48V_IN", "/PGND", "/COIL_*", "/SW_*", "/CL_*"]},
    {"name": "Power", "width": 0.4, "clearance": 0.2,
     "nets": ["+12V", "/+12V_IN", "+5V", "GND", "/VDRV", "/VIN_T32", "+3V3", "/+5V_SENS", "/DRV_OUT_*", "/G_*"]},
]

PWR_X = 63.6      # boundary between the 48 V power area and the logic area
zones = [
    {"name": "PGND_B", "net": N("PGND"), "layer": "B", "clearance": 0.5, "priority": 1,
     "poly": [[0.3, 0.3], [PWR_X, 0.3], [PWR_X, 62.0], [PWR_X - 1, 62.0], [PWR_X - 1, 75.0], [0.3, 75.0]]},
    {"name": "PGND_F", "net": N("PGND"), "layer": "F", "clearance": 0.5, "priority": 1,
     "poly": [[0.3, 0.3], [PWR_X, 0.3], [PWR_X, 47.0], [0.3, 47.0]]},
    {"name": "GND_F", "net": "GND", "layer": "F", "clearance": 0.4, "priority": 0,
     "poly": [[PWR_X, 0.3], [W - 0.3, 0.3], [W - 0.3, H - 0.3], [PWR_X, H - 0.3], [PWR_X, 59.2], [7.6, 59.2],
              [7.6, 47.4], [PWR_X, 47.4]]},
    {"name": "GND_B", "net": "GND", "layer": "B", "clearance": 0.3, "priority": 0,
     "poly": [[PWR_X + 0.6, 0.3], [W - 0.3, 0.3], [W - 0.3, H - 0.3], [PWR_X + 0.6, H - 0.3]]},
]

texts = [
    ["DI-MORA P2 GEAR-SHIFT CONTROLLER  R1-2026 (2026 reconstruction)", 50.0, 79.0, 0.9, "B.SilkS"],
    ["Team SHARK Racing / K.A.S. Kuruppuarachchi - 2 oz Cu", 50.0, 77.4, 0.9, "B.SilkS"],
    ["48V IN", 12.6, 9.0, 1.0],
    ["GEAR UP/DN", 21.6, 77.6, 1.0],
    ["CLUTCH (opt)", 49.6, 77.6, 1.0],
    ["HIGH VOLTAGE 48-80V", 46.0, 15.0, 1.0],
    ["CAN/12V", 92.0, 16.6, 0.9, "F.SilkS", 90],
    ["PADDLES", 92.0, 38.4, 0.9, "F.SilkS", 90],
    ["GEAR/N", 92.0, 60.2, 0.9, "F.SilkS", 90],
    ["IGN CUT", 86.8, 71.6, 0.9],
]

layout = dict(size=[W, H], corner=3.0, copper_oz=2, fixed=fixed, regions=regions, routes=routes, vias=vias,
              netclasses=netclasses, zones=zones, texts=texts)

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layout.json")
    with open(out, "w") as f:
        json.dump(layout, f, indent=1)
    print("wrote", out)
