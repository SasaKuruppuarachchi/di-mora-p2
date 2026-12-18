"""Dashboard PCB layout in PANEL coordinates (u, v), mm. 2026 reconstruction.

Dimension source (derivation in ../README.md, section 'Board outline and mounting'):
  the dash mesh of the 2018 CAD (TopPlate1 / BasePlate / Outer of Dash.SLDASM, Jan 2018; kept private) and the
  component envelopes of the vendor parts in the same assembly (cad_recovery Dash.glb).
  u = across the panel (+ = driver's right), 0 = the centre crease of the V-shaped panel.
  v = up the panel face, measured in the panel's mean plane (normal (0, -0.28, 0.96) in CAD axes).
Panel top edge (TopPlate1 front face):  v_top(u) = 162.1 - 0.097|u|          for |u| <= 57.5
                                        v_top(u) = 156.5 - 0.236(|u| - 57.5) for |u| >  57.5
Board top edge = v_top - 4.5 (3 mm Outer wall + 1.5 mm clearance).
"""


def v_top(u):
    a = abs(u)
    return 162.1 - 0.097 * a if a <= 57.5 else 156.5 - 0.236 * (a - 57.5)


def edge_top(u):
    return round(v_top(u) - 4.5, 1)


# Board outline (clockwise from bottom-left). Left part stops at v = 91 to clear the three
# panel micro push-buttons (CAD: u -108..-57, v 72..90.6); right part goes down to v = 84.
OUTLINE = [(-125.0, 91.0), (-52.0, 91.0), (-49.0, 84.0), (56.0, 84.0), (56.0, edge_top(56.0)),
           (0.0, edge_top(0.0)), (-57.5, edge_top(-57.5)), (-125.0, edge_top(-125.0))]

# M3 mounting holes (standoffs to the back of TopPlate1, lengths in README)
HOLES = {"H1": (-121.5, 97.0), "H2": (-121.5, 127.0), "H3": (-45.5, 88.5), "H4": (52.5, 88.0), "H5": (52.5, 148.5)}

# Front (driver side) displays, positioned on the CAD envelopes (centre of courtyard).
#  OLED:  CAD u -119.8..-46.8, v 87.7..129.9  -> here u -117..-46.3, v 93..136.2 (moved up 5.3 mm to
#         clear the micro push-buttons, which overlap the CAD OLED envelope by ~3 mm)
#  Gear:  CAD 25.8 x 35.1 (1 in class) at u -28.2..-2.5 -> here a 1.5 in SA15-11 (33.7 x 47.5) centred u -23
#  4-dig: CAD u 1.4..52.2, v 121.1..140.4             -> here the same (backpack incl. header strip)
FIXED = {
    "J7": dict(side="F", rot=0, at=(-81.65, 114.6)),
    "U4": dict(side="F", rule="gear_upright", at=(-23.0, 118.75)),
    "J8": dict(side="F", rot=0, at=(25.9, 131.2)),
    "D15": dict(side="F", rot=0, at=(9.0, 112.0)),       # WARN (red, 1206)
    "D16": dict(side="F", rot=0, at=(16.0, 112.0)),      # CAN (green)
    "Q5": dict(side="F", rot=0, at=(-2.8, 141.0)),       # ambient light sensor TEPT4400 (between gear and 4-digit)
    # back side
    "A1": dict(side="B", rule="usb_left", at=(-85.0, 116.5)),
    "J1": dict(side="B", rot=180, at=(46.0, 89.6)),      # CAN1 + 12 V
    "J4": dict(side="B", rot=180, at=(31.8, 89.6)),      # SDC sense
    "J3": dict(side="B", rot=180, at=(14.8, 89.6)),      # to GCU
    "J2": dict(side="B", rot=180, at=(-7.4, 91.2)),      # steering wheel 2x5
    "J5": dict(side="B", rot=180, at=(-72.0, 95.0)),     # panel JST-PH 7
    "J6": dict(side="B", rot=180, at=(-100.0, 95.0)),    # NeoPixel expansion JST-PH 3
}

# 8 shift-light LEDs on the front, straight row above the gear digit and the 4-digit display
LED_ROW = [(-38.5 + 11.0 * k, 149.0) for k in range(8)]
# their 100 nF caps (in chain order, C17..C24 in the schematic), on the back right behind each LED
LED_CAPS = ["C17", "C18", "C19", "C20", "C21", "C22", "C23", "C24"]

REGIONS = [
    dict(name="power", rect=(19.5, 95.5, 55.5, 121.0), gap=0.8,
         refs=["U1", "L1", "C10", "C1", "D2", "F1", "Q1", "D1", "R1", "C2", "C3", "C4", "R4", "R5", "C5", "C6",
               "R6", "R7", "C7", "C8", "C9", "C11"]),
    dict(name="can_sdc", rect=(1.0, 95.0, 19.0, 120.0), gap=0.8,
         refs=["U2", "R8", "C12", "C13", "D4", "JP1", "R9", "R51", "R52", "C36", "D14"]),
    dict(name="behind_4digit", rect=(1.0, 122.0, 50.5, 139.0), gap=0.8,
         refs=["D5", "R3", "R2", "D3", "TP1", "TP2", "TP4", "R10", "R11", "R12", "R13", "R14", "C14", "C15", "TP3", "U3", "C16", "R15", "R16", "F2",
               "R53", "R54", "C37", "R55", "C38", "R56", "Q6", "R57", "R58"]),
    dict(name="behind_gear", rect=(-38.0, 101.5, -8.5, 136.0), gap=0.8,
         refs=["U5", "R17", "R18", "R19", "R20", "R21", "R22", "R23", "R24", "Q2", "R25", "R26", "Q3", "R27"]),
    dict(name="wheel_taps", rect=(-52.5, 98.0, -39.0, 143.0), gap=0.7,
         refs=["U6", "R28", "R29", "C25", "R30", "R31", "C26", "R32", "R33", "C27", "R34", "R35", "C28"]),
    dict(name="wheel_buttons", rect=(-7.5, 96.0, 0.5, 120.0), gap=0.7,
         refs=["U7", "R36", "R37", "C29", "R38", "R39", "C30", "Q4", "R40"]),
    dict(name="panel", rect=(-116.0, 98.5, -55.0, 106.0), gap=0.7,
         refs=["U8", "R41", "R42", "C31", "R43", "R44", "C32", "R45", "R46", "C33", "R47", "R48", "C34",
               "R49", "R50", "C35"]),
]

TEXTS = [
    ("DI-MORA P2 DASHBOARD  R1-2026  (2026 reconstruction, not the 2018 board)", -86.0, 132.0, 1.0, "B"),
    ("Team SHARK Racing / K.A.S. Kuruppuarachchi", -86.0, 129.5, 1.0, "B"),
    ("J1 CAN1+12V", 46.0, 96.0, 0.8, "B"),
    ("J2 WHEEL", -7.4, 99.0, 0.8, "B"),
    ("J3 GCU", 14.8, 96.0, 0.8, "B"),
    ("J4 SDC", 31.8, 96.0, 0.8, "B"),
]

# Track widths, 1 oz outer copper, IPC-2221 external layer, 10 K rise (README "Current and track widths"):
# +5V and BUCK_SW carry up to 2.4 A (32 NeoPixels at full white) -> 1.0 mm minimum, 1.2 mm used;
# 12 V side 1.6 A worst case at 10 V -> 0.57 mm, 1.0 mm used; J6 output 1.44 A -> 0.5 mm, 1.0 mm used.
NETCLASSES = {
    "Power5": dict(width=1.2, via=1.0, drill=0.5, nets=["+5V", "/BUCK_SW"]),
    "Power": dict(width=1.0, via=1.0, drill=0.5,
                  nets=["+12V", "/+12V_IN", "/12V_F", "/+5V_EXT"]),
    "PowerSmall": dict(width=0.5, via=0.8, drill=0.4, nets=["+3V3", "/VIN_T35", "/GEAR_CA", "/+5V_SENS"]),
}
