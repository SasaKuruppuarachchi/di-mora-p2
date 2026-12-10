"""Fuse/relay box ('FuseBoc' in the 2018 CAD) and Haltech ECU pin list.

The 2018 CAD has a 130 x 80 x 61 mm box called FuseBoc next to the ECU and the battery. Its
content is not recorded. This file defines a 2026 content for it: fuses, relays, studs and four
Deutsch connectors (a fifth, FB-E, for the 2026 clutch control unit). build.py writes it out as harness/fuse-relay-box/connectors.yaml so that
check.py can treat it like any other board.
"""

# fuse: id, rating A, type, fed from, feeds, design current A, wire AWG
FUSES = [
    ("MF1", 50, "MIDI", "LVMS out (B+SW)", "main bus B+MAIN (fuse box stud S1)", 40, 8),
    ("F01", 30, "ATO", "B+MAIN", "power board J1 battery node (VBAT_RAW, stud S3)", 25, 12),
    ("F_ALT", 30, "ATO", "rectifier B+ (stud S4)", "K_ALT (NC) -> power board J2 ALT_IN (stud S5)", 25, 12),
    ("F02", 10, "ATO", "B+MAIN", "K3 -> radiator fan (FB-B3)", 8, 16),
    ("F03", 10, "ATO", "B+MAIN", "K5 -> IBT-2 throttle motor bridge (FB-C5)", 5, 18),
    ("F04", 25, "ATO", "B+MAIN", "12->48 V boost module for the gear solenoids (FB-D1)", 18, 12),
    ("F05", 5, "ATO", "B+MAIN", "brake light via pressure switch (FB-C9 -> FB-C10 -> FB-B5)", 0.5, 20),
    ("F06", 3, "ATO", "B+MAIN", "shutdown circuit (SDC_1, FB-B8) -> K1 coil", 0.3, 20),
    ("F07", 2, "ATO", "B+MAIN", "clutch control unit logic J1.4 (FB-E3)", 0.4, 14),
    ("F08", 3, "ATO", "B+MAIN", "dashboard J1 (FB-C7)", 1.6, 18),
    ("F09", 2, "ATO", "B+MAIN", "gear-shift controller logic J1.4 (FB-D3)", 0.5, 14),
    ("F10", 1, "ATO", "B+MAIN", "ETC + BSPD logic J1.4 (FB-C3)", 0.4, 20),
    ("F17", 20, "ATO", "B+MAIN", "clutch control unit H-bridge J2.1 -> clutch actuator motor (FB-E1)", 7, 14),
    ("PB-F1", 15, "ATO on the power board", "power board VLOAD (after TOT_CURRENT)", "ENG bus (fuse box stud S6)", 10, 14),
    ("F11", 5, "ATO", "ENG bus", "ECU main power (FB-A1)", 1.0, 18),
    ("F12", 10, "ATO", "ENG_RUN (K1)", "K2 -> fuel pump (FB-B1)", 5, 16),
    ("F13", 10, "ATO", "ENG_RUN (K1)", "igniter + 2 coils (FB-A2)", 4, 18),
    ("F14", 5, "ATO", "ENG_RUN (K1)", "2 injectors (FB-A3)", 2, 20),
    ("F15", 5, "ATO", "ENG_RUN (K1)", "wideband controller + LSU heater (FB-A4)", 2.5, 20),
    ("F16", 5, "ATO", "ENG_RUN (K1)", "relay coils K2/K3/K4/K5, start button, starter-relay coil via K4", 3.5, 18),
]

# relay: id, type, coil fed by / switched by, contact, load
RELAYS = [
    ("K1", "mini ISO 280, SPST-NO 30 A, coil 12 V ~150 mA, diode-suppressed",
     "coil = end of the shutdown circuit (SDC_6) to GND", "ENG bus -> ENG_RUN",
     "main engine relay: ignition, injectors, fuel pump, wideband, start circuit, K5. Opens whenever any shutdown device opens"),
    ("K2", "mini ISO 280, SPST-NO 20 A", "coil + ENG_RUN (F16), coil - ECU DPO 'fuel pump' (FB-A5)", "F12 -> FB-B1", "fuel pump"),
    ("K3", "mini ISO 280, SPST-NO 20 A", "coil + B+MAIN (F02 side), coil - ECU DPO 'fan' (FB-A6)", "F02 -> FB-B3", "radiator fan (runs on with the LVMS on)"),
    ("K4", "micro ISO 280, SPST-NO 20 A", "coil + START_RET (dash start button fed from F16), coil - GND", "F16 -> FB-B7",
     "starter-relay coil. Fed from ENG_RUN, so the engine cannot be cranked with the shutdown circuit open"),
    ("K5", "mini ISO 280, SPST-NO 20 A", "coil + ENG_RUN, coil - GND", "F03 -> FB-C5",
     "IBT-2 bridge supply: throttle motor unpowered (spring closes the plate) when the shutdown circuit is open"),
    ("K_ALT", "mini ISO 280, SPDT 30/20 A, NC contact used", "coil from power board J5 (12VFIL / RELAY_K, ALT_CUT)", "F_ALT -> 87a -> S5",
     "alternator cut: energised = alternator disconnected from the power board (load shedding, TSR p.43)"),
]

STUDS = {
    "S1": ("B+MAIN", "M6 stud, main bus in from MF1 (8 AWG)"),
    "S2": ("GND", "M6 stud, star ground: battery -, frame bond, ECU power grounds, power board"),
    "S3": ("VBAT_RAW", "M5 stud, F01 out to power board J1"),
    "S4": ("ALT_RAW", "M5 stud, rectifier B+ in"),
    "S5": ("ALT_IN", "M5 stud, K_ALT (NC) out to power board J2"),
    "S6": ("ECU_12V", "M5 stud, ENG bus in from power board J3"),
}

CONNECTORS = {
    "FB-A": ("DT04-08PA", "to the ECU harness",
             ["ECU_PWR", "IGN_12V", "INJ_12V", "WB_12V", "FPUMP_RLY_K", "FAN_RLY_K", "GND", "GND"],
             ["F11 out", "F13 out (ENG_RUN)", "F14 out (ENG_RUN)", "F15 out (ENG_RUN)", "K2 coil -", "K3 coil -", "ground", "ground"]),
    "FB-B": ("DT04-12PB", "to the main harness",
             ["FPUMP_12V", "GND", "FAN_12V", "GND", "BL_12V", "GND", "STR_COIL", "SDC_1", "SDC_3", "12VFIL", "RELAY_K", "GND"],
             ["K2 out (F12)", "pump return", "K3 out (F02)", "fan return", "brake light (internally linked to FB-C10)",
              "brake light return", "K4 out: starter-relay coil +", "F06 out: shutdown circuit start",
              "shutdown circuit back from the inertia switch (internally linked to FB-C1)", "K_ALT coil + (from PB J5.1)",
              "K_ALT coil - (from PB J5.2)", "starter-relay coil return"]),
    "FB-C": ("DT04-12PC", "to the chassis-front harness",
             ["SDC_3", "SDC_6", "ETC_12V", "GND", "IBT_12V", "GND", "DASH_12V", "GND", "BL_FEED", "BL_RET", "START_FEED", "START_RET"],
             ["shutdown circuit out to the cockpit E-stop", "shutdown circuit back from ETC J6 -> K1 coil +",
              "F10 out", "ground", "K5 out (F03)", "ground", "F08 out", "ground", "F05 out to the brake-light switch",
              "brake-light switch return (-> FB-B5)", "F16 out to the start button", "start button return -> K4 coil +"]),
    "FB-D": ("DTP04-4P", "to the rear-gear harness",
             ["BOOST_12V", "GND", "GCU_12V", "GND"], ["F04 out", "ground", "F09 out", "ground"]),
    "FB-E": ("DTP04-4P", "to the rear-gear harness (clutch control unit)",
             ["CCU_PWR", "GND", "CCU_12V", "GND"], ["F17 out", "ground", "F07 out", "ground"]),
}

# Haltech Elite 1500: pins used by this harness (pin, net, function). Pin numbers from Haltech's
# "Elite 1500 Wiring Diagram" (document revision 3, 1 Sep 2015, harness HT-140904). Fixed-function
# pins as in the diagram; user-definable I/O (AVI, SPI, DPO) follows the diagram's recommended
# allocation where it has one, otherwise a 2026 choice (marked) that the tune's I/O setup must match.
ECU_FUNCTIONS = [
    ("B11", "ECU_PWR", "+12 V switched ECU supply (F11)"),
    ("A13", "ECU_PWR", "12 V ignition input (same feed as B11)"),
    ("A26", "INJ_12V", "ECU injector power input, required for the ECU to operate (F14)"),
    ("A10", "GND", "battery (power) ground"), ("A11", "GND", "battery (power) ground"),
    ("B15", "SENS_GND", "signal ground"), ("B14", "SENS_GND", "signal ground (crank cable screen)"),
    ("A9", "SENS_5V", "+5 V sensor supply"),
    ("A19", "INJ1", "injector 1 low side"), ("A20", "INJ2", "injector 2 low side"),
    ("A3", "IGN1_TRIG", "ignition 1 logic output to the igniter"), ("A4", "IGN2_TRIG", "ignition 2 logic output"),
    ("B1", "CRANK_SIG", "trigger (+): MT-07 crank VR pickup, gray wire"),
    ("B5", "CRANK_NEG", "trigger (-): crank VR pickup, black wire (reluctor mode)"),
    ("A14", "TPS1", "AVI10 (recommended TPS): DV-E5 TPS1 tap, pull-up OFF"),
    ("A15", "MAP_SIG", "AVI9 (recommended MAP), or use the internal MAP sensor"),
    ("A16", "OILP_SIG", "AVI2: oil pressure (2026 choice)"),
    ("B4", "CLT_SIG", "AVI8 (recommended coolant temperature)"), ("B3", "IAT_SIG", "AVI7 (recommended air temperature)"),
    ("B20", "OILT_SIG", "AVI5: oil temperature (2026 choice; the diagram's own example)"),
    ("A24", "FPUMP_RLY_K", "DPO5 (recommended fuel pump trigger), low side: fuel pump relay K2"),
    ("B19", "FAN_RLY_K", "DPO4, low side: fan relay K3 (2026 choice; the diagram's thermofan example)"),
    ("B7", "IGNCUT", "SPI4 as switch input: flat-shift / gear cut from GCU J4 (2026 choice; active low, pull-up ON)"),
    ("B23", "CAN0_H", "CAN high (CAN0, 1 Mbit/s)"), ("B24", "CAN0_L", "CAN low (CAN0)"),
]
