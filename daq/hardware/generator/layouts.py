"""Board layouts for pcbgen.py: outline, placement, net classes, hand-routed copper (2026 design).

place: ref -> (cx, cy, rotation_deg[, side]) where (cx, cy) is the courtyard centre in mm from the
board's top-left corner (x right, y down).
Track widths: see ipc2221() and the README trace-width table.
"""
import math

pcbnew_B_SilkS = "B.SilkS"


def ipc2221(i_a, dt=10.0, oz=1.0, external=True):
    """IPC-2221 minimum trace width in mm for current i_a (A) and temperature rise dt (degC)."""
    k = 0.048 if external else 0.024
    area_mil2 = (i_a / (k * dt ** 0.44)) ** (1 / 0.725)
    return area_mil2 / (1.378 * oz) * 0.0254


def holes(w, h, inset=3.5):
    return {"H1": (inset, inset, 0), "H2": (w - inset, inset, 0),
            "H3": (inset, h - inset, 0), "H4": (w - inset, h - inset, 0)}


CAN = dict(width=0.3, dp_width=0.3, dp_gap=0.25, priority=1,
           descr="CAN differential pair. Uncontrolled impedance: runs are < 25 mm, far below "
                 "the critical length at 1 Mbit/s")
SIG = 0.25

# ----------------------------------------------------------------------------- wheel board
WHEEL = dict(
    title="Wheel Sensor Board (TSR_ES_WB, 2026 reconstruction)",
    size=(60.0, 45.0),
    place=dict(
        holes(60, 45),
        # harness connectors: sensors along the top edge, I2C/AIO on the right, CAN chain at the bottom
        J3=(15.9, 4.0, 0), J4=(30.5, 4.0, 0), J5=(45.2, 4.0, 0),
        J6=(56.6, 15.0, 90), J7=(56.6, 30.0, 90),
        J1=(16.5, 41.0, 180), J2=(34.0, 41.0, 180),
        # MCU, USB end towards the power stage (VIN next to the regulator)
        A1=(34.5, 22.5, 90),
        # 12 V protection, LC filter and LDO on the left
        C7=(4.2, 12.6, 90), U1=(3.3, 23.0, 90), L1=(4.2, 33.0, 90),
        C4=(11.9, 12.6, 90), C1=(11.9, 22.6, 90),
        D2=(10.1, 32.0, 90), D1=(14.3, 32.0, 90),
        C5=(19.5, 9.0, 0), C6=(19.5, 11.6, 0), C2=(19.5, 34.0, 0), C3=(24.6, 34.0, 0),
        C8=(24.4, 10.3, 90), D3=(28.0, 10.3, 90),
        # CAN transceiver between the MCU rows, next to the CAN connectors
        U2=(42.5, 25.0, 0), C11=(47.8, 25.0, 90), C12=(37.3, 25.0, 90), R3=(42.5, 20.2, 0),
        JP1=(45.0, 34.4, 0), R4=(49.6, 34.4, 0),
        # wheel speed conditioning (Hall on J3)
        R5=(32.0, 10.3, 90), R9=(23.4, 19.8, 90), C13=(26.2, 19.8, 90), U3=(29.6, 19.8, 90), C14=(33.0, 19.8, 90),
        # damper (J4) RC + clamp, 3.3VA supply
        R1=(35.6, 10.3, 90), C9=(38.6, 19.8, 90), D4=(48.6, 19.8, 0), R2=(24.2, 25.6, 0), C10=(30.2, 25.6, 0),
        # I2C pull-ups, AMG INT pull-up
        R6=(42.2, 10.3, 90), R7=(45.6, 10.3, 90), R8=(49.0, 10.3, 90),
        # ID jumpers + LEDs (visible, solderable)
        JP2=(19.6, 19.6, 90), JP3=(19.6, 25.4, 90),
        R10=(29.0, 34.4, 0), D5=(32.8, 34.4, 0), R11=(36.6, 34.4, 0), D6=(40.4, 34.4, 0),
    ),
    classes=dict(
        PWR=dict(width=0.6, nets=["/+12V_IN", "/12V_PROT", "+12V", "+5V", "/VIN_T32"],
                 descr="12 V harness feed (1.1 A daisy-chain), 5 V LDO output"),
        P3V3=dict(width=0.4, nets=["+3V3", "+3.3VA"], descr="3.3 V and 3.3 V analog (< 0.1 A)"),
        GND=dict(width=0.4, nets=["GND"], descr="ground (pours on both layers)"),
        CAN=dict(CAN, nets=["/CAN_H", "/CAN_L"]),
    ),
    texts=[("DI-MORA P2 wheel sensor board", 30.0, 18.0, 1.5, pcbnew_B_SilkS, True),
           ("Team SHARK Racing 2018 / layout 2026 R1", 30.0, 21.0, 1.0, pcbnew_B_SilkS),
           ("ID: none=FL ID0=FR ID1=RL both=RR", 30.0, 24.0, 1.0, pcbnew_B_SilkS),
           ("JP1 TERM: far-end node only", 30.0, 26.5, 1.0, pcbnew_B_SilkS)],
)


# ----------------------------------------------------------------------------- main board
# Plug-in modules sit 5-11 mm above the board on their sockets. Their bodies are drawn on F.Fab by
# their footprints (footprints.py, sizes from the vendor drawings) and may cover low SMD parts but
# not each other: XTend x 1.0-62.0 / y 7.5-44.5, GPS x 3.1-37.4 / y 45.3-70.7, BNO055 x 40.0-66.7 / y 45.5-65.8.
MAIN = dict(
    title="Main Control Board (TSR_ES_MB, 2026 reconstruction)",
    size=(100.0, 80.0),
    bodies=[("Teensy 3.6: USB at the top edge, microSD at the bottom end", 75.9, 8.0, 94.0, 70.3)],
    place=dict(
        holes(100, 80),
        # harness: CAN connectors on the top edge, J_PWR on the bottom edge
        J1=(17.5, 4.0, 0), J2=(37.0, 4.0, 0), J3=(50.5, 73.4, 90),
        # status LEDs along the top edge (visible with the lid off)
        R15=(49.5, 3.0, 0), D2=(49.5, 5.6, 0), R16=(55.0, 3.0, 0), D3=(55.0, 5.6, 0),
        R17=(60.5, 3.0, 0), D4=(60.5, 5.6, 0), R18=(66.0, 3.0, 0), D5=(66.0, 5.6, 0),
        # modules
        A1=(85.0, 39.2, 0), U3=(5.0, 26.0, 0), U4=(35.4, 58.0, 0), U5=(53.35, 55.65, 0),
        # CAN transceivers under the XTend, straight below their connectors
        U1=(17.5, 14.5, 0), C6=(23.6, 14.5, 90), R1=(12.0, 17.5, 90), JP1=(17.5, 20.0, 0), R2=(22.0, 20.0, 0),
        U2=(37.0, 14.5, 0), C7=(43.1, 14.5, 90), R3=(31.5, 17.5, 90), JP2=(37.0, 20.0, 0), R4=(41.5, 20.0, 0),
        # XTend support: bulk + HF decoupling at VCC, DO divider, SHDN pull-up
        C8=(12.5, 27.5, 90), C9=(9.0, 21.0, 90), R5=(9.6, 34.0, 90), R6=(12.4, 37.5, 0), R7=(16.4, 34.0, 90),
        # power input next to J_PWR
        C1=(66.8, 71.0, 0), C2=(66.0, 76.8, 0), C4=(73.8, 72.0, 90), F1=(32.0, 76.3, 0), C5=(25.0, 76.3, 90),
        C3=(64.0, 63.8, 90), D1=(85.0, 12.5, 90),
        # ADC dividers + ALT_CUT series resistor between the Teensy rows, next to A0..A2
        R8=(88.5, 36.0, 0), R9=(84.0, 33.5, 90), C10=(81.4, 33.5, 90),
        R10=(88.5, 41.0, 0), R11=(84.0, 41.0, 90), C11=(81.4, 41.0, 90),
        R12=(88.5, 46.0, 0), R13=(84.0, 48.5, 90), C12=(81.4, 48.5, 90),
        R14=(85.0, 60.0, 90),
    ),
    classes=dict(
        PWR=dict(width=0.6, nets=["+12V", "/12V_NODES", "+5V", "/VIN_T36"],
                 descr="12 V node supply (1.1 A PTC), 5 V (XTend 1 W TX ~0.8 A)"),
        P3V3=dict(width=0.4, nets=["+3V3"], descr="3.3 V (< 0.1 A)"),
        GND=dict(width=0.4, nets=["GND"], descr="ground (pours on both layers)"),
        CAN=dict(CAN, nets=["/CAN0_H", "/CAN0_L", "/CAN1_H", "/CAN1_L"]),
    ),
    texts=[("DI-MORA P2 main control board", 40.0, 30.0, 2.0, pcbnew_B_SilkS, True),
           ("Team SHARK Racing 2018 / layout 2026 R1", 40.0, 34.0, 1.2, pcbnew_B_SilkS),
           ("J1 CAN0 = ECU bus, J2 CAN1 = aux bus", 40.0, 37.0, 1.0, pcbnew_B_SilkS),
           ("CAN pins: 1 CANL 2 CANH 3 GND 4 +12V", 40.0, 39.0, 1.0, pcbnew_B_SilkS),
           ("JP1/JP2: 120R termination", 40.0, 41.0, 1.0, pcbnew_B_SilkS),
           ("CAN0", 17.5, 8.4, 1.0), ("CAN1", 37.0, 8.4, 1.0), ("J_PWR", 37.5, 73.4, 1.0)],
)


# ----------------------------------------------------------------------------- power board
def buck_routes(cx, cy, upper, lower):
    """Hand-routed LT3501 power pins. U3 is rotated 180 deg so pins 1-10 face +x.
    upper/lower: dict(vin, sw, ind, vout) net names of the channel on pins 10..7 / 1..4.
    The pins are 0.65 mm apart: each track leaves the pin at 0.4 mm and widens to 0.8 mm
    once it has room (necks are < 3 mm long)."""
    px = cx + 2.86
    r = []
    for sgn, ch in ((-1, upper), (1, lower)):
        def y(d):
            return cy + sgn * d
        r += [
            dict(net=ch["vin"], w=0.4, pts=[(px, y(2.92)), (cx + 3.5, y(2.92)), (cx + 3.5, y(3.5))]),          # VIN
            dict(net=ch["vin"], w=0.8, pts=[(cx + 3.5, y(3.5)), (cx + 3.5, y(6.0)), (cx + 3.3, y(6.52))]),
            dict(net=ch["sw"], w=0.4, pts=[(px, y(2.27)), (cx + 5.0, y(2.27)), (cx + 5.0, y(3.4))]),          # SW
            dict(net=ch["sw"], w=0.8, pts=[(cx + 5.0, y(3.4)), (cx + 5.0, y(7.5)), (cx + 9.0, y(8.23)),
                             (cx + 11.0, y(10.5)), (cx + 11.0, y(12.5))]),
            dict(net=ch["ind"], w=0.4, pts=[(px, y(1.62)), (cx + 6.8, y(1.62))]),                              # IND
            dict(net=ch["ind"], w=0.8, pts=[(cx + 6.8, y(1.62)), (cx + 8.3, y(2.5))]),
            dict(net=ch["vout"], w=0.4, pts=[(px, y(0.97)), (cx + 6.0, y(0.97))]),                              # VOUT
            dict(net=ch["vout"], w=0.4, pts=[(cx + 6.0, y(0.97)), (cx + 7.0, y(0.55))]),
            dict(net=ch["vout"], w=0.6, pts=[(cx + 7.0, y(0.55)), (cx + 12.6, y(0.55))]),
        ]
    return r


PU3 = (66.0, 33.0)
POWER = dict(
    title="Power Management Board (TSR_ES_MB_01_Pwr, 2026 reconstruction)",
    size=(100.0, 70.0),
    copper_oz=2,      # 2 oz (70 um) on both layers for the 30 A path: written into the stackup
    place=dict(
        holes(100, 70),
        # 30 A section on the left: XT60/XT30 with ground (pin 1, chamfered side) on the outside,
        # ACS713s in a column
        J2=(16.3, 10.0, 0), J1=(16.3, 26.0, 0), J3=(16.3, 56.0, 0),
        U1=(33.0, 12.5, 0), U2=(33.0, 33.0, 0),
        F1=(23.5, 41.5, 180), F2=(42.3, 41.5, 0),
        C3=(38.8, 10.6, 0), C1=(38.8, 13.6, 0), C4=(38.8, 31.1, 0), C2=(38.8, 34.0, 0),
        # reverse-polarity FET, TVS and 12 V LC filter along the bottom
        Q1=(53.2, 41.5, 180), R1=(53.2, 45.4, 0), D1=(61.6, 45.2, 0),   # D1 clear of the Q1 -> C6 path
        D2=(49.0, 49.8, 0), C5=(50.0, 58.0, 0), C6=(57.6, 48.2, 0), C7=(57.6, 50.8, 0),
        L1=(67.0, 57.5, 0), C8=(75.5, 51.2, 0), C10=(78.2, 58.6, 90),
        # LT3501: power pins face right, inductors / catch diodes / input caps hand-placed
        U3=(PU3[0], PU3[1], 180),
        L3=(75.0, 27.5, 270), L2=(75.0, 38.5, 90), D6=(75.0, 20.5, 180), D4=(75.0, 45.5, 180),
        C27=(69.3, 25.0, 90), C9=(69.3, 41.0, 270),
        C21=(63.5, 25.8, 0), D5=(58.9, 25.8, 0), C17=(63.5, 40.2, 0), D3=(58.9, 40.2, 0),
        C12=(60.0, 28.6, 0), R5=(60.0, 30.9, 0), R3=(60.0, 33.2, 0), R4=(60.0, 35.5, 0), C11=(60.0, 37.8, 0),
        C16=(56.2, 28.6, 0), C15=(56.2, 30.9, 0), R2=(56.2, 33.2, 0), C13=(56.2, 35.5, 0), C14=(56.2, 37.8, 0),
        R8=(52.5, 28.6, 0), R9=(52.5, 30.9, 0), R6=(52.5, 35.5, 0), R7=(52.5, 37.8, 0),
        # outputs: +5V (upper channel) and +3V3 (lower) next to J4
        C23=(79.8, 29.2, 90), C24=(79.8, 24.6, 90), C22=(84.6, 26.4, 90),
        C19=(79.8, 36.8, 90), C20=(79.8, 41.4, 90), C18=(84.6, 39.6, 90),
        J4=(94.4, 32.0, 0),
        # linear analog rails along the top edge
        U4=(50.0, 4.0, 0), U5=(63.0, 4.0, 0), C25=(50.0, 11.6, 0), C26=(63.0, 11.6, 0), J6=(75.5, 4.2, 0),
        R12=(83.0, 3.4, 0), D8=(87.6, 3.4, 0), R13=(83.0, 6.6, 0), D9=(87.6, 6.6, 0),
        # alternator relay driver
        J5=(95.5, 53.5, 90), Q2=(88.6, 53.5, 0), R10=(88.6, 49.8, 0), R11=(88.6, 57.2, 0), D7=(84.6, 54.0, 90),
    ),
    classes=dict(
        HC=dict(width=3.0, clearance=0.3, nets=["/ALT_IN", "/VBAT_RAW", "/VLOAD", "/ECU_12V"],
                descr="30 A battery / alternator / ECU paths: copper pours on both layers, hand-drawn"),
        P12=dict(width=1.4, nets=["/VFUSED", "/VPROT", "+12V"],
                 descr="12 V electronics branch after the 3 A fuse (IPC-2221: 1.37 mm at 3 A)"),
        BUCK=dict(width=0.5, nets=["/SW1", "/SW2", "/IND1", "/IND2"],
                  descr="LT3501 switch nodes: hand-routed 0.8 mm (0.4 mm necks at the pins)"),
        P5=dict(width=0.8, nets=["+5V", "+3V3"], descr="LT3501 outputs, 1.5 A design (0.53 mm)"),
        PA=dict(width=0.5, nets=["+5VA", "+3.3VA", "/RELAY_K"], descr="LDO rails, relay coil (< 0.3 A)"),
        GND=dict(width=0.5, nets=["GND"], descr="ground (pours on both layers)"),
    ),
    zones=[
        dict(net="GND", name="GND-HC", layers="FB", prio=6, via_pitch=2.6,
             poly=[(0.6, 7.8), (16.0, 7.8), (16.0, 60.5), (0.6, 60.5)]),
        dict(net="/ALT_IN", layers="FB", prio=6, via_pitch=2.6,
             poly=[(16.6, 0.9), (31.7, 0.9), (31.7, 12.45), (24.5, 12.45), (24.5, 13.8), (16.6, 13.8)]),
        dict(net="/VBAT_RAW", layers="FB", prio=6, via_pitch=2.6,
             poly=[(16.6, 14.4), (25.1, 14.4), (25.1, 13.05), (31.7, 13.05), (31.7, 32.7), (16.6, 32.7)]),
        dict(net="/VLOAD", layers="FB", prio=6, via_pitch=2.6,
             poly=[(25.1, 33.3), (32.4, 33.3), (32.4, 36.3), (39.4, 36.3), (39.4, 45.6), (25.1, 45.6)]),
        dict(net="/ECU_12V", layers="FB", prio=6, via_pitch=2.6,
             poly=[(16.6, 39.2), (24.5, 39.2), (24.5, 60.5), (16.6, 60.5)]),
    ],
    routes=buck_routes(PU3[0], PU3[1], dict(vin="+12V", sw="/SW2", ind="/IND2", vout="+5V"),
                       dict(vin="+12V", sw="/SW1", ind="/IND1", vout="+3V3")) + [
        # 3 A branch F2 -> Q1 -> TVS/caps -> L1 -> J4 hand-routed without vias: left to the autorouter,
        # these nets got single 0.3 mm vias in series (too small for 3 A). 0.8 mm = 3.4 A at 2 oz (IPC-2221).
        dict(net="/VFUSED", w=1.4, pts=[(47.26, 43.2), (48.96, 41.5), (51.3, 41.5)]),
        dict(net="/VFUSED", w=0.8, pts=[(51.3, 41.5), (52.26, 41.5)]),
        dict(net="/VPROT", w=1.4, pts=[(54.14, 40.55), (55.02, 40.55), (57.4, 42.93), (57.4, 46.92), (56.12, 48.2),
                                       (56.12, 50.8)]),
        dict(net="/VPROT", w=1.4, pts=[(46.85, 49.8), (48.97, 47.68), (55.61, 47.68), (56.12, 48.2)]),   # D2
        dict(net="/VPROT", w=1.4, pts=[(56.12, 50.8), (48.93, 58.0), (46.75, 58.0)]),                   # C5
        dict(net="/VPROT", w=1.4, pts=[(56.12, 50.8), (61.0, 55.68)]),                                  # L1
        # +12V trunk L1 -> C8/C10 -> D7/J5 on F.Cu; J5 -> J4 on B.Cu through their THT pads
        dict(net="+12V", w=1.4, pts=[(71.85, 57.5), (74.22, 57.5), (74.22, 57.87), (78.2, 61.85), (78.75, 61.85),
                                     (82.27, 58.33), (83.77, 59.83), (93.87, 59.83), (95.09, 58.62), (95.09, 55.0)]),
        dict(net="+12V", w=1.4, pts=[(82.27, 58.33), (84.6, 56.0)]),
        dict(net="+12V", w=1.4, pts=[(74.22, 57.5), (74.22, 51.53), (74.55, 51.2)]),
        dict(net="+12V", w=1.4, layer="B", pts=[(95.09, 55.0), (97.49, 52.6), (97.49, 28.74), (95.67, 26.92)]),
        # +5V output caps -> J4 pins 3/4 (the autorouter necked this to 0.15 mm)
        dict(net="+5V", w=0.8, pts=[(84.6, 29.1), (84.96, 29.46), (95.67, 29.46)]),
        # SHDN pull-up between the R5 / R3 pads (keeps the crowded U3 fan-out routable)
        dict(net="/LT_SHDN", w=0.25, pts=[(63.14, 32.68), (62.3, 32.68), (61.67, 32.05), (58.3, 32.05),
                                         (57.11, 33.2)]),
    ],
    # LT3501 exposed pad: thermal vias to the bottom ground pour
    vias=[("GND", PU3[0] + dx, PU3[1] + dy) for dx in (-0.7, 0.7) for dy in (-1.35, -0.45, 0.45, 1.35)],
    texts=[("DI-MORA P2 power management board", 62.0, 64.5, 1.5, pcbnew_B_SilkS, True),
           ("Team SHARK Racing 2018 / layout 2026 R1", 62.0, 67.0, 1.0, pcbnew_B_SilkS),
           ("ALT", 16.3, 3.2, 1.2, "F.SilkS", True), ("BATT", 6.0, 32.6, 1.2, "F.SilkS", True),
           ("ECU", 16.3, 62.4, 1.2, "F.SilkS", True), ("+", 20.0, 15.6, 1.2), ("+", 20.0, 31.6, 1.2),
           ("+", 18.8, 50.6, 1.2), ("MAIN", 94.0, 19.6, 1.0), ("RELAY", 95.5, 61.0, 1.0)],
)

BOARDS = {"wheel-sensor-board": WHEEL, "main-control-board": MAIN, "power-management-board": POWER}
