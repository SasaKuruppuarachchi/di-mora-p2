"""Connector and route-node positions for the harness length estimate.

Frame: STEP frame of cad/step (mm). +X = vehicle LEFT (centreline X = 381), -Y = forward
(front bulkhead Y = -3116, main hoop Y = -1524), +Z = up (floor tubes Z = 711).

Every position is tagged:
  CAD  = centre (or top face) of the component's bounding box in harness/geometry/car_geometry.json
         (extracted from the exact STEP by tools/extract_geometry.py)
  EST  = 2026 estimate: the part is not in the 2018 CAD (suspension, sensors, fuel tank,
         radiator, switches), placed where an FS car of this layout normally has it.
"""
import json
import os

_G = json.load(open(os.path.join(os.path.dirname(__file__), "..", "geometry", "car_geometry.json")))
_C = _G["components"]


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
    ("MCB", "mcb_enclosure", "top"), ("ETC", "etc_box", "top"), ("GCU", "gear_controller", "centre"),
    ("DASH", "dash", "centre"), ("ESTOP", "dash_estop", "centre"), ("SWQR", "steering_quick_release", "centre"),
    ("COIL1", "ignition_coil_1", "top"), ("COIL2", "ignition_coil_2", "top"),
    ("STATOR", "alternator_wire", "centre"), ("GA", "gear_actuator", "centre"),
]:
    _add(k, _cad(key, face), "CAD " + key)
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
    "IAT": (565, -1300, 1250), "MAP": (500, -1320, 1250),
    "OILT": (245, -1140, 840), "OILP": (260, -1150, 860),
    "STARTER": (300, -1300, 1000), "ENG_GND": (382, -1440, 900),
    "GPOS": (540, -1200, 900), "NSW": (530, -1180, 880),
    "LAMBDA": (381, -1480, 720),
    "FPUMP": (381, -1480, 950),     # fuel tank between seat and engine
    "FAN": (-40, -1450, 950),       # radiator in the right side pod
    "BL": (381, -1500, 1300),       # brake light on the main-hoop bracing, centreline
    "LVMS": (50, -1560, 950), "SDB_SIDE": (50, -1560, 1100),   # right side of the main hoop
    "STR": (90, -1600, 900),        # starter relay next to the master switch
    "MF1": (200, -1795, 800),       # main fuse on a bracket behind the fuse box, above its top
    "INERTIA": (200, -1950, 740),
    "BOOST": (640, -1460, 1000),    # 12->48 V boost module next to the GCU (engine side of the firewall)
    "IBT": (536, -2110, 790),       # IBT-2 module beside the ETC box
    "CHGND": (330, -1900, 711),     # chassis bond point on the floor tube under the fuse box
    "TERM0": (300, -1930, 760),
    # corners: chassis-side connectors at the suspension pick-up boxes, uprights at the wheel centre.
    # wheelbase 1525 mm (FS minimum; front axle Y -2500 from the front suspension box, rear axle
    # at the diff Y -975), track 1200 mm front / 1160 mm rear (estimates).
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
    # the firewall (main-hoop plane, Y -1524) has ONE pass-through: a grommet on the centreline just
    # above the floor tubes. Every cable between the driver cell and the engine bay goes through it.
    "FW": (381, -1524, 800),
    "FWX": (381, -1480, 820),       # inline DTM connectors (XFW1, XEG) on the engine side of the grommet
    "MH_R": (60, -1540, 900),
    "ENG": (381, -1380, 1000), "ENG_TOP": (381, -1300, 1180),  # behind the coils
}
for k, p in NODES.items():
    _add(k, p, "route node")
