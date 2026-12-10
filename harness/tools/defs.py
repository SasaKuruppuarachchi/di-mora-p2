"""DI-MORA P2 wiring harness, 2026 reconstruction: harness definitions.

Edit this file, then run tools/build.sh. Every WireViz YAML in harness/wireviz/ is generated
from here (lengths come from the CAD positions in geometry.py).

Conventions
  * Connector designators that appear in two harnesses are one physical mating pair (or one
    shared stud). Both halves carry the same pin labels; check.py verifies this.
  * Pin labels are net names. On board connectors they are the board's own net names
    (from its connectors.yaml); check.py maps them to car-level names with nets.yaml.
  * Haltech Elite 1500 pins are real connector pins (A1-A34 on the 34-pin connector A, B1-B26 on
    the 26-pin connector B) from Haltech's "Elite 1500 Wiring Diagram" (document revision 3,
    1 Sep 2015, harness HT-140904). Fixed-function pins follow that diagram; the user-assignable
    inputs/outputs (AVI, SPI, DPO) follow its recommended allocation where it gives one, otherwise
    they are a 2026 choice that the ECU tune's I/O setup must match (see ECU_PINS below).
  * Yamaha MT-07 OEM couplers still use function names as pin IDs: map them with the MT-07
    service manual before crimping.

Colour code (WireViz IEC abbreviations)
  RD  +12 V from the main bus (after LVMS + MF1)     PK  +12 V switched by the shutdown relay K1 (ENG_RUN)
  OG  logic +12 V to nodes (12V_NODES, ETC/GCU/dash) BK  power / logic ground
  BN  ECU sensor ground (SENS_GND)                   VT  +5 V sensor supply   GY  +3.3 V
  YE  CAN high    GN  CAN low   (twisted pair)        BU  shutdown circuit (BUWH = segments after a device)
  WH  analogue signals (stripe = which)             TQ  switch / digital signals
  RDBK 48 V solenoid supply                          WHBK switched coil returns
"""
from model import Harness

AWG_NOTE = "Tefzel (ETFE) M22759/32 or TXL, 150 C"
DT = "Deutsch DT"
DTM = "Deutsch DTM"
MF = "Molex Micro-Fit 3.0"
HT_DIAG = "pins per Haltech Elite 1500 Wiring Diagram rev 3 (2015)"
# Yamaha 2014 MT07A (1XB) service manual, chapter 8 circuit diagrams and component checks (pages 8-1 to 8-141)
MT_SM = "Yamaha MT07A 2014 service manual"

H = {}

def tee(h, des, loc, labels=("CAN1_L", "CAN1_H", "GND", "12V_NODES")):
    """CAN backbone tee: one ultrasonic splice per conductor under one adhesive boot."""
    return h.conn(des, "Backbone tee", list(range(1, len(labels) + 1)), list(labels), loc,
                  subtype="%d splices under one adhesive heat-shrink boot" % len(labels))



def mf_rcpt(n):
    return ("43645-%02d00" % n) if n <= 12 else None


# =====================================================================================
# 1. MAIN (power distribution, electronics bay + engine-bay power)
# =====================================================================================
m = Harness("main", "Main power harness",
            "Battery, master switch, main fuse, fuse/relay box studs and FB-B, power board power "
            "connectors, alternator/rectifier, starter, fuel pump, fan, brake light, side shutdown button, inertia switch",
            "electronics bay (under the seat) and engine bay")
H["main"] = m
m.conn("BAT", "Battery terminals", ["+", "-"], ["BAT+", "GND"], "BAT", subtype="M6 ring lugs",
       mpn="Antigravity AG-801 (8-cell Li)", notes="2018 battery (TSR p.18)")
m.conn("LVMS", "LV master switch", ["IN", "OUT"], ["BAT+", "B+SW"], "LVMS", subtype="M8 studs",
       notes="rotary battery master switch, removable key, 100 A cont. / 500 A 10 s (2026 choice). Right side of the main hoop")
m.conn("MF1", "Main fuse holder", ["IN", "OUT"], ["B+SW", "B+MAIN"], "MF1", subtype="MIDI 50 A, M5 studs")
m.conn("STR", "Starter relay", ["B", "M", "C+", "C-"], ["B+SW", "STARTER", "STR_COIL", "GND"], "STR",
       subtype="M6 studs + 2-way coil plug", notes="Yamaha MT-07 OEM starter relay, combined with the main fuse (" + MT_SM + ", p. 8-7): B = battery (R), "
             "M = starter motor (B), coil + = R/W, coil - = L/W (the OEM bike grounds L/W through its starting-circuit "
             "cut-off relay)")
m.conn("STM", "Starter motor", ["+"], ["STARTER"], "STARTER", subtype="M6 stud")
m.conn("ENG_GND", "Engine ground stud", ["1"], ["GND"], "ENG_GND", subtype="M8 stud on the crankcase")
m.conn("CHGND", "Chassis bond", ["1"], ["GND"], "CHGND", subtype="M6 welded tab on a floor tube")
m.conn("FB_BPLUS", "Fuse box stud B+ IN", ["1"], ["B+MAIN"], "FB", subtype="M6 stud", board="fuse-relay-box", ref="S1")
m.conn("FB_GND", "Fuse box ground stud (star point)", ["1"], ["GND"], "FB", subtype="M6 stud", board="fuse-relay-box", ref="S2")
m.conn("FB_PB", "Fuse box stud F01 out", ["1"], ["VBAT_RAW"], "FB", subtype="M5 stud", board="fuse-relay-box", ref="S3")
m.conn("FB_ALTIN", "Fuse box stud ALT IN", ["1"], ["ALT_RAW"], "FB", subtype="M5 stud", board="fuse-relay-box", ref="S4")
m.conn("FB_ALTOUT", "Fuse box stud ALT OUT", ["1"], ["ALT_IN"], "FB", subtype="M5 stud", board="fuse-relay-box", ref="S5")
m.conn("FB_ENG", "Fuse box stud ENG bus IN", ["1"], ["ECU_12V"], "FB", subtype="M5 stud", board="fuse-relay-box", ref="S6")
FBB = ["FPUMP_12V", "GND", "FAN_12V", "GND", "BL_12V", "GND", "STR_COIL", "SDC_1", "SDC_3", "12VFIL", "RELAY_K", "GND"]
m.conn("FB-B", DT, list(range(1, 13)), FBB, "FB", subtype="DT06-12SB (plug, harness side)",
       mpn="DT06-12SB + W12S + 0462-201-16141", board="fuse-relay-box", ref="FB-B")
m.conn("PB_J1", "XT60", [1, 2], ["GND", "VBAT_RAW"], "MCB", subtype="XT60H-F", mpn="AMASS XT60H-F",
       board="power-management-board", ref="J1")
m.conn("PB_J2", "XT60", [1, 2], ["GND", "ALT_IN"], "MCB", subtype="XT60H-F", mpn="AMASS XT60H-F",
       board="power-management-board", ref="J2")
m.conn("PB_J3", "XT30", [1, 2], ["GND", "ECU_12V"], "MCB", subtype="XT30U-M", mpn="AMASS XT30U-M",
       board="power-management-board", ref="J3")
m.conn("PB_J5", MF, [1, 2], ["+12V", "RELAY_K"], "MCB", subtype="43645-0200 receptacle", mpn="43645-0200 + 43030-0001",
       board="power-management-board", ref="J5")
m.conn("REC_DC", "Regulator/rectifier DC", ["B+", "B-"], ["ALT_RAW", "GND"], "REC", subtype="OEM coupler",
       notes="MT-07 OEM regulator/rectifier (CAD 'rectifier'): B+ = R, B- = B (" + MT_SM + ", p. 8-13)")
m.conn("REC_AC", "Regulator/rectifier AC", ["U", "V", "W"], ["STATOR_U", "STATOR_V", "STATOR_W"], "REC",
       subtype="OEM coupler", notes="three white stator wires; the phases are interchangeable (" + MT_SM + ", p. 8-13)")
m.conn("STATOR", "Stator coupler", ["U", "V", "W"], ["STATOR_U", "STATOR_V", "STATOR_W"], "STATOR",
       subtype="OEM coupler (CAD 'AlternatorWire')",
       notes="3 x white, phases interchangeable; 0.128-0.192 ohm W-W (" + MT_SM + ", p. 8-136)")
m.conn("FP", DT, [1, 2], ["FPUMP_12V", "GND"], "FPUMP", subtype="DT06-2S", notes="fuel pump (in-tank, part not recorded)")
m.conn("FAN", DT, [1, 2], ["FAN_12V", "GND"], "FAN", subtype="DT06-2S", notes="radiator fan, ~8 A (estimate)")
m.conn("BL", DT, [1, 2], ["BL_12V", "GND"], "BL", subtype="DT06-2S", notes="LED brake light, red, centreline, ~0.5 A")
m.conn("SDB_SIDE", "Shutdown button (side)", ["11", "12"], ["SDC_1", "SDC_2"], "SDB_SIDE", subtype="NC contact block, 6.3 mm tabs",
       notes="push-pull or push-rotate red mushroom, 40 mm min.; right side of the main hoop next to the LVMS")
m.conn("INERTIA", "Inertia switch", ["C", "NC"], ["SDC_2", "SDC_3"], "INERTIA", subtype="DTM06-3S (pin 3 NO unused)",
       notes="resettable crash sensor (e.g. Sensata/Klixon type), mounted rigidly to the frame")
# battery / starter / main feed
m.cable("W01", 6, ["RD"], ["BAT", "EB", "LVMS"], current=150, circuit="starter (unfused, short, double-insulated)",
        notes="battery + to LVMS. Cranking current ~150 A peak; LVMS carries all battery current")
m.wire("BAT", ["+"], "W01", "LVMS", ["IN"])
m.cable("W02", 6, ["RD"], ["LVMS", "STR"], current=150, circuit="starter")
m.wire("LVMS", ["OUT"], "W02", "STR", ["B"])
m.cable("W03", 6, ["RD"], ["STR", "MH_R", "FW", "STARTER"], current=150, circuit="starter")
m.wire("STR", ["M"], "W03", "STM", ["+"])
m.cable("W04", 6, ["BK"], ["BAT", "EB", "FW", "ENG_GND"], current=150, circuit="starter return",
        notes="battery - to engine block: starter return")
m.wire("BAT", ["-"], "W04", "ENG_GND", ["1"])
m.cable("W05", 8, ["RD"], ["LVMS", "MF1"], current=40, circuit="MF1 50 A")
m.wire("LVMS", ["OUT"], "W05", "MF1", ["IN"])
m.cable("W06", 8, ["RD"], ["MF1", "FB"], current=40, circuit="MF1 50 A")
m.wire("MF1", ["OUT"], "W06", "FB_BPLUS", ["1"])
m.cable("W07", 8, ["BK"], ["BAT", "FB"], current=40, circuit="MF1 50 A", notes="battery - to the star ground stud")
m.wire("BAT", ["-"], "W07", "FB_GND", ["1"])
m.cable("W08", 10, ["BK"], ["FB", "EB", "CHGND"], current=0, circuit="bond", notes="frame bond (no load current)")
m.wire("FB_GND", ["1"], "W08", "CHGND", ["1"])
# power board
m.cable("W10", 12, ["RD", "BK"], ["FB", "EB", "RF_R", "MCB"], current=25, circuit="F01 30 A",
        type="2 wires, twisted", notes="battery node of the power board (charging + DAQ path)")
m.connect(("FB_PB", ["1"]), ("W10", [1]), ("PB_J1", [2]))
m.connect(("FB_GND", ["1"]), ("W10", [2]), ("PB_J1", [1]))
m.cable("W11", 12, ["RD", "BK"], ["FB", "EB", "RF_R", "MCB"], current=25, circuit="F_ALT 30 A",
        type="2 wires, twisted", notes="alternator output after K_ALT (NC) to the ALT_CURRENT sensor")
m.connect(("FB_ALTOUT", ["1"]), ("W11", [1]), ("PB_J2", [2]))
m.connect(("FB_GND", ["1"]), ("W11", [2]), ("PB_J2", [1]))
m.cable("W12", 14, ["RD", "BK"], ["FB", "EB", "RF_R", "MCB"], current=10, circuit="PB F1 15 A",
        type="2 wires, twisted", notes="ENG bus: power board J3 (measured by TOT_CURRENT) back to the fuse box")
m.connect(("PB_J3", [2]), ("W12", [1]), ("FB_ENG", ["1"]))
m.connect(("PB_J3", [1]), ("W12", [2]), ("FB_GND", ["1"]))
m.cable("W13", 20, ["OG", "TQ"], ["FB", "EB", "RF_R", "MCB"], current=0.25, circuit="PB internal",
        labels=["12VFIL", "RELAY_K"], notes="K_ALT coil, switched by the power board (ALT_CUT)")
m.connect(("PB_J5", [1, 2]), ("W13", [1, 2]), ("FB-B", [10, 11]))
# alternator
m.cable("W14", 12, ["RD", "BK"], ["REC", "FB"], current=25, circuit="F_ALT 30 A", type="2 wires, twisted")
m.connect(("REC_DC", ["B+"]), ("W14", [1]), ("FB_ALTIN", ["1"]))
m.connect(("REC_DC", ["B-"]), ("W14", [2]), ("FB_GND", ["1"]))
m.cable("W15", 12, ["YE", "YE", "YE"], ["STATOR", "FW", "EB", "REC"], current=17, circuit="stator (unfused AC)",
        notes="3-phase stator AC, ~30 A peak DC equivalent shared over 3 phases; 12 AWG since iteration 8 (1.5 m via the moved grommet, 14 AWG gave 4.1 % drop)")
m.wire("STATOR", ["U", "V", "W"], "W15", "REC_AC", ["U", "V", "W"])
# engine-bay loads from FB-B
m.cable("W16", 16, ["RD", "BK"], ["FB", "EB", "FW", "FPUMP"], current=5, circuit="F12 10 A", type="2 wires, twisted")
m.connect(("FB-B", [1, 2]), ("W16", [1, 2]), ("FP", [1, 2]))
m.cable("W17", 16, ["RD", "BK"], ["FB", "EB", "FAN"], current=8, circuit="F02 10 A", type="2 wires, twisted")
m.connect(("FB-B", [3, 4]), ("W17", [1, 2]), ("FAN", [1, 2]))
m.cable("W18", 20, ["RD", "BK"], ["FB", "EB", "FW", "BL"], current=0.5, circuit="F05 5 A", type="2 wires, twisted")
m.connect(("FB-B", [5, 6]), ("W18", [1, 2]), ("BL", [1, 2]))
m.cable("W19", 18, ["PK", "BK"], ["FB", "EB", "STR"], current=3, circuit="F16 5 A", type="2 wires, twisted",
        notes="starter relay coil, switched by K4 (dash start button)")
m.connect(("FB-B", [7, 12]), ("W19", [1, 2]), ("STR", ["C+", "C-"]))
# shutdown circuit, rear part: FB-B8 -> side button -> inertia switch -> FB-B9
m.cable("W20", 20, ["BU"], ["FB", "EB", "MH_R", "SDB_SIDE"], current=0.3, circuit="F06 3 A", labels=["SDC_1"])
m.connect(("FB-B", [8]), ("W20", [1]), ("SDB_SIDE", ["11"]))
m.cable("W21", 20, ["BUWH"], ["SDB_SIDE", "MH_R", "EB", "INERTIA"], current=0.3, circuit="F06 3 A", labels=["SDC_2"])
m.connect(("SDB_SIDE", ["12"]), ("W21", [1]), ("INERTIA", ["C"]))
m.cable("W22", 20, ["BUWH"], ["INERTIA", "FB"], current=0.3, circuit="F06 3 A", labels=["SDC_3"])
m.connect(("INERTIA", ["NC"]), ("W22", [1]), ("FB-B", [9]))


# =====================================================================================
# 2. ECU harness
# =====================================================================================
e = Harness("ecu", "ECU / engine harness",
            "Haltech Elite 1500 to engine sensors, injectors, igniter and coils, wideband controller, CAN0 to the "
            "main control board, fuse-box feed FB-A, TPS tap and ignition-cut inputs",
            "electronics bay, through the firewall grommet at the main hoop, engine bay")
H["ecu"] = e
# Haltech Elite 1500 pins used (Haltech Elite 1500 Wiring Diagram, doc. rev 3, 1 Sep 2015, harness HT-140904):
#   A10/A11 battery ground, A13 12 V ignition input, A26 injector power input ("required for the ECU to operate";
#   also the DBW/stepper supply and injector current return), B11 +12 V switched ECU supply, B14/B15/B16 signal
#   ground, A9 +5 V sensor supply, A19/A20 injector 1/2, A3/A4 ignition 1/2, B1 trigger (+), B2 home (+)
#   (B5/B6, trigger/home (-), stay isolated for Hall sensors), B23/B24 CAN H/L, A14 AVI10 (TPS) and A15 AVI9 (MAP)
#   and B3 AVI7 (air temp) and B4 AVI8 (coolant temp) and A24 DPO5 (fuel pump) per the diagram's recommended
#   allocation. 2026 choices among the spare user-definable I/O: A16 AVI2 oil pressure, B20 AVI5 oil temperature
#   (the diagram's own example), B19 DPO4 fan relay (the diagram's example), B7 SPI4 flat-shift switch input
#   (the Elite 1500 has no DPI; SPIs accept switch inputs). The tune's I/O assignment must match.
#   Not used: A25 DPO6 ECR output (the ECU supply is switched upstream by the LVMS/F11, not by an ECU relay).
ECU_PINS = ["B11", "A13", "A26", "A10", "A11", "B15", "B14", "A9", "A19", "A20", "A3", "A4", "B1", "B5",
            "A14", "A15", "A16", "B4", "B3", "B20", "A24", "B19", "B7", "B23", "B24"]
ECU_NETS = ["ECU_PWR", "ECU_PWR", "INJ_12V", "GND", "GND", "SENS_GND", "SENS_GND", "SENS_5V", "INJ1", "INJ2",
            "IGN1_TRIG", "IGN2_TRIG", "CRANK_SIG", "CRANK_NEG", "TPS1", "MAP_SIG", "OILP_SIG", "CLT_SIG", "IAT_SIG",
            "OILT_SIG", "FPUMP_RLY_K", "FAN_RLY_K", "IGNCUT", "CAN0_H", "CAN0_L"]
# function name -> pin, used below and by tools/fusebox.py
EP = {"PWR_12V": "B11", "IGN_IN": "A13", "INJ_PWR_IN": "A26", "PGND1": "A10", "PGND2": "A11", "SGND": "B15",
      "SGND_CRANK": "B14", "5V_REF": "A9", "INJ1": "A19", "INJ2": "A20", "IGN1": "A3", "IGN2": "A4",
      "TRIG": "B1", "TRIG_NEG": "B5", "AVI_TPS": "A14", "AVI_MAP": "A15", "AVI_OILP": "A16", "ATI_CLT": "B4",
      "ATI_IAT": "B3", "ATI_OILT": "B20", "DPO_FPUMP": "A24", "DPO_FAN": "B19", "SPI_FLATSHIFT": "B7",
      "CAN_H": "B23", "CAN_L": "B24"}
e.conn("ECU", "Haltech Elite 1500 (34-pin A + 26-pin B)", ECU_PINS, ECU_NETS, "ECU",
       subtype="connector A (34-way) + B (26-way), Haltech harness plugs", notes=HT_DIAG,
       board="haltech-elite-1500", ref="ECU")
FBA = ["ECU_PWR", "IGN_12V", "INJ_12V", "WB_12V", "FPUMP_RLY_K", "FAN_RLY_K", "GND", "GND"]
e.conn("FB-A", DT, list(range(1, 9)), FBA, "FB", subtype="DT06-08SA (plug)", mpn="DT06-08SA + W8S",
       board="fuse-relay-box", ref="FB-A")
e.conn("IGNR", "Haltech igniter (CAD 'HaltechIgnighter')", ["+12V", "GND", "IN1", "IN2", "OUT1", "OUT2"],
       ["IGN_12V", "GND", "IGN1_TRIG", "IGN2_TRIG", "COIL1_NEG", "COIL2_NEG"], "IGN",
       subtype="igniter connector",
       notes="igniter model not recorded in 2018: pin numbers to verify. If it is a Haltech HPI4 (HT-020032; Haltech HPI "
             "Quick Start Guide V1.2): inputs 14/15, outputs 1/2, ground 12/13/25/26 and no +12 V pin (coils fed directly)")
e.conn("WBC", "Wideband controller CAN connector (CAD 'HaltechWB')", [1, 2, 3, 4],
       ["WB_12V", "GND", "CAN0_H", "CAN0_L"], "WBC", subtype="DTM06-4S",
       notes="ASSUMED Haltech WB1-type CAN wideband on CAN0. Pins 1 +12V, 2 GND, 3 CAN H, 4 CAN L: Haltech's DTM-4 CAN "
             "port pinout (Elite CAN Communications sheet v1.0, Elite 1500 wiring diagram rev 3); the WB1 guide itself "
             "gives no pin table. If the 2018 unit had an analogue output, wire it to a spare AVI instead and drop the "
             "CAN0 stub")
e.conn("WBC_S", "Wideband controller sensor connector", ["IP", "VM", "H-", "H+", "IA", "UN"],
       ["LSU_IP", "LSU_VM", "LSU_H-", "LSU_H+", "LSU_IA", "LSU_UN"], "WBC",
       subtype="controller side", notes="use the controller's own sensor lead if supplied; listed for routing/length")
e.conn("LSU", "Bosch LSU 4.9 lambda sensor", [1, 2, 3, 4, 5, 6], ["LSU_IP", "LSU_VM", "LSU_H-", "LSU_H+", "LSU_IA", "LSU_UN"],
       "LAMBDA", subtype="Bosch 6-way (LSU 4.9)", notes="LSU 4.9 pinout 1 IP, 2 VM, 3 H-, 4 H+, 5 IA (trim R), 6 UN: verify against the Bosch data sheet")
e.conn("MB_J1", MF, [1, 2, 3, 4], ["CAN0_L", "CAN0_H", "GND", "12V_NODES"], "MCB", subtype="43645-0400 receptacle",
       mpn="43645-0400 + 43030-0001", board="main-control-board", ref="J1",
       notes="pin 4 (12V_NODES) not populated: the ECU and the wideband have their own supplies")
e.conn("TERM0", "CAN0 terminator", [1, 2], ["CAN0_H", "CAN0_L"], "TERM0", subtype="DTM04-2P with 120R 0.5 W potted inside",
       notes="end of CAN0. Remove if the ECU or the wideband has its own termination enabled: CANH-CANL must read 60 R with power off")
e.conn("INJ1", "Injector cyl. 1", [1, 2], ["INJ_12V", "INJ1"], "INJ1", subtype="OEM gray 2-way injector coupler",
       notes="OEM wires: R/L = supply, R/B = ECU low side; 12.0 ohm, no polarity (" + MT_SM + ", pp. 8-33, 8-141)")
e.conn("INJ2", "Injector cyl. 2", [1, 2], ["INJ_12V", "INJ2"], "INJ2", subtype="OEM gray 2-way injector coupler",
       notes="OEM wires: R/L = supply, G/B = ECU low side; 12.0 ohm, no polarity (" + MT_SM + ", pp. 8-33, 8-141)")
e.conn("COIL1", "Ignition coil cyl. 1", ["+", "-"], ["IGN_12V", "COIL1_NEG"], "COIL1", subtype="OEM black 2-way coil coupler",
       notes="OEM wires: + = R/B (shared by both coils), - = O; primary 1.19-1.61 ohm (" + MT_SM + ", pp. 8-1, 8-134)")
e.conn("COIL2", "Ignition coil cyl. 2", ["+", "-"], ["IGN_12V", "COIL2_NEG"], "COIL2", subtype="OEM black 2-way coil coupler",
       notes="OEM wires: + = R/B (shared by both coils), - = Gy/R; primary 1.19-1.61 ohm (" + MT_SM + ", pp. 8-1, 8-134)")
e.conn("CRANK", "Crank position sensor (VR pickup)", [1, 2], ["CRANK_SIG", "CRANK_NEG"], "CRANK",
       subtype="OEM 2-way coupler",
       notes="2-wire variable-reluctance pickup, 228-342 ohm: terminal 1 gray, terminal 2 black (" + MT_SM + ", p. 8-135). "
             "Gray to trigger (+) B1, black to trigger (-) B5; set the Haltech trigger to reluctor and check the polarity "
             "on the Haltech trigger scope. The 2017 notebook's 'Hall' crank sensor was wrong for the OEM part")
e.conn("CLT", "Coolant temperature (NTC)", [1, 2], ["CLT_SIG", "SENS_GND"], "CLT", subtype="OEM 2-way coupler",
       notes="NTC, no polarity; 2510-2780 ohm at 20 C (" + MT_SM + ", p. 8-138): calibrate the Haltech CLT input to it")
e.conn("IAT", "Intake air temperature (NTC)", [1, 2], ["IAT_SIG", "SENS_GND"], "IAT", subtype="DTM06-2S",
       notes="part not recorded in 2018")
e.conn("MAP", "MAP sensor 0-5 V", [1, 2, 3], ["SENS_5V", "MAP_SIG", "SENS_GND"], "MAP", subtype="DTM06-3S",
       notes="part not recorded in 2018. If the Elite 1500 internal MAP sensor is used, omit this leg and run a vacuum hose")
e.conn("OILT", "Oil temperature (NTC)", [1, 2], ["OILT_SIG", "SENS_GND"], "OILT", subtype="DTM06-2S", notes="at the dry-sump pump outlet")
e.conn("OILP", "Oil pressure 0-10 bar, 0.5-4.5 V", [1, 2, 3], ["SENS_5V", "OILP_SIG", "SENS_GND"], "OILP", subtype="DTM06-3S")
e.conn("XEA", DTM, [1, 2], ["TPS1", "SPARE"], "EB", subtype="DTM04-2P (receptacle in chassis-front)",
       notes="TPS1 tap from the ETC throttle-body lead (ECU AVI pull-up OFF)")
e.conn("XEG", DTM, [1, 2], ["IGNCUT", "SENS_GND"], "FWX", subtype="DTM06-2S (receptacle in rear-gear)",
       notes="GCU J4 opto output: collector to the ECU flat-shift input (SPI4, B7), emitter to sensor ground")
for s, lab, loc in [("S_SGND", "SENS_GND", "ENG"), ("S_5V", "SENS_5V", "ENG"), ("S_IGN", "IGN_12V", "IGN"), ("S_C0H", "CAN0_H", "EB"), ("S_C0L", "CAN0_L", "EB"),
                    ("S_C0H2", "CAN0_H", "WBC"), ("S_C0L2", "CAN0_L", "WBC"), ("S_GNDE", "GND", "EB")]:
    e.splice(s, lab, loc)
e.conn("FB_GND", "Fuse box ground stud (star point)", ["1"], ["GND"], "FB", subtype="M6 stud", board="fuse-relay-box", ref="S2")
# power and grounds
e.splice("S_EPWR", "ECU_PWR", "ECU", notes="ECU supply split to B11 and A13 at the ECU")
e.splice("S_INJP", "INJ_12V", "FB", notes="INJ_12V split at the fuse box: injectors and ECU pin A26")
e.cable("E01", 18, ["RD"], ["FB", "ECU"], labels=["ECU_PWR"], current=1.0, circuit="F11 5 A")
e.connect(("FB-A", [1]), ("E01", [1]), ("S_EPWR", [1]))
e.cable("E30", 20, ["RD", "RD"], ["ECU"], fixed=0.15, labels=["ECU_PWR", "ECU_PWR"], current=1.0, circuit="F11 5 A",
        notes="B11 +12 V switched ECU supply, A13 12 V ignition input")
e.connect(("S_EPWR", [1]), ("E30", [1]), ("ECU", [EP["PWR_12V"]]))
e.connect(("S_EPWR", [1]), ("E30", [2]), ("ECU", [EP["IGN_IN"]]))
e.cable("E31", 20, ["PK"], ["FB"], fixed=0.1, labels=["INJ_12V"], current=2, circuit="F14 5 A")
e.connect(("FB-A", [3]), ("E31", [1]), ("S_INJP", [1]))
e.cable("E32", 20, ["PK"], ["FB", "ECU"], labels=["INJ_12V"], current=0.5, circuit="F14 5 A",
        notes="ECU injector power input A26: required for the ECU to operate (Haltech)")
e.connect(("S_INJP", [1]), ("E32", [1]), ("ECU", [EP["INJ_PWR_IN"]]))
e.cable("E27", 22, ["TQ", "TQWH"], ["FB", "ECU"], labels=["FPUMP_RLY_K", "FAN_RLY_K"], current=0.2,
        circuit="F16 5 A (relay coils)", notes="K2/K3 coil low sides, switched by ECU outputs")
e.connect(("FB-A", [5, 6]), ("E27", [1, 2]), ("ECU", [EP["DPO_FPUMP"], EP["DPO_FAN"]]))
e.cable("E02", 16, ["BK", "BK"], ["FB", "ECU"], current=2, circuit="ECU ground", labels=["GND", "GND"])
e.connect(("FB_GND", ["1"]), ("E02", [1]), ("ECU", [EP["PGND1"]]))
e.connect(("FB_GND", ["1"]), ("E02", [2]), ("ECU", [EP["PGND2"]]))
e.cable("E03", 18, ["BK", "BK"], ["FB", "EB"], current=2, circuit="FB-A GND", labels=["GND", "GND"])
e.connect(("FB-A", [7]), ("E03", [1]), ("S_GNDE", [1]))
e.connect(("FB-A", [8]), ("E03", [2]), ("S_GNDE", [1]))
e.cable("E04", 18, ["BK", "BK"], ["EB", "IGN", "WBC"], current=2, circuit="FB-A GND", labels=["GND", "GND"])
e.connect(("S_GNDE", [1]), ("E04", [1]), ("IGNR", ["GND"]))
e.connect(("S_GNDE", [1]), ("E04", [2]), ("WBC", [2]))
e.cable("E28", 20, ["PK"], ["FB", "EB", "WBC"], labels=["WB_12V"], current=2.5, circuit="F15 5 A")
e.connect(("FB-A", [4]), ("E28", [1]), ("WBC", [1]))
# ignition: FB-A2 -> S_IGN at the igniter -> igniter + coils
e.cable("E05", 18, ["PK"], ["FB", "EB", "IGN"], labels=["IGN_12V"], current=4, circuit="F13 10 A")
e.connect(("FB-A", [2]), ("E05", [1]), ("S_IGN", [1]))
e.cable("E29", 18, ["PK"], ["IGN"], fixed=0.15, labels=["IGN_12V"], current=0.5, circuit="F13 10 A")
e.connect(("S_IGN", [1]), ("E29", [1]), ("IGNR", ["+12V"]))
e.cable("E06", 22, ["WHRD", "WHGN"], ["ECU", "IGN"], labels=["IGN1_TRIG", "IGN2_TRIG"])
e.connect(("ECU", [EP["IGN1"], EP["IGN2"]]), ("E06", [1, 2]), ("IGNR", ["IN1", "IN2"]))
e.cable("E07", 16, ["PK", "WHRD", "WHGN"], ["IGN", "EB", "FW", "ENG_TOP", "COIL1"], current=4, circuit="F13 10 A",
        labels=["IGN_12V", "COIL1_NEG", "COIL2_NEG"], notes="coil primaries; keep 100 mm away from sensor leads")
e.connect(("S_IGN", [1]), ("E07", [1]), ("COIL1", ["+"]))
e.connect(("IGNR", ["OUT1"]), ("E07", [2]), ("COIL1", ["-"]))
e.connect(("IGNR", ["OUT2"]), ("E07", [3]), ("COIL2", ["-"]))
e.cable("E08", 18, ["PK"], ["COIL1", "COIL2"], fixed=0.25, labels=["IGN_12V"], current=2, circuit="F13 10 A")
e.connect(("COIL1", ["+"]), ("E08", [1]), ("COIL2", ["+"]))
# injectors
e.cable("E09", 18, ["PK", "WHBU", "WHVT"], ["FB", "EB", "FW", "ENG_TOP"], labels=["INJ_12V", "INJ1", "INJ2"],
        current=2, circuit="F14 5 A")
e.connect(("S_INJP", [1]), ("E09", [1]), ("INJ1", [1]))
e.connect(("ECU", [EP["INJ1"]]), ("E09", [2]), ("INJ1", [2]))
e.connect(("ECU", [EP["INJ2"]]), ("E09", [3]), ("INJ2", [2]))
e.cable("E10", 20, ["PK"], ["INJ1", "INJ2"], fixed=0.2, labels=["INJ_12V"], current=1, circuit="F14 5 A")
e.connect(("INJ1", [1]), ("E10", [1]), ("INJ2", [1]))
# triggers (shielded, shield to SGND at the ECU end only)
e.cable("E11", 22, ["WH", "BK"], ["ECU", "EB", "FW", "ENG", "CRANK"], shield=True, twisted=True,
        type="2-core twisted, screened", labels=["CRANK_SIG", "CRANK_NEG"], notes="screen grounded at the ECU end only")
e.connect(("ECU", [EP["TRIG"], EP["TRIG_NEG"]]), ("E11", [1, 2]), ("CRANK", [1, 2]))
e.connect(("ECU", [EP["SGND_CRANK"]]), ("E11", ["s"]))
# The MT-07 has no cam / cylinder identification sensor (the 2014 service manual lists none): the Haltech
# home input B2 is unused and the tune runs crank-only (wasted spark, batch or semi-sequential injection).
# analogue sensors via splices at the engine
e.cable("E13", 22, ["VT", "BN", "WHOG", "WHYE", "WHBN", "WHGY", "WHPK"], ["ECU", "EB", "FW", "ENG"],
        labels=["SENS_5V", "SENS_GND", "MAP_SIG", "OILP_SIG", "CLT_SIG", "IAT_SIG", "OILT_SIG"],
        notes="engine sensor trunk to the splice point at the front of the engine")
e.connect(("ECU", [EP["5V_REF"]]), ("E13", [1]), ("S_5V", [1]))
e.connect(("ECU", [EP["SGND"]]), ("E13", [2]), ("S_SGND", [1]))
e.cable("E14", 22, ["VT", "WHOG", "BN"], ["ENG", "MAP"], labels=["SENS_5V", "MAP_SIG", "SENS_GND"])
e.cable("E15", 22, ["VT", "WHYE", "BN"], ["ENG", "OILP"], labels=["SENS_5V", "OILP_SIG", "SENS_GND"])
e.cable("E16", 22, ["WHBN", "BN"], ["ENG", "CLT"], labels=["CLT_SIG", "SENS_GND"])
e.cable("E17", 22, ["WHGY", "BN"], ["ENG", "IAT"], labels=["IAT_SIG", "SENS_GND"])
e.cable("E18", 22, ["WHPK", "BN"], ["ENG", "OILT"], labels=["OILT_SIG", "SENS_GND"])
for cab, dest, sig_w, ecu_pin, pins in [("E14", "MAP", 3, "AVI_MAP", [1, 2, 3]), ("E15", "OILP", 4, "AVI_OILP", [1, 2, 3])]:
    e.connect(("S_5V", [1]), (cab, [1]), (dest, [pins[0]]))
    e.connect(("S_SGND", [1]), (cab, [3]), (dest, [pins[2]]))
for cab, dest in [("E16", "CLT"), ("E17", "IAT"), ("E18", "OILT")]:
    e.connect(("S_SGND", [1]), (cab, [2]), (dest, [2]))
# signal wires: ECU -> E13 -> splice-less pass to the E14..E18 leg (one continuous wire, drawn as two)
for w13, ecu_pin, cab, wc, dest, dpin in [(3, "AVI_MAP", "E14", 2, "MAP", 2), (4, "AVI_OILP", "E15", 2, "OILP", 2),
                                          (5, "ATI_CLT", "E16", 1, "CLT", 1), (6, "ATI_IAT", "E17", 1, "IAT", 1),
                                          (7, "ATI_OILT", "E18", 1, "OILT", 1)]:
    sp = "S_" + dest
    e.splice(sp, ECU_NETS[ECU_PINS.index(EP[ecu_pin])], "ENG", notes="in-line butt splice where the trunk breaks out")
    e.connect(("ECU", [EP[ecu_pin]]), ("E13", [w13]), (sp, [1]))
    e.connect((sp, [1]), (cab, [wc]), (dest, [dpin]))
# TPS tap and ignition cut
e.cable("E19", 22, ["WHTQ"], ["EB", "ECU"], labels=["TPS1"])
e.connect(("XEA", [1]), ("E19", [1]), ("ECU", [EP["AVI_TPS"]]))
e.cable("E20", 22, ["TQ", "BN"], ["FWX", "FW", "EB", "ECU"], labels=["IGNCUT", "SENS_GND"], twisted=True)
e.connect(("XEG", [1, 2]), ("E20", [1, 2]), ("ECU", [EP["SPI_FLATSHIFT"], EP["SGND"]]))
# CAN0: MB J1 -> ECU tap -> wideband tap -> terminator
e.cable("E21", 22, ["GN", "YE"], ["MCB", "RF_R", "EB"], labels=["CAN0_L", "CAN0_H"], twisted=True,
        type="twisted pair, 22 AWG, 40 twists/m", notes="CAN0 backbone, MB end (120R on MB JP1)")
e.connect(("MB_J1", [1]), ("E21", [1]), ("S_C0L", [1]))
e.connect(("MB_J1", [2]), ("E21", [2]), ("S_C0H", [1]))
e.cable("E22", 22, ["GN", "YE"], ["EB", "ECU"], fixed=0.15, labels=["CAN0_L", "CAN0_H"], twisted=True,
        type="twisted pair (stub)", notes="ECU stub <= 0.3 m")
e.connect(("S_C0L", [1]), ("E22", [1]), ("ECU", [EP["CAN_L"]]))
e.connect(("S_C0H", [1]), ("E22", [2]), ("ECU", [EP["CAN_H"]]))
e.cable("E23", 22, ["GN", "YE"], ["EB", "WBC"], labels=["CAN0_L", "CAN0_H"], twisted=True, type="twisted pair, backbone")
e.connect(("S_C0L", [1]), ("E23", [1]), ("S_C0L2", [1]))
e.connect(("S_C0H", [1]), ("E23", [2]), ("S_C0H2", [1]))
e.cable("E24", 22, ["GN", "YE"], ["WBC"], fixed=0.15, labels=["CAN0_L", "CAN0_H"], twisted=True, type="twisted pair (stub)")
e.connect(("S_C0L2", [1]), ("E24", [1]), ("WBC", [4]))
e.connect(("S_C0H2", [1]), ("E24", [2]), ("WBC", [3]))
e.cable("E25", 22, ["GN", "YE"], ["WBC", "TERM0"], labels=["CAN0_L", "CAN0_H"], twisted=True, type="twisted pair, backbone end")
e.connect(("S_C0L2", [1]), ("E25", [1]), ("TERM0", [2]))
e.connect(("S_C0H2", [1]), ("E25", [2]), ("TERM0", [1]))
e.terminations += [("CAN0", "main-control-board JP1"), ("CAN0", "TERM0")]
# wideband sensor lead
e.cable("E26", 20, ["RD", "YE", "WH", "GY", "GN", "BK"], ["WBC", "EB", "FW", "LAMBDA"], shield=True,
        type="6-core screened (sensor extension)", labels=["LSU_IP", "LSU_VM", "LSU_H-", "LSU_H+", "LSU_IA", "LSU_UN"],
        current=2.5, circuit="F15 5 A (heater)", notes="screen to controller ground only. Keep away from coil leads")
e.wire("WBC_S", ["IP", "VM", "H-", "H+", "IA", "UN"], "E26", "LSU", [1, 2, 3, 4, 5, 6])
e.connect(("WBC_S", ["VM"]), ("E26", ["s"]))


# =====================================================================================
# 3. CHASSIS FRONT (cockpit, pedal box, dash, MCB, ETC, front of CAN1)
# =====================================================================================
c = Harness("chassis-front", "Chassis front / dash harness",
            "Main control board CAN1, MB-PB ribbon, ETC + BSPD board and IBT-2, pedal box sensors and switches, "
            "dash, E-stop, start button, front of the CAN1 backbone with the FL/FR corner connectors, "
            "throttle-body lead, fuse box FB-C, firewall connector XFW1 to the rear harness",
            "cockpit floor, front-hoop side tube, pedal box, dash")
H["chassis-front"] = c
FBC = ["SDC_3", "SDC_6", "ETC_12V", "GND", "IBT_12V", "GND", "DASH_12V", "GND", "BL_FEED", "BL_RET", "START_FEED", "START_RET"]
c.conn("FB-C", DT, list(range(1, 13)), FBC, "FB", subtype="DT06-12SC (plug)", mpn="DT06-12SC + W12S",
       board="fuse-relay-box", ref="FB-C")
c.conn("MB_J2", MF, [1, 2, 3, 4], ["CAN1_L", "CAN1_H", "GND", "12V_NODES"], "MCB", subtype="43645-0400 receptacle",
       mpn="43645-0400 + 43030-0001", board="main-control-board", ref="J2")
c.conn("MB_J3", "IDC socket 2x5", list(range(1, 11)),
       ["+12V", "+12V", "+5V", "+5V", "+3V3", "GND", "GND", "ALT_CURRENT", "TOT_CURRENT", "ALT_CUT"], "MCB",
       subtype="3M 89110-0101", board="main-control-board", ref="J3")
c.conn("PB_J4", "IDC socket 2x5", list(range(1, 11)),
       ["+12V", "+12V", "+5V", "+5V", "+3V3", "GND", "GND", "ALT_CURRENT", "TOT_CURRENT", "ALT_CUT"], "MCB",
       subtype="3M 89110-0101", board="power-management-board", ref="J4")
c.cable("C01", 28, ["GY"] * 10, ["MCB"], fixed=0.10, type="10-way 1.27 mm flat ribbon",
        notes="inside the MCB enclosure, straight through pin n to pin n")
c.wire("PB_J4", list(range(1, 11)), "C01", "MB_J3", list(range(1, 11)))
# ETC board
c.conn("ETC_J1", MF, [1, 2, 3, 4], ["CAN_L", "CAN_H", "GND", "+12V_IN"], "ETC", subtype="43645-0400",
       mpn="43645-0400 + 43030-0001", board="etc-bspd-2026", ref="J1")
c.conn("ETC_J2", MF, [1, 2, 3, 4, 5, 6], ["+5V_SA", "APPS1", "GND", "+5V_SB", "APPS2", "GND"], "ETC",
       subtype="43645-0600", mpn="43645-0600 + 43030-0001", board="etc-bspd-2026", ref="J2")
c.conn("ETC_J3", MF, [1, 2, 3], ["+5V_SA", "BSE", "GND"], "ETC", subtype="43645-0300",
       mpn="43645-0300 + 43030-0001", board="etc-bspd-2026", ref="J3")
c.conn("ETC_J4", MF, [1, 2, 3, 4], ["+5V_SB", "TPS1", "TPS2", "GND"], "ETC", subtype="43645-0400",
       mpn="43645-0400 + 43030-0001", board="etc-bspd-2026", ref="J4")
c.conn("ETC_J5", MF, [1, 2, 3, 4, 5, 6, 7, 8], ["RPWM", "LPWM", "R_EN", "L_EN", "R_IS", "L_IS", "+5V", "GND"], "ETC",
       subtype="43025-0800", mpn="43025-0800 + 43030-0001", board="etc-bspd-2026", ref="J5")
c.conn("ETC_J6", MF, [1, 2], ["SDC_IN", "SDC_OUT"], "ETC", subtype="43645-0200 (18 AWG crimps 43030-0007)",
       mpn="43645-0200 + 43030-0007", board="etc-bspd-2026", ref="J6")
c.conn("IBT_LOGIC", "IBT-2 logic header", [1, 2, 3, 4, 5, 6, 7, 8], ["RPWM", "LPWM", "R_EN", "L_EN", "R_IS", "L_IS", "+5V", "GND"],
       "IBT", subtype="2x4 2.54 mm Dupont housing", notes="BTS7960 'IBT-2' module, header pin n = ETC J5 pin n")
c.conn("IBT_PWR", "IBT-2 power terminals", ["B+", "B-", "M+", "M-"], ["IBT_12V", "GND", "TB_MOTOR_P", "TB_MOTOR_N"], "IBT",
       subtype="screw terminals, ferrules")
c.conn("DVE5", "Bosch DV-E5 40 mm throttle body", [1, 2, 3, 4, 5, 6],
       ["TB_MOTOR_N", "GND", "+5V_SB", "TB_MOTOR_P", "TPS1", "TPS2"], "TB", subtype="Bosch 6-way",
       notes="pin order as the 2018 ETC P3 header (1 M-, 2 GND, 3 supply, 4 M+, 5 TPS1, 6 TPS2): verify against the Bosch drawing")
# pedal box
c.conn("APPS1", "APPS 1 (Bosch 0 280 122 001-type)", [1, 2, 3], ["+5V_SA", "APPS1", "GND"], "APPS",
       subtype="Bosch 3-way", notes="pin numbering of the sensor: verify against the Bosch drawing")
c.conn("APPS2", "APPS 2 (Bosch 0 280 122 001-type)", [1, 2, 3], ["+5V_SB", "APPS2", "GND"], "APPS",
       subtype="Bosch 3-way", notes="independent supply and ground from APPS1 (ETC J2.4/J2.6)")
c.conn("BSE", "Brake pressure sensor (Bosch, BSE)", [1, 2, 3], ["+5V_SA", "BSE", "GND"], "BSE", subtype="Bosch 3-way",
       notes="sensor pin order: verify")
c.conn("BOTS", "Brake over-travel switch", [1, 2], ["SDC_4", "SDC_5"], "BOTS", subtype="DT06-2S",
       notes="NC, non-self-resetting push-pull type, operated by pedal over-travel")
c.conn("BLSW", "Brake light pressure switch", [1, 2], ["BL_FEED", "BL_RET"], "BLSW", subtype="DT06-2S",
       notes="NO, closes at ~3 bar, on the rear brake circuit")
# dash
c.conn("DASH_J1", MF, [1, 2, 3, 4], ["CAN_L", "CAN_H", "GND", "+12V_IN"], "DASH", subtype="43645-0400",
       mpn="43645-0400 + 43030-0001", board="dashboard", ref="J1")
c.conn("DASH_J2", MF, list(range(1, 11)),
       ["PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND", "WBTN_L", "WBTN_R", "WLED", "GND"], "DASH",
       subtype="43025-1000", mpn="43025-1000 + 43030-0001", board="dashboard", ref="J2")
c.conn("DASH_J3", MF, [1, 2, 3, 4, 5, 6], ["PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND"], "DASH",
       subtype="43645-0600", mpn="43645-0600 + 43030-0001", board="dashboard", ref="J3")
c.conn("DASH_J4", MF, [1, 2], ["SDC_SENSE", "GND"], "DASH", subtype="43645-0200", mpn="43645-0200 + 43030-0001",
       board="dashboard", ref="J4")
c.conn("ESTOP", "Cockpit shutdown button (dash E-stop)", ["11", "12"], ["SDC_3", "SDC_4"], "ESTOP",
       subtype="NC contact block, 6.3 mm tabs", notes="red mushroom, 24 mm min., in reach of the belted driver")
c.conn("STARTB", "Start push-button (dash switch panel)", ["1", "2"], ["START_FEED", "START_RET"], "DASH",
       subtype="6.3 mm tabs", notes="one of the '3 switches and indicators' (CAD); NO, momentary")
c.conn("XSW", DTM, list(range(1, 13)),
       ["PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND", "WBTN_L", "WBTN_R", "WLED", "GND", "SHIELD", "SPARE"],
       "SWCB", subtype="DTM04-12PA (column bracket)",
       notes="on a bracket clamped to the static column-support tube, 27-57 mm off the column axis; mates the "
             "steering-wheel coiled lead. Unplug before removing the wheel")
c.conn("FSDF", "In-line fuse holder", ["IN", "OUT"], ["SDC_4", "SDC_SENSE"], "DASH", subtype="mini blade 0.5 A, sealed",
       notes="protects the SDC sense tap (dash J4)")
c.conn("XEA", DTM, [1, 2], ["TPS1", "SPARE"], "EB", subtype="DTM06-2S", notes="to the ECU harness (TPS tap)")
XFW1 = ["CAN1_L", "CAN1_H", "GND", "12V_NODES", "PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND", "SHIELD", "SPARE"]
c.conn("XFW1", DTM, list(range(1, 13)), XFW1, "FWC", subtype="DTM06-12SA (inline, cockpit side of the firewall grommet)",
       notes="CAN1 backbone, paddle lines to the GCU and the clutch pot to the CCU (rear harness)")
CORNER = ["CAN1_L", "CAN1_H", "GND", "12V_NODES", "CAN1_L", "CAN1_H", "GND", "12V_NODES"]
c.conn("XFL", DTM, list(range(1, 9)), CORNER, "XFL", subtype="DTM06-08SA (chassis side)",
       notes="pins 1-4 bus in, 5-8 bus out (returns from the wheel board J2)")
c.conn("XFR", DTM, list(range(1, 9)), CORNER, "XFR", subtype="DTM06-08SA (chassis side)",
       notes="pins 1-4 bus in, 5-8 bus out (returns from the wheel board J2)")
tee(c, "T_DASH", "DASH_T")
tee(c, "T_ETC", "RF_L")
tee(c, "T_TPS", "EB", ("+5V_SB", "TPS1", "TPS2", "GND"))
c.splice("S_SDC4", "SDC_4", "DASH")
CAN4 = dict(gauge=22, colors=["GN", "YE", "BK", "OG"], labels=["CAN1_L", "CAN1_H", "GND", "12V_NODES"],
            type="2 twisted pairs, 22 AWG, jacketed (CAN1_L/H + GND/12V_NODES)")
# CAN1 backbone: MB -> dash tee -> FR corner -> FL corner -> ETC tee -> XFW1
c.cable("C10", route=["MCB", "RF_R", "FH_R", "FH_RU", "DASH_T"], current=0.5, circuit="MB PTC 1.1 A", **CAN4)
c.wire("MB_J2", [1, 2, 3, 4], "C10", "T_DASH", [1, 2, 3, 4])
c.cable("C11", route=["DASH_T", "FH_RU", "FH_R", "XFR"], current=0.5, circuit="MB PTC 1.1 A", **CAN4)
c.wire("T_DASH", [1, 2, 3, 4], "C11", "XFR", [1, 2, 3, 4])
c.cable("C12", route=["XFR", "XFL"], current=0.4, circuit="MB PTC 1.1 A", **CAN4)
c.wire("XFR", [5, 6, 7, 8], "C12", "XFL", [1, 2, 3, 4])
c.cable("C13", route=["XFL", "RF_L"], current=0.3, circuit="MB PTC 1.1 A", **CAN4)
c.wire("XFL", [5, 6, 7, 8], "C13", "T_ETC", [1, 2, 3, 4])
c.cable("C14", route=["RF_L", "BB_L", "FWC"], current=0.3, circuit="MB PTC 1.1 A", **CAN4)
c.wire("T_ETC", [1, 2, 3, 4], "C14", "XFW1", [1, 2, 3, 4])
# stubs (<= 0.3 m)
c.cable("C15", 22, ["GN", "YE"], ["DASH_T", "DASH"], labels=["CAN1_L", "CAN1_H"], twisted=True, type="twisted pair (stub)",
        notes="dash stub <= 0.3 m")
c.wire("T_DASH", [1, 2], "C15", "DASH_J1", [1, 2])
# fixed: the tee T_ETC goes on the backbone beside the ETC box (the rail passes 2 mm from its side); the
# 3D route of this stub runs out to a lane and back because the box itself blocks a modelled straight lead
c.cable("C16", 22, ["GN", "YE"], ["RF_L", "ETC"], fixed=0.3, labels=["CAN1_L", "CAN1_H"], twisted=True,
        type="twisted pair (stub)", notes="ETC stub <= 0.3 m: place T_ETC on the backbone beside the ETC box")
c.wire("T_ETC", [1, 2], "C16", "ETC_J1", [1, 2])
# node power from the fuse box
c.cable("C17", 20, ["OG", "BK"], ["FB", "EB", "RF_L", "ETC"], labels=["ETC_12V", "GND"], current=0.4, circuit="F10 1 A",
        type="2 wires, twisted")
c.connect(("FB-C", [3, 4]), ("C17", [1, 2]), ("ETC_J1", [4, 3]))
c.cable("C18", 18, ["OG", "BK"], ["FB", "EB", "RF_R", "FH_R", "FH_RU", "DASH"], labels=["DASH_12V", "GND"], current=1.6,
        circuit="F08 3 A", type="2 wires, twisted")
c.connect(("FB-C", [7, 8]), ("C18", [1, 2]), ("DASH_J1", [4, 3]))
c.cable("C19", 18, ["RD", "BK"], ["FB", "EB", "RF_L", "IBT"], labels=["IBT_12V", "GND"], current=4, circuit="F03 10 A",
        type="2 wires, twisted", notes="IBT-2 B+/B-, switched by K5 (off when the shutdown circuit is open)")
c.connect(("FB-C", [5, 6]), ("C19", [1, 2]), ("IBT_PWR", ["B+", "B-"]))
c.cable("C20", 24, ["WH", "WHBK", "TQ", "TQ", "WHBU", "WHBN", "VT", "BK"], ["ETC", "IBT"], fixed=0.20,
        labels=["RPWM", "LPWM", "R_EN", "L_EN", "R_IS", "L_IS", "+5V", "GND"], type="8-way flat/round, inside the ETC enclosure")
c.wire("ETC_J5", list(range(1, 9)), "C20", "IBT_LOGIC", list(range(1, 9)))
# throttle body: motor pair + sensor cable, through the firewall grommet
c.cable("C21", 16, ["RD", "BK"], ["IBT", "RF_L", "BB_L", "FW", "ENG_TOP", "TB"], labels=["TB_MOTOR_P", "TB_MOTOR_N"], twisted=True,
        current=4, circuit="F03 10 A", type="twisted pair 16 AWG", notes="DV-E5 motor; 4 A = holding against the spring near WOT (estimate)")
c.connect(("IBT_PWR", ["M+", "M-"]), ("C21", [1, 2]), ("DVE5", [4, 1]))
c.cable("C22", 22, ["VT", "WH", "WHBK", "BK"], ["ETC", "RF_L", "EB"], shield=True, type="4-core screened",
        labels=["+5V_SB", "TPS1", "TPS2", "GND"], notes="ETC J4 to the TPS tap tee; screen to ETC GND at the ETC end")
c.wire("ETC_J4", [1, 2, 3, 4], "C22", "T_TPS", [1, 2, 3, 4])
c.connect(("ETC_J4", [4]), ("C22", ["s"]))
c.cable("C23", 22, ["VT", "WH", "WHBK", "BK"], ["EB", "FW", "ENG_TOP", "TB"], shield=True, type="4-core screened",
        labels=["+5V_SB", "TPS1", "TPS2", "GND"], notes="tee to the DV-E5; screen to the tee GND, open at the throttle body")
c.wire("T_TPS", [1, 2, 3, 4], "C23", "DVE5", [3, 5, 6, 2])
c.connect(("T_TPS", [4]), ("C23", ["s"]))
c.cable("C24", 22, ["WHTQ"], ["EB"], fixed=0.15, labels=["TPS1"])
c.wire("T_TPS", [2], "C24", "XEA", [1])
# pedal box
c.cable("C25", 22, ["VT", "WH", "BK", "VT", "WHBK", "BK"], ["ETC", "RF_L", "FH_L", "PED_L", "PEDAL", "APPS"],
        labels=["+5V_SA", "APPS1", "GND", "+5V_SB", "APPS2", "GND"], shield=True, type="6-core screened",
        notes="two independent sensors: separate supplies and grounds (ETC J2)")
c.connect(("ETC_J2", [1, 2, 3]), ("C25", [1, 2, 3]), ("APPS1", [1, 2, 3]))
c.connect(("ETC_J2", [4, 5, 6]), ("C25", [4, 5, 6]), ("APPS2", [1, 2, 3]))
c.connect(("ETC_J2", [3]), ("C25", ["s"]))
c.cable("C26", 22, ["VT", "WHGN", "BK"], ["ETC", "RF_L", "FH_L", "PED_L", "PEDAL", "BSE"], labels=["+5V_SA", "BSE", "GND"], shield=True,
        type="3-core screened")
c.connect(("ETC_J3", [1, 2, 3]), ("C26", [1, 2, 3]), ("BSE", [1, 2, 3]))
c.connect(("ETC_J3", [3]), ("C26", ["s"]))
# shutdown circuit, front part: FB-C1 -> E-stop -> BOTS -> ETC J6 -> FB-C2 (-> K1 coil)
SDC = dict(gauge=20, current=0.3, circuit="F06 3 A")
c.cable("C27", colors=["BU", "BUWH"], route=["FB", "EB", "RF_R", "FH_R", "FH_RU", "ESTOP"], labels=["SDC_3", "SDC_6"],
        type="2 wires", **SDC)
c.connect(("FB-C", [1]), ("C27", [1]), ("ESTOP", ["11"]))
c.cable("C28", colors=["BUWH"], route=["ESTOP", "DASH"], labels=["SDC_4"], **SDC)
c.connect(("ESTOP", ["12"]), ("C28", [1]), ("S_SDC4", [1]))
c.cable("C29", colors=["BUWH"], route=["DASH", "FH_RU", "FH_R", "PED_R", "PEDAL", "BOTS"], labels=["SDC_4"], **SDC)
c.connect(("S_SDC4", [1]), ("C29", [1]), ("BOTS", [1]))
c.cable("C30", colors=["BUWH"], route=["BOTS", "PEDAL", "PED_L", "FH_L", "RF_L", "ETC"], labels=["SDC_5"], **SDC)
c.connect(("BOTS", [2]), ("C30", [1]), ("ETC_J6", [1]))
c.cable("C31", colors=["BUWH"], route=["ETC", "RF_L", "RF_R", "EB", "FB"], labels=["SDC_6"], **SDC)
c.connect(("ETC_J6", [2]), ("C31", [1]), ("FB-C", [2]))
c.cable("C32", 22, ["BUWH"], ["DASH"], fixed=0.20, labels=["SDC_4"])
c.connect(("S_SDC4", [1]), ("C32", [1]), ("FSDF", ["IN"]))
c.cable("C33", 22, ["TQ"], ["DASH"], fixed=0.15, labels=["SDC_SENSE"], notes="read-only tap; dash J4.2 (GND) not wired, the board grounds through J1")
c.connect(("FSDF", ["OUT"]), ("C33", [1]), ("DASH_J4", [1]))
# brake light switch and start button
c.cable("C34", 20, ["RD", "RDWH"], ["FB", "EB", "RF_L", "FH_L", "PED_L", "PEDAL", "BLSW"], labels=["BL_FEED", "BL_RET"], current=0.5,
        circuit="F05 5 A", type="2 wires, twisted")
c.connect(("FB-C", [9, 10]), ("C34", [1, 2]), ("BLSW", [1, 2]))
c.cable("C35", 20, ["PK", "PKWH"], ["FB", "EB", "RF_R", "FH_R", "FH_RU", "DASH"], labels=["START_FEED", "START_RET"],
        current=0.2, circuit="F16 5 A", type="2 wires, twisted", notes="start button switches the K4 coil only")
c.connect(("FB-C", [11, 12]), ("C35", [1, 2]), ("STARTB", ["1", "2"]))
# steering wheel lines: column connector -> dash J2; dash J3 -> firewall -> GCU J2
c.cable("C36", 22, ["TQ", "TQ", "TQ", "WH", "VT", "BK", "TQ", "TQ", "TQ", "BK"], ["SWCB", "COL", "DASH"], shield=True,
        type="10-core screened", labels=["PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND", "WBTN_L", "WBTN_R", "WLED", "GND"])
c.wire("XSW", list(range(1, 11)), "C36", "DASH_J2", list(range(1, 11)))
c.connect(("XSW", [11]), ("C36", ["s"]))
c.cable("C37", 22, ["TQ", "TQ", "TQ", "WH", "VT", "BK"], ["DASH", "FH_RU", "FH_R", "RF_R", "RF_L", "BB_L", "FWC"], shield=True,
        type="6-core screened", labels=["PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND"],
        notes="dash J3 via XFW1 to the GCU (paddles, neutral) and the CCU (clutch pot), straight 1:1; screen to XFW1 "
              "pin 11, open at the dash")
c.wire("DASH_J3", [1, 2, 3, 4, 5, 6], "C37", "XFW1", [5, 6, 7, 8, 9, 10])
c.connect(("XFW1", [11]), ("C37", ["s"]))


# =====================================================================================
# 4. STEERING WHEEL
# =====================================================================================
s = Harness("steering-wheel", "Steering-wheel harness",
            "Paddles, neutral button, hand-clutch pot, two push-buttons and indicator LED to the column connector XSW "
            "through a coiled lead", "steering wheel and column")
H["steering-wheel"] = s
s.conn("XSW", DTM, list(range(1, 13)),
       ["PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND", "WBTN_L", "WBTN_R", "WLED", "GND", "SHIELD", "SPARE"],
       "SWCP", subtype="DTM06-12SA (coiled lead)", notes="static end of the coiled lead, mated to XSW on the column bracket")
s.conn("PADU", "Upshift paddle micro-switch", ["NO", "C"], ["PAD_UP", "GND"], "SWQR", subtype="solder tabs")
s.conn("PADD", "Downshift paddle micro-switch", ["NO", "C"], ["PAD_DN", "GND"], "SWQR", subtype="solder tabs")
s.conn("NB", "Neutral button (PB-2P-MPBS)", ["1", "2"], ["NBTN", "GND"], "SWQR", subtype="solder tabs")
s.conn("CLP", "Hand-clutch paddle pot", ["1", "2", "3"], ["+5V_SENS", "CLUTCH_PAD", "GND"], "SWQR", subtype="solder tabs",
       notes="clutch-by-wire command, 10k linear pot: read by the clutch control unit (CCU J3.4, ratiometric to its "
             "+5V_SENS) and by the dash (J2.4, sent on CAN as GEAR_REQ.ClutchPaddle)")
s.conn("WBL", "Wheel button left (PB-2P-MPBS)", ["1", "2"], ["WBTN_L", "GND"], "SWQR", subtype="solder tabs")
s.conn("WBR", "Wheel button right (IC184)", ["1", "2"], ["WBTN_R", "GND"], "SWQR", subtype="solder tabs")
s.conn("WLD", "Wheel indicator LED + resistor", ["A", "K"], ["+5V_SENS", "WLED"], "SWQR", subtype="solder tabs",
       notes="anode via its resistor to +5V_SENS (CCU paddle supply, 100 mA PTC)")
s.splice("S_SWGND", "GND", "SWQR")
s.splice("S_SW5V", "+5V_SENS", "SWQR")
s.cable("SW1", 24, ["TQ", "TQ", "TQ", "WH", "VT", "BK", "TQ", "TQ", "TQ", "BK"], ["SWQR"], fixed=1.20, shield=True,
        type="10-core screened coiled lead: 8.5 turns, 32 mm mean diameter, 61 mm retracted, about 0.9 m in the coil; "
             "enters the wheel through a gland in the wheel plate (wheel side of the quick release)",
        labels=["PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND", "WBTN_L", "WBTN_R", "WLED", "GND"])
s.connect(("XSW", [1]), ("SW1", [1]), ("PADU", ["NO"]))
s.connect(("XSW", [2]), ("SW1", [2]), ("PADD", ["NO"]))
s.connect(("XSW", [3]), ("SW1", [3]), ("NB", ["1"]))
s.connect(("XSW", [4]), ("SW1", [4]), ("CLP", ["2"]))
s.connect(("XSW", [5]), ("SW1", [5]), ("S_SW5V", [1]))
s.connect(("XSW", [6]), ("SW1", [6]), ("S_SWGND", [1]))
s.connect(("XSW", [7]), ("SW1", [7]), ("WBL", ["1"]))
s.connect(("XSW", [8]), ("SW1", [8]), ("WBR", ["1"]))
s.connect(("XSW", [9]), ("SW1", [9]), ("WLD", ["K"]))
s.connect(("XSW", [10]), ("SW1", [10]), ("S_SWGND", [1]))
s.connect(("XSW", [11]), ("SW1", ["s"]))
s.cable("SW2", 26, ["BK"] * 6, ["SWQR"], fixed=0.15, type="6 x 26 AWG ground jumpers inside the wheel",
        labels=["GND"] * 6)
for i, (d, p) in enumerate([("PADU", "C"), ("PADD", "C"), ("NB", "2"), ("CLP", "3"), ("WBL", "2"), ("WBR", "2")]):
    s.connect(("S_SWGND", [1]), ("SW2", [i + 1]), (d, [p]))
s.cable("SW3", 26, ["VT", "VT"], ["SWQR"], fixed=0.15, type="2 x 26 AWG", labels=["+5V_SENS", "+5V_SENS"])
s.connect(("S_SW5V", [1]), ("SW3", [1]), ("CLP", ["1"]))
s.connect(("S_SW5V", [1]), ("SW3", [2]), ("WLD", ["A"]))


# =====================================================================================
# 5. REAR DAQ / GEAR
# =====================================================================================
r = Harness("rear-gear", "Rear DAQ / gear-shift harness",
            "Gear-shift controller (GCU), 12-48 V boost module, gear actuator, gear position and neutral, "
            "ignition-cut to the ECU, clutch control unit (CCU) with the clutch actuator motor and position sensor and "
            "the hand-clutch paddle line, rear of the CAN1 backbone with the RL/RR corner connectors, fuse box FB-D, FB-E",
            "engine bay left side, main-hoop bracing, rear suspension box")
H["rear-gear"] = r
r.conn("FB-D", "Deutsch DTP", [1, 2, 3, 4], ["BOOST_12V", "GND", "GCU_12V", "GND"], "FB",
       subtype="DTP06-4S (plug)", mpn="DTP06-4S + WP-4S + 0462-203-12141", board="fuse-relay-box", ref="FB-D")
r.conn("XFW1", DTM, list(range(1, 13)), XFW1, "FWC", subtype="DTM04-12PA (inline, cockpit side of the firewall grommet)")
r.conn("GCU_J1", MF, [1, 2, 3, 4], ["CAN_L", "CAN_H", "GND", "+12V_IN"], "GCU", subtype="43645-0400",
       mpn="43645-0400 + 43030-0001", board="gear-shift-controller", ref="J1")
r.conn("GCU_J2", MF, [1, 2, 3, 4, 5, 6], ["PAD_UP", "PAD_DN", "NBTN", "CLUTCH_PAD", "+5V_SENS", "GND"], "GCU",
       subtype="43645-0600", mpn="43645-0600 + 43030-0001", board="gear-shift-controller", ref="J2")
r.conn("GCU_J3", MF, [1, 2, 3, 4], ["+5V_SENS", "GEAR_POS", "GND", "NSW"], "GCU", subtype="43645-0400",
       mpn="43645-0400 + 43030-0001", board="gear-shift-controller", ref="J3")
r.conn("GCU_J4", MF, [1, 2], ["IGNCUT_C", "IGNCUT_E"], "GCU", subtype="43645-0200", mpn="43645-0200 + 43030-0001",
       board="gear-shift-controller", ref="J4")
r.conn("GCU_J5", "XT30", [1, 2], ["+48V_IN", "PGND"], "GCU", subtype="XT30U-M", mpn="AMASS XT30U-M",
       board="gear-shift-controller", ref="J5")
r.conn("GCU_J6", "Molex Mini-Fit Jr", [1, 2, 3, 4], ["+48V", "COIL_UP", "+48V", "COIL_DN"], "GCU",
       subtype="5557-04R + 5556 crimps (16 AWG)", mpn="5557-04R", board="gear-shift-controller", ref="J6")
r.conn("FB-E", "Deutsch DTP", [1, 2, 3, 4], ["CCU_PWR", "GND", "CCU_12V", "GND"], "FB",
       subtype="DTP06-4S (plug)", mpn="DTP06-4S + WP-4S + 0462-203-12141", board="fuse-relay-box", ref="FB-E")
# clutch control unit (2026 clutch-by-wire; replaces the 2018 clutch-solenoid design, GCU J7 stays not fitted)
r.conn("CCU_J1", MF, [1, 2, 3, 4], ["CAN_L", "CAN_H", "GND", "+12V_IN"], "CCU", subtype="43645-0400",
       mpn="43645-0400 + 43030-0001", board="clutch-control-unit", ref="J1")
r.conn("CCU_J2", "Deutsch DTP", [1, 2, 3, 4], ["+12V_PWR", "GND", "MOTOR_A", "MOTOR_B"], "CCU",
       subtype="DTP06-4S (plug, mates the enclosure's DTP04-4P)", mpn="DTP06-4S + WP-4S + 0462-203-12141",
       board="clutch-control-unit", ref="J2")
r.conn("CCU_J3", MF, [1, 2, 3, 4, 5, 6], ["+5V_POS", "CLUTCH_POS", "GND", "CLUTCH_PAD", "+5V_SENS", "GND"], "CCU",
       subtype="43645-0600", mpn="43645-0600 + 43030-0001", board="clutch-control-unit", ref="J3")
r.conn("CMOT", DT, [1, 2], ["MOTOR_A", "MOTOR_B"], "CMOT", subtype="DT06-2S (14 AWG crimps 0462-201-16141)",
       notes="clutch actuator: 42 mm brushed DC motor, 12 V class, on a ball screw (2026). Pin 1 positive = disengage")
r.conn("CPOS", DTM, [1, 2, 3], ["+5V_POS", "CLUTCH_POS", "GND"], "CPOS", subtype="DTM06-3S",
       notes="clutch actuator position sensor (linear pot on the ball-screw nut), 0.5-4.5 V")
r.conn("BST_IN", "Boost module input", ["IN+", "IN-"], ["BOOST_12V", "GND"], "BOOST", subtype="screw terminals, ferrules",
       notes="12->48 V boost module, 500 W class (2018: '500W Boost 48V @ 10A'); set its input current limit to 20 A if it has one")
r.conn("BST_OUT", "Boost module output", ["OUT+", "OUT-"], ["+48V_IN", "PGND"], "BOOST", subtype="screw terminals, ferrules")
r.conn("GA", DT, [1, 2, 3, 4], ["+48V", "COIL_UP", "+48V", "COIL_DN"], "GA", subtype="DT06-4S",
       notes="double-acting gear solenoid on the MT-07 shift shaft (CAD GearActuatorASS2). 48 V: orange sleeve")
r.conn("GPOS", "Gear position switch", [1, 2, 3, 4, 5, 6, 7], ["NSW", "GP1", "GP2", "GP3", "GP4", "GP5", "GP6"], "GPOS",
       subtype="OEM gear position switch coupler (sub-wire harness)",
       notes="7-position switch, one wire per position, grounded through the switch body in that position: 1 Sb neutral, "
             "2 P 1st, 3 W 2nd, 4 Gy 3rd, 5 O 4th, 6 W/R 5th, 7 Y/W 6th (" + MT_SM + ", p. 8-141)")
r.conn("GPLAD", "Gear position resistor ladder", ["1", "2", "3", "4", "5", "6", "OUT"],
       ["GP1", "GP2", "GP3", "GP4", "GP5", "GP6", "GEAR_POS"], "GPOS",
       subtype="inline, potted in adhesive heat-shrink",
       notes="one 1 % 0.25 W resistor from each gear wire to GEAR_POS: 1st 649R, 2nd 1k54, 3rd 2k87, 4th 4k99, 5th 9k09, "
             "6th 19k6. With the GCU's 4k7 pull-up fitted and its 32k input divider, GEAR_POS/+5V_SENS reads 0.119, 0.238, "
             "0.359, 0.479, 0.601, 0.721 in gears 1-6 and 0.872 (open) in neutral and between gears")
r.conn("XEG", DTM, [1, 2], ["IGNCUT", "SENS_GND"], "FWX", subtype="DTM04-2P", notes="to the ECU harness")
r.conn("XRL", DTM, list(range(1, 9)), CORNER, "XRL", subtype="DTM06-08SA (chassis side)")
r.conn("XRR", DTM, list(range(1, 9)), CORNER, "XRR", subtype="DTM06-08SA (chassis side)",
       notes="end of CAN1: pins 5-8 not populated (sealing plugs), RR wheel board JP fitted")
tee(r, "T_GCU", "GCU")
tee(r, "T_CCU", "CCU")
r.splice("S_CCU12", "CCU_12V", "CCU")
r.splice("S_CCUG", "GND", "CCU")
r.splice("S_GCU12", "GCU_12V", "GCU")
r.splice("S_GCUG", "GND", "GCU")
r.cable("R01", 12, ["RD", "BK"], ["FB", "EB", "BOOST"], labels=["BOOST_12V", "GND"], current=18, circuit="F04 25 A",
        type="2 wires, twisted", notes="18 A rms during a hard shifting sequence (48 V x 4 A / 12 V / 0.9)")
r.connect(("FB-D", [1, 2]), ("R01", [1, 2]), ("BST_IN", ["IN+", "IN-"]))
r.cable("R02", 16, ["RDBK", "BK"], ["BOOST", "FW", "GCU"], labels=["+48V_IN", "PGND"], current=4, circuit="GCU F1 15 A",
        type="2 wires, twisted", notes="boost on the cockpit face of the firewall, GCU on the engine side: through the "
        "grommet, about 0.9 m (the GCU J5 note asks < 0.5 m: keep the GCU's J5 bulk capacitor fitted)")
r.connect(("BST_OUT", ["OUT+", "OUT-"]), ("R02", [1, 2]), ("GCU_J5", [1, 2]))
r.cable("R03", 16, ["RDBK", "WHBK", "RDBK", "WHBK"], ["GCU", "GA"], labels=["+48V", "COIL_UP", "+48V", "COIL_DN"],
        current=3, circuit="GCU F1 15 A", type="4 wires, twisted in pairs (48V+UP, 48V+DN)",
        notes="12 A pulses; route away from CAN and sensor leads")
r.wire("GCU_J6", [1, 2, 3, 4], "R03", "GA", [1, 2, 3, 4])
r.cable("R04", 14, ["OG", "BK"], ["FB", "EB", "FW", "GCU"], labels=["GCU_12V", "GND"], current=0.5, circuit="F09 2 A",
        type="2 wires, twisted", notes="14 AWG only because the DTP contact needs it; reduced to 20 AWG at the splices")
r.connect(("FB-D", [3]), ("R04", [1]), ("S_GCU12", [1]))
r.connect(("FB-D", [4]), ("R04", [2]), ("S_GCUG", [1]))
r.cable("R05", 20, ["OG", "BK"], ["GCU"], fixed=0.15, labels=["GCU_12V", "GND"], current=0.5, circuit="F09 2 A")
r.connect(("S_GCU12", [1]), ("R05", [1]), ("GCU_J1", [4]))
r.connect(("S_GCUG", [1]), ("R05", [2]), ("GCU_J1", [3]))
r.cable("R06", 22, ["WH", "TQ"], ["GCU", "GPOS"], shield=True, type="2-core screened",
        labels=["GEAR_POS", "NSW"], notes="GCU J3.1 (+5V_SENS) is not used: the switch grounds through the engine")
r.connect(("GCU_J3", [2]), ("R06", [1]), ("GPLAD", ["OUT"]))
r.connect(("GCU_J3", [4]), ("R06", [2]), ("GPOS", [1]))
r.connect(("GCU_J3", [3]), ("R06", ["s"]))
r.cable("R06A", 22, ["PK", "WH", "GY", "OG", "WHRD", "YEWH"], ["GPOS"], fixed=0.1, type="6 x 22 AWG",
        labels=["GP1", "GP2", "GP3", "GP4", "GP5", "GP6"], notes="OEM switch coupler to the ladder")
r.connect(("GPOS", [2, 3, 4, 5, 6, 7]), ("R06A", [1, 2, 3, 4, 5, 6]), ("GPLAD", ["1", "2", "3", "4", "5", "6"]))
r.cable("R07", 22, ["TQ", "BN"], ["GCU", "FWX"], labels=["IGNCUT", "SENS_GND"], twisted=True)
r.connect(("GCU_J4", [1, 2]), ("R07", [1, 2]), ("XEG", [1, 2]))
r.cable("R08", 22, ["TQ", "TQ", "TQ", "BK"], ["FWC", "FW", "GCU"], shield=True, type="4-core screened",
        labels=["PAD_UP", "PAD_DN", "NBTN", "GND"],
        notes="GCU J2.4/J2.5 (clutch pot) not wired: the clutch control unit owns the hand-clutch pot")
r.wire("XFW1", [5, 6, 7, 10], "R08", "GCU_J2", [1, 2, 3, 6])
r.connect(("XFW1", [11]), ("R08", ["s"]))
r.cable("R20", 22, ["WH", "VT"], ["FWC", "CCU"], shield=True, type="2-core screened",
        labels=["CLUTCH_PAD", "+5V_SENS"], notes="hand-clutch pot wiper and its 5 V supply (sourced by the CCU); "
        "screen to CCU J3.6, open at XFW1")
r.wire("XFW1", [8, 9], "R20", "CCU_J3", [4, 5])
r.connect(("CCU_J3", [6]), ("R20", ["s"]))
# CAN1 rear: XFW1 -> CCU tee -> GCU tee -> RL -> RR (end)
r.cable("R10", route=["FWC", "CCU"], current=0.2, circuit="MB PTC 1.1 A", **CAN4)
r.wire("XFW1", [1, 2, 3, 4], "R10", "T_CCU", [1, 2, 3, 4])
r.cable("R14", route=["CCU", "FW", "GCU"], current=0.2, circuit="MB PTC 1.1 A", **CAN4)
r.wire("T_CCU", [1, 2, 3, 4], "R14", "T_GCU", [1, 2, 3, 4])
r.cable("R15", 22, ["GN", "YE"], ["CCU"], fixed=0.15, labels=["CAN1_L", "CAN1_H"], twisted=True, type="twisted pair (stub)")
r.wire("T_CCU", [1, 2], "R15", "CCU_J1", [1, 2])
# clutch control unit: bridge supply and motor (14 AWG, F17 20 A), logic supply (F07 2 A), position sensor
r.cable("R16", 14, ["RD", "BK"], ["FB", "EB", "CCU"], labels=["CCU_PWR", "GND"], current=7, circuit="F17 20 A",
        type="2 wires, twisted", notes="H-bridge supply: about 9 A while disengaging, 6.5 A holding the clutch out, 20 A peak")
r.connect(("FB-E", [1, 2]), ("R16", [1, 2]), ("CCU_J2", [1, 2]))
r.cable("R17", 14, ["WHRD", "WHBK"], ["CCU", "FW", "CMOT"], labels=["MOTOR_A", "MOTOR_B"], current=7, circuit="F17 20 A",
        twisted=True, type="twisted pair 14 AWG", notes="20 kHz PWM: keep 100 mm from sensor and CAN leads where possible")
r.connect(("CCU_J2", [3, 4]), ("R17", [1, 2]), ("CMOT", [1, 2]))
r.cable("R18", 22, ["VT", "WH", "BK"], ["CCU", "FW", "CPOS"], shield=True, type="3-core screened",
        labels=["+5V_POS", "CLUTCH_POS", "GND"], notes="screen to CCU J3.3, open at the sensor")
r.wire("CCU_J3", [1, 2, 3], "R18", "CPOS", [1, 2, 3])
r.connect(("CCU_J3", [3]), ("R18", ["s"]))
r.cable("R19", 14, ["OG", "BK"], ["FB", "EB", "CCU"], labels=["CCU_12V", "GND"], current=0.4, circuit="F07 2 A",
        type="2 wires, twisted", notes="14 AWG only because the DTP contact needs it; reduced to 20 AWG at the splices")
r.connect(("FB-E", [3]), ("R19", [1]), ("S_CCU12", [1]))
r.connect(("FB-E", [4]), ("R19", [2]), ("S_CCUG", [1]))
r.cable("R19A", 20, ["OG", "BK"], ["CCU"], fixed=0.15, labels=["CCU_12V", "GND"], current=0.4, circuit="F07 2 A")
r.connect(("S_CCU12", [1]), ("R19A", [1]), ("CCU_J1", [4]))
r.connect(("S_CCUG", [1]), ("R19A", [2]), ("CCU_J1", [3]))
r.cable("R11", route=["GCU", "XRL"], current=0.2, circuit="MB PTC 1.1 A", **CAN4)
r.wire("T_GCU", [1, 2, 3, 4], "R11", "XRL", [1, 2, 3, 4])
r.cable("R12", 22, ["GN", "YE"], ["GCU"], fixed=0.15, labels=["CAN1_L", "CAN1_H"], twisted=True, type="twisted pair (stub)")
r.wire("T_GCU", [1, 2], "R12", "GCU_J1", [1, 2])
r.cable("R13", route=["XRL", "XRR"], current=0.1, circuit="MB PTC 1.1 A", **CAN4)
r.wire("XRL", [5, 6, 7, 8], "R13", "XRR", [1, 2, 3, 4])
r.terminations += [("CAN1", "main-control-board JP2"), ("CAN1", "wheel-sensor-board RR JP")]


# =====================================================================================
# 6. CORNERS (4x): chassis connector -> wheel sensor board -> sensors
# =====================================================================================
CORNER_POS = {"FL": ("XFL", "UFL", "DFL"), "FR": ("XFR", "UFR", "DFR"), "RL": ("XRL", "URL", "DRL"), "RR": ("XRR", "URR", "DRR")}
for cn, (xc, up, dmp) in CORNER_POS.items():
    k = Harness("corner-" + cn.lower(), "Corner harness %s" % cn,
                "Chassis connector %s along the upper-wishbone front leg to the %s wheel sensor board on the upright, "
                "plus its sensors (wheel speed, damper pot, Grid-EYE AMG8834, brake-disc IR)" % (xc, cn), "%s upright and wishbones" % cn)
    H[k.name] = k
    end = cn == "RR"
    k.conn(xc, DTM, list(range(1, 9)), CORNER, xc, subtype="DTM04-08PA (corner side)",
           notes="RR: pins 5-8 empty (sealing plugs); board JP (120R) fitted" if end else None)
    wb = lambda n: "U%d%s" % (n, cn)      # each board connector has its own place on the board (corners3d.json)
    k.conn("WB_J1", MF, [1, 2, 3, 4], ["CAN_L", "CAN_H", "GND", "+12V_IN"], wb(1), subtype="43645-0400",
           mpn="43645-0400 + 43030-0001", board="wheel-sensor-board", ref="J1")
    if not end:
        k.conn("WB_J2", MF, [1, 2, 3, 4], ["CAN_L", "CAN_H", "GND", "+12V_IN"], wb(2), subtype="43645-0400",
               mpn="43645-0400 + 43030-0001", board="wheel-sensor-board", ref="J2")
    k.conn("WB_J3", MF, [1, 2, 3], ["+5V", "WS_IN", "GND"], wb(3), subtype="43645-0300", mpn="43645-0300 + 43030-0001",
           board="wheel-sensor-board", ref="J3")
    k.conn("WB_J4", MF, [1, 2, 3], ["+3.3VA", "DAMPER_WIPER", "GND"], wb(4), subtype="43645-0300",
           mpn="43645-0300 + 43030-0001", board="wheel-sensor-board", ref="J4")
    k.conn("WB_J5", "JST PH", [1, 2, 3, 4, 5], ["+3V3", "GND", "I2C_SDA", "I2C_SCL", "AMG_INT"], wb(5), subtype="PHR-5",
           mpn="PHR-5 + SPH-002T-P0.5S", board="wheel-sensor-board", ref="J5")
    k.conn("WB_J6", "JST PH", [1, 2, 3, 4], ["+3V3", "GND", "I2C_SDA", "I2C_SCL"], wb(6), subtype="PHR-4",
           mpn="PHR-4 + SPH-002T-P0.5S", board="wheel-sensor-board", ref="J6")
    k.conn("WS_" + cn, "Wheel speed sensor Cherry GS101201", [1, 2, 3], ["+5V", "WS_IN", "GND"], "WS" + cn,
           subtype="DTM06-3S on the sensor lead", notes="Hall, open collector, in the upright boss reading the outer "
           "disc drill row (16 pulses/rev); DTM on a 30 mm sensor pigtail; sensor lead pin order: verify")
    k.conn("DMP_" + cn, "Damper position pot", [1, 2, 3], ["+3.3VA", "DAMPER_WIPER", "GND"], dmp, subtype="DTM06-3S",
           notes="linear pot parallel to the damper, behind it (2018 'ASS035', unverified)")
    k.conn("TT_" + cn, "AMG8834 Grid-EYE pod (low gain)", [1, 2, 3, 4, 5], ["+3V3", "GND", "I2C_SDA", "I2C_SCL", "AMG_INT"],
           "TT" + cn, subtype="DTM06-6S (pin 6 empty)", mpn="Panasonic AMG8834 on a 5-pin pod board",
           notes="AMG88 8x8 as in 2018, low-gain AMG8834 (object -20..100 C) instead of the AMG8833 (0..80 C): same "
           "footprint, I2C address and registers (harness/README.md, 'Tyre-temperature sensor'). Clamped to the "
           "upper-wishbone front leg, about 170 mm from the inner tread shoulder it looks at; I2C over cable: keep "
           "this leg <= 0.5 m")
    k.conn("IR_" + cn, "Brake-disc IR sensor (TMP007 / MLX90614)", [1, 2, 3, 4], ["+3V3", "GND", "I2C_SDA", "I2C_SCL"], "IR" + cn,
           subtype="DTM06-4S", notes="on a 3 mm bracket off the speed-sensor web, 14 mm from the disc's inboard face, "
           "22 deg below the rear horizontal (clear of caliper and speed sensor); I2C over cable: keep <= 0.3 m")
    k.cable("K1", route=[xc, wb(1)], current=0.4, circuit="MB PTC 1.1 A", **CAN4)
    k.wire(xc, [1, 2, 3, 4], "K1", "WB_J1", [1, 2, 3, 4])
    if not end:
        k.cable("K2", route=[wb(2), xc], current=0.3, circuit="MB PTC 1.1 A", **CAN4)
        k.wire("WB_J2", [1, 2, 3, 4], "K2", xc, [5, 6, 7, 8])
    k.cable("K3", 22, ["VT", "WH", "BK"], [wb(3), "WS" + cn], shield=True, type="3-core screened",
            labels=["+5V", "WS_IN", "GND"])
    k.wire("WB_J3", [1, 2, 3], "K3", "WS_" + cn, [1, 2, 3])
    k.connect(("WB_J3", [3]), ("K3", ["s"]))
    k.cable("K4", 22, ["GY", "WH", "BK"], [wb(4), xc, dmp], type="3-core", labels=["+3.3VA", "DAMPER_WIPER", "GND"],
            notes="runs back along the wishbone with K1/K2 to the inboard damper")
    k.wire("WB_J4", [1, 2, 3], "K4", "DMP_" + cn, [1, 2, 3])
    k.cable("K5", 24, ["GY", "BK", "WH", "WHBK", "TQ"], [wb(5), "TT" + cn], shield=True, type="5-core screened",
            labels=["+3V3", "GND", "I2C_SDA", "I2C_SCL", "AMG_INT"])
    k.wire("WB_J5", [1, 2, 3, 4, 5], "K5", "TT_" + cn, [1, 2, 3, 4, 5])
    k.connect(("WB_J5", [2]), ("K5", ["s"]))
    k.cable("K6", 24, ["GY", "BK", "WH", "WHBK"], [wb(6), "IR" + cn], shield=True, type="4-core screened",
            labels=["+3V3", "GND", "I2C_SDA", "I2C_SCL"])
    k.wire("WB_J6", [1, 2, 3, 4], "K6", "IR_" + cn, [1, 2, 3, 4])
    k.connect(("WB_J6", [2]), ("K6", ["s"]))

ORDER = ["main", "ecu", "chassis-front", "steering-wheel", "rear-gear", "corner-fl", "corner-fr", "corner-rl", "corner-rr"]
