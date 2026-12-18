"""Connector and route-node positions for the harness length estimate.

Frame: STEP frame of the car CAD (mm; the CAD is kept private). +X = vehicle LEFT (centreline X = 381), -Y = forward
(front bulkhead Y = -3116, main hoop Y = -1524), +Z = up (floor tubes Z = 711).

Every position is tagged:
  CAD  = centre (or top face) of the component's bounding box in harness/geometry/car_geometry.json
         (extracted from the exact STEP by tools/extract_geometry.py)
  AUX  = 2026 powertrain-auxiliary layout (harness/geometry/powertrain_aux_2026.json): parts the 2026
         reconstruction adds or re-places (GCU and boost enclosures, clutch control unit, clutch actuator)
  EST  = 2026 estimate: the part is not in the 2018 CAD (suspension, sensors, fuel tank,
         radiator, switches), placed where an FS car of this layout normally has it.
"""
import json
import math
import os

_G = json.load(open(os.path.join(os.path.dirname(__file__), "..", "geometry", "car_geometry.json")))
_C = _G["components"]
_AUX = json.load(open(os.path.join(os.path.dirname(__file__), "..", "geometry", "powertrain_aux_2026.json")))["components"]


def _cad(key, face="centre"):
    c = _C[key]
    if face == "top":
        return (c["centre"][0], c["centre"][1], c["max"][2])
    return tuple(c["centre"])


LOC = {}


def _add(k, p, src):
    LOC[k] = (tuple(p), src)


# --- components in the 2018 CAD (Chassis_ColumnMount, Jan 2018) ---------------------------
for k, key, face in [
    ("BAT", "battery_box", "top"), ("FB", "fuse_box", "top"), ("ECU", "ecu", "top"),
    ("REC", "rectifier", "top"), ("IGN", "igniter", "top"), ("WBC", "wideband_controller", "top"),
    ("MCB", "mcb_enclosure", "top"), ("ETC", "etc_box", "top"),
    ("DASH", "dash", "centre"), ("ESTOP", "dash_estop", "centre"), ("SWQR", "steering_quick_release", "centre"),
    ("COIL1", "ignition_coil_1", "top"), ("COIL2", "ignition_coil_2", "top"),
    ("STATOR", "alternator_wire", "centre"), ("GA", "gear_actuator", "centre"),
]:
    _add(k, _cad(key, face), "CAD " + key)
# --- 2026 powertrain-auxiliary layout (harness/geometry/powertrain_aux_2026.json) -------------
for k, key, at in [("GCU", "gcu_2026", "-z"), ("BOOST", "boost_48v", "-x"), ("CCU", "ccu", "-x"),
                   ("CMOT", "clutch_motor_cap", "-y"), ("CPOS", "clutch_pos_sensor", "top")]:
    c = _AUX[key]
    p = list(c["centre"])
    if at == "top":
        p[2] = c["max"][2]
    elif at == "-y":
        p[1] = c["min"][1]
    elif at == "-x":                     # connectors on the inboard face
        p[0] = c["min"][0]
    elif at == "-z":                     # connectors on the underside
        p[2] = c["min"][2]
    _add(k, p, "AUX " + key)
pb = _C["pedal_box"]
_add("APPS", (318, -2935, 830), "CAD pedal box: 'Bosch TPS - 0 280 122 ...' bodies")
_add("BSE", (448, -2930, 780), "CAD pedal box: balance bar / master cylinders (sensor on the brake line tee, EST)")
_add("BOTS", (480, -2880, 860), "EST: on the pedal-box brake pedal, behind the balance bar")
_add("BLSW", (430, -2950, 760), "EST: hydraulic brake-light switch on the rear-circuit line at the pedal box")
_add("DRYSUMP", _cad("drysump_pump"), "CAD drysump_pump")

# --- estimated (not in the CAD) -----------------------------------------------------------
EST = {
    "TB": (650, -1420, 1200),       # DV-E5 at the intake inlet (intake bbox X 338-793, Y -1442..-1081)
    "INJ1": (456, -1330, 1120), "INJ2": (369, -1330, 1120),
    "CRANK": (590, -1250, 860), "CAM": (420, -1200, 1180), "CLT": (400, -1380, 1100),
    # iteration 8: the fuel tank (X 190-580, Y -1506..-1240, Z 1189-1310) took the old MAP / IAT places;
    # IAT on top of the duct between the restrictor and the plenum, MAP on top of the plenum right half
    "IAT": (605, -1290, 1270), "MAP": (490, -1170, 1282),
    "OILT": (245, -1140, 840), "OILP": (260, -1150, 860),
    "STARTER": (300, -1300, 1000),
    "ENG_GND": (260, -1330, 950),   # iteration 8: crankcase stud beside the starter (the old place, X 382 Z 900, is 3 mm from primary P1)
    "GPOS": (540, -1200, 900), "NSW": (530, -1180, 880),
    "LAMBDA": (381, -1480, 720),
    "FPUMP": (590, -1480, 1250),    # in-tank pump lead out of the fuel tank's outboard (+X) face, front corner (iteration 8 tank)
    "FAN": (60, -1790, 1010),       # fan lead out of the right side pod's inner wall (radiator + shroud in the pod, Y -2160..-1780)
    "BL": (455, -843, 957),         # brake light plug (DT06-2S pigtail) beside the lamp; lamp on the diff-mount strut behind the oil tank, centreline, lens Z 932-982 (FS 2018 T5.3)
    # right side of the main hoop, on a bracket outboard of the hoop leg, above the right side pod (pod top Z 1057)
    # and clear of the radiator hoses, which pass the hoop at X 10-76, Z 780-980
    # iteration 8: through the FW-D R cockpit-side liner (cut-out at the LVMS); the leads leave the back of the
    # switches on the inboard side of the liner
    "LVMS": (62, -1548, 1060), "SDB_SIDE": (62, -1548, 1160),
    "STR": (90, -1600, 900),        # starter relay next to the master switch
    "MF1": (200, -1795, 800),       # main fuse on a bracket behind the fuse box, above its top
    "INERTIA": (200, -1950, 740),
    "IBT": (536, -2110, 790),       # IBT-2 module beside the ETC box
    "CHGND": (330, -1900, 711),     # chassis bond point on the floor tube under the fuse box
    "TERM0": (300, -1930, 760),
    # corners (first estimate, superseded by geometry/corners3d.json below): chassis-side connectors at the
    # suspension pick-up boxes, uprights at the wheel centre.
    # (first estimate: 1525 mm wheelbase and 1200/1160 mm track; the 2026 suspension model has a 1637.8 mm
    # wheelbase, front axle Y -2561.5, rear axle Y -923.7)
    "XFL": (613, -2500, 830), "XFR": (150, -2500, 830), "XRL": (588, -1000, 800), "XRR": (175, -1000, 800),
    "UFL": (981, -2500, 900), "UFR": (-219, -2500, 900), "URL": (961, -975, 900), "URR": (-199, -975, 900),
    "DFL": (480, -2560, 1200), "DFR": (282, -2560, 1200), "DRL": (500, -1050, 1050), "DRR": (262, -1050, 1050),
}
for k, p in EST.items():
    _add(k, p, "EST")
for c in ("FL", "FR", "RL", "RR"):
    u = LOC["U" + c][0]
    s = 1 if u[0] > 381 else -1
    _add("WS" + c, (u[0] - s * 30, u[1], u[2] - 60), "EST: Hall sensor at the hub")
    _add("IR" + c, (u[0] - s * 60, u[1] - 80, u[2] + 40), "EST: IR sensor on the caliper bracket")
    _add("TT" + c, (u[0] - s * 250, u[1], u[2] + 150), "EST: Grid-EYE on the upper wishbone looking at the tread")

# --- corners from the 2026 suspension / upright model (geometry/corners3d.json) ----------------
# replaces the estimates above: wheel-sensor board connectors U1xx..U6xx on the board's inboard face
# (Uxx = board centre), speed-sensor lead connector WSxx, brake-disc IR head IRxx, Grid-EYE pod TTxx,
# damper-pot connector Dxx, chassis connector Xxx at the frame end of the upper-wishbone front leg
_C3 = os.path.join(os.path.dirname(__file__), "..", "geometry", "corners3d.json")
CORNERS3D = json.load(open(_C3))["corners"] if os.path.exists(_C3) else {}
for c, _k in CORNERS3D.items():
    for key, p in _k["loc"].items():
        _add(key, p, "2026 corner model (geometry/corners3d.json)")

# --- route nodes (harness runs along these frame tubes) -----------------------------------
NODES = {
    # electronics bay (under the seat, ahead of the main hoop); the harness runs over the boxes
    # (tops Z 736-803, battery 831) on standoffs at Z 815, clear of every box in the 3D model
    "EB": (330, -1850, 815),
    "RF_R": (175, -2245, 815), "RF_L": (590, -2245, 815),   # floor rails, crossing just ahead of the MCB / ETC
    "BB_L": (600, -1650, 815),      # left floor rail behind the battery box, on the way to the firewall grommet
    "FH_R": (205, -2320, 845), "FH_RU": (205, -2320, 1160), # inboard of the front-hoop side tube, right,
    # above the hoop's bottom cross tube (top Z 818)
    # to the pedal box: over the front-hoop bottom tube (left) and ahead of the pedal-tray crossmember
    # (Z 793-838) on either side of the steering rack (X 269-494, Z 803-875)
    "FH_L": (560, -2343, 840), "PED_L": (560, -2700, 850), "PED_R": (200, -2700, 850),
    "COL": (381, -2290, 1120),      # column bracket under the dash
    "DASH_T": (300, -2320, 1170),   # CAN1 tee behind the dash
    "PEDAL": (380, -2800, 870),     # over the pedal-tray crossmember (top Z 838)
    # the firewall (FW-A, main-hoop plane) has ONE pass-through: a grommet at X 225, Z 856 (iteration 8).
    # Every cable between the driver cell and the engine bay goes through it.
    "FW": (225, -1524, 856),
    "FWX": (225, -1425, 890),       # inline DTM XEG (GCU ignition cut to the ECU harness), engine side of the grommet
    "FWC": (225, -1600, 885),       # inline DTM XFW1 (chassis-front to rear-gear), cockpit side of the grommet
    "MH_R": (60, -1540, 900),
    "ENG": (381, -1380, 1000), "ENG_TOP": (381, -1300, 1180),  # behind the coils
}
for k, p in NODES.items():
    _add(k, p, "route node")


# --- steering column (final 2026 car) -----------------------------------------------------------
# Column axis fitted to the spline rod and the upper column stub; s along STEER_AX (forward, slightly down),
# s = 0 at STEER_C0 (the column-support housing, Part2), negative s toward the wheel. Parts that turn with the wheel
# (STEER_ROT) sweep +-141 deg: nothing static may come within 5 mm of that sweep. Clearances below, from the car mesh:
# rotating parts reach r 16.5 mm for s -40..60 (spline rod, column stub, bearing, UJ-B up to r 27 from s 43), the wheel
# mount r 41 (s -56..-40), the quick release r 52 (s -61..-56), the hub parts r 77 (s -80..-61), the grips r 128.
# The static column-support tube (Part2) wraps the column out to r 22.5 for s -24..36, the dash plate above it.
STEER_C0 = (381.26, -2309.14, 1150.56)
STEER_AX = (-0.0023, -0.9903, -0.1386)
STEER_ROT = ("Spline rod", "Wheel quick connector", "Steering wheel Mount", "Grip", "itr_1", "Spacer-1", "micro switch",
             "M3-1", "shifter cover", "Lever-1", "ic184", "IC184", "PB-2P-MPBS", "Steering upper column stub",
             "Steering front column bearing", "Steering UJ-B", "Steering upper yoke cross bolt")
STEER_SWEEP = 141.0     # deg, lock to lock / 2


def _unit(v):
    n = sum(x * x for x in v) ** 0.5
    return tuple(x / n for x in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


_AX = _unit(STEER_AX)
_E1 = _unit(_cross(_AX, (0.0, 0.0, 1.0)))
_E1 = _E1 if _E1[0] > 0 else tuple(-x for x in _E1)          # across the car, +X (left)
_E2 = _cross(_E1, _AX)
_E2 = _E2 if _E2[2] > 0 else tuple(-x for x in _E2)          # about up


def steer_point(s, r, phi):
    """Car-frame point at axial position s, radius r, angle phi (deg; 0 = +X side, 90 = up) about the column."""
    c, sn = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    return tuple(round(STEER_C0[i] + s * _AX[i] + r * (c * _E1[i] + sn * _E2[i]), 3) for i in range(3))


def steer_radial(phi):
    c, sn = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    return tuple(c * _E1[i] + sn * _E2[i] for i in range(3))


# XSW, the steering-wheel connector (iteration 8 close-out, O-34): on a bracket clamped to the static column-support
# tube, below and left of the column (phi -32 deg), 27-57 mm off the axis: 10 mm or more from the parts that turn,
# swept a full turn. The chassis-front half (C36 from the dash) is forward, its cable leaving forward; the
# steering-wheel half (the coiled lead) is aft, its cable leaving toward the wheel. The coiled lead then runs aft
# 75 mm off the axis (8.5 turns, 32 mm mean diameter, 6.6 mm pitch) to a cable gland in the wheel plate, below-left
# of the hub, on the wheel side of the quick release: to take the wheel off, unplug XSW and the coil comes away with the wheel.
# At lock (+-141 deg) the coil stretches from 61 to about 150 mm and winds partly round the hub.
XSW_PHI = -32.0
_er = steer_radial(XSW_PHI)
_et = _cross(_er, _AX)                                          # axes (AX, et, er): a proper rotation
_XSW_AXES = [list(_AX), list(_et), list(_er)]
_XSW_DIMS = [22.0, 16.0, 30.0]                                  # DTM 12: along the mating axis, across, radial
COLUMN3D = {
    "loc": {"SWCB": steer_point(38.0, 42.0, XSW_PHI),           # XSW chassis-front half: cable lead (forward)
            "SWCP": steer_point(-10.0, 42.0, XSW_PHI)},         # XSW steering-wheel half: coiled-lead exit (aft)
    "connectors": {
        "SWCB": {"centre": list(steer_point(25.0, 42.0, XSW_PHI)), "axes": _XSW_AXES, "dims": _XSW_DIMS,
                 "lead": list(steer_point(38.0, 42.0, XSW_PHI)), "what": "XSW DTM04-12PA on the column bracket"},
        "SWCP": {"centre": list(steer_point(3.0, 42.0, XSW_PHI)), "axes": _XSW_AXES, "dims": _XSW_DIMS,
                 "lead": list(steer_point(-10.0, 42.0, XSW_PHI)), "what": "XSW DTM06-12SA, coiled lead"}},
    "coil": {"harness": "steering-wheel", "cable": "SW1", "start": list(steer_point(-10.0, 42.0, XSW_PHI)),
             "axis": [list(steer_point(-22.0, 75.0, XSW_PHI)), list(steer_point(-78.0, 75.0, XSW_PHI))],
             "u": list(_er), "v": list(_et), "rc": 16.0, "turns": 8.5, "phase": 180.0,
             "tail": 14.0},                                      # to its gland, about 3 mm off the wheel plate (front s -96)
}
for _k, _p in COLUMN3D["loc"].items():
    _add(_k, _p, "steering column bracket (geometry.COLUMN3D)")
