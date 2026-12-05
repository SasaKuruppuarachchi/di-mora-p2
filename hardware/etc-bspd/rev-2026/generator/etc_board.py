"""DI-MORA P2 ETC + BSPD board, rev 2026: schematic generator.

2026 REVISION of the 2018 TSR_ETC / "TSR_ETCcontrol" board. The 2018 files of the
fabricated board are lost; the recovered January-2018 schematic is in ../../hardware/.
Every design change is listed in ../README.md (errata -> fix table).

usage: python3 -I etc_board.py <output project dir>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from etc_parts import *  # noqa: E402,F401,F403

OUT = sys.argv[1]
S18 = "2018 TSR_ETC (hardware/etc-bspd/hardware) "

b = Board("etc-bspd-2026", "ETC + BSPD board, rev 2026 (TSR_ETC revision)", paper="A2", rev="2026-R1",
          comments=["DI-MORA P2 (Team SHARK Racing 2017-18), 2026 revision. Designer of the 2018 original: K.A.S. Kuruppuarachchi",
                    "Fixes the errata of hardware/etc-bspd/docs/design-review.md; motor driver off-board (IBT-2) as on the April-2018 board",
                    "BSPD (section 6) is non-programmable and independent of the MCU: own 5 V regulator, comparators, gates, latch, relay",
                    "NOT the as-built 2018 design: see rev-2026/README.md. Pin contract: rev-2026/connectors.yaml"])
b.add_custom(teensy32())

# =========================================================================== 1. power
b.box(g(4), g(4), g(110), g(42), "1. 12 V input, protection, LC filter, 5 V (MCU), 5 V BSPD, 5 V sensor supplies A/B")
b.add("Connector_Generic:Conn_01x04", "J1", "CAN1 + 12V (Micro-Fit 4)", g(10), g(14),
      {"1": "CAN_L", "2": "CAN_H", "3": "GND", "4": "+12V_IN"}, fp=FP["MF4"],
      src="2026 car-wide CAN node pinout (daq/spec/pinmap.yaml); 2018 P4 had 3=+12V 4=GND")
b.add("Device:Polyfuse", "F1", "0.5A hold (1206)", g(22), g(10), {"1": "+12V_IN", "2": "12V_F"}, r=90, fp=FP["PTC"],
      src="2026")
b.add("Diode:SS14", b.ref("D"), "SS14", g(32), g(10), {"1": "12V_PROT", "2": "12V_F"}, r=180, fp=FP["SMA"],
      src="2026 reverse-polarity diode")
b.add("Device:D_TVS", b.ref("D"), "SMBJ18A", g(40), g(16), {"1": "GND", "2": "12V_PROT"}, r=90, fp=FP["SMB"], src="2026 load-dump clamp")
b.Cv("47u 25V", g(46), g(16), "12V_PROT", pol=True, src=S18 + "C5 (100u) input bulk")
b.add("Device:L", "L1", "10uH 2A (SRP7028A)", g(54), g(10), {"1": "12V_PROT", "2": "+12V"}, r=90, fp=FP["L47"],
      src="2018 L1 10uH kept; erratum 5: was 0402 carrying motor current, now a 2 A power inductor and the motor current is off-board")
b.Cv("10u 25V", g(62), g(16), "+12V", fp=FP["C1206"], src=S18 + "C9")
b.Cv("100n", g(66), g(16), "+12V")
b.add("Converter_DCDC:R-78E5.0-0.5", "U1", "R-78E5.0-0.5", g(80), g(11), {"1": "+12V", "2": "GND", "3": "+5V"},
      fp=FP["R78E"], src="2026 (2018 U2 LT1084-5 LDO); switching 7805-replacement, 0.5 A")
b.Cv("10u 25V", g(90), g(16), "+5V", fp=FP["C1206"])
b.Cv("22u 10V", g(94), g(16), "+5V", fp=FP["C1206"])
b.add("Diode:MBR0520", b.ref("D"), "MBR0520", g(102), g(10), {"1": "VIN_T32", "2": "+5V"}, r=180, fp=FP["SOD123"],
      src="2026 erratum 11: Teensy VIN/VUSB isolation (cut the VIN-VUSB pad)")
# three independent 78L05: BSPD and the two sensor groups
for i, (ref, net, src) in enumerate([("U2", "+5V_BSPD", "2026: BSPD has its own regulator, independent of the MCU supply"),
                                     ("U3", "+5V_SA", "2026: sensor supply A (APPS1, BSE)"),
                                     ("U4", "+5V_SB", "2026: sensor supply B (APPS2, DV-E5 TPS1/TPS2)")]):
    x = g(14 + i * 32)
    y = g(30)
    b.add("Regulator_Linear:L78L05_SOT89", ref, "L78L05 (SOT-89)", x, y, {"3": "+12V", "2": "GND", "1": net},
          fp=FP["SOT89"], src=src)
    b.Cv("330n", x - g(9), y + g(4), "+12V")
    b.Cv("1u", x + g(9), y + g(4), net)
    b.Cv("100n", x + g(13), y + g(4), net)
b.LED(g(86), g(36), "+5V", "PWR 5V", "green", rval="2.2k")

# =========================================================================== 2. CAN
b.box(g(112), g(4), g(160), g(42), "2. CAN1 transceiver on FlexCAN pins 3/4 (erratum 1, 2, 3)")
b.add("Interface_CAN_LIN:MCP2562-E-SN", "U5", "MCP2562-E/SN", g(128), g(20),
      {"TXD": "CAN_TXD", "RXD": "CAN_RXD", "Vio": "+3V3", "STBY": "CAN_STBY", "VDD": "+5V", "VSS": "GND",
       "CANH": "CAN_H", "CANL": "CAN_L"},
      src="2026: VSS grounded (erratum 2), TXD/RXD on Teensy pins 3/4 (erratum 1); MCP2562 replaces MCP2551 for 3.3 V logic (Vio)")
b.Rv("10k", g(116), g(34), "CAN_STBY", "GND")
b.Cv("100n", g(136), g(36), "+5V")
b.Cv("100n", g(141), g(36), "+3V3")
b.add("Jumper:SolderJumper_2_Open", "JP1", "TERM (only if end node)", g(150), g(14), {"1": "CAN_H", "2": "CAN_TERM"},
      fp=FP["SJ"], src="2026 erratum 3: 2018 had 1k across the bus")
b.R("120R", g(150), g(22), "CAN_TERM", "CAN_L")
b.text("ETC is a mid-bus node on CAN1:\nleave JP1 open (main board and far-end\nnode terminate).", g(113), g(38))

# =========================================================================== 3. MCU
b.box(g(162), g(4), g(228), g(62), "3. Teensy 3.2 (control loop, plausibility, CAN, calibration)")
b.add("Teensy3.2", "A1", "Teensy 3.2", g(194), g(30), {
    1: "GND", 2: None, 3: None, 4: "CAN_STBY", 5: "CAN_TXD", 6: "CAN_RXD", 7: "MCU_RPWM", 8: "MCU_LPWM",
    9: "MCU_EN", 10: "MCU_SDC_OK", 11: "BSPD_OK_MCU", 12: "CAL_BTN", 13: "LED_FAULT", 14: None,
    28: "VIN_T32", 27: "GND", 26: "+3V3", 25: "VBAT_ADC", 24: "ISL_ADC", 23: "ISR_ADC", 22: "VSB_ADC",
    21: "VSA_ADC", 20: "BSE_ADC", 19: "TPS2_ADC", 18: "TPS1_ADC", 17: "APPS2_ADC", 16: "APPS1_ADC", 15: None},
    custom=True, fp=FP["T32"], src="2018 MCU (U1 Teensy 3.2); pin use 2026 (firmware/etc/include/pins.h)")
b.R("10k", g(172), g(52), "BSPD_OK", "BSPD_OK_MCU", src="2026 read-back of the BSPD latch (Teensy 3.2 digital pins are 5 V tolerant)")
b.add("Switch:SW_Push", "SW1", "CAL", g(188), g(56), {"1": "CAL_BTN", "2": "GND"}, fp=FP["SW"],
      src="2026 calibration button (hold at power-up = calibration mode)")
b.LED(g(204), g(52), "LED_FAULT", "ETC FAULT", "amber")
b.Rv("100k", g(218), g(56), "MCU_SDC_OK", "GND")
b.text("Pin 13 = on-board LED (heartbeat). Pins 0/1 (Serial1) and 14 spare.\nA0..A9 = 14..23: sensor and monitor ADCs.",
       g(163), g(59))

# =========================================================================== 4. sensor inputs (MCU side)
b.box(g(4), g(44), g(110), g(112), "4. Sensor inputs: filter, open-wire pulls, RRIO buffers, 5 V -> 3.3 V ADC dividers")
b.add("Connector_Generic:Conn_01x06", "J2", "APPS (Micro-Fit 6)", g(10), g(54),
      {"1": "+5V_SA", "2": "APPS1_IN", "3": "GND", "4": "+5V_SB", "5": "APPS2_IN", "6": "GND"}, fp=FP["MF6"],
      src="2018 P1 pin order; 2026 separate supplies per sensor")
b.add("Connector_Generic:Conn_01x03", "J3", "BSE (Micro-Fit 3)", g(10), g(72),
      {"1": "+5V_SA", "2": "BSE_IN", "3": "GND"}, fp=FP["MF3"], src="2018 P2 pin order")
b.add("Connector_Generic:Conn_01x04", "J4", "DV-E5 TPS (Micro-Fit 4)", g(10), g(86),
      {"1": "+5V_SB", "2": "TPS1_IN", "3": "TPS2_IN", "4": "GND"}, fp=FP["MF4"],
      src="2026 (2018 P3 also carried the motor; motor now IBT-2 -> DV-E5 directly)")

OPA4 = {1: ("3", "2", "1"), 2: ("5", "6", "7"), 3: ("10", "9", "8"), 4: ("12", "13", "14")}  # (+, -, out)
# channel: name, pull target, op-amp ref/unit
CH = [("APPS1", "GND", "U6", 1), ("APPS2", "GND", "U6", 2), ("TPS1", "+5V_SB", "U6", 3),
      ("TPS2", "GND", "U6", 4), ("BSE", "+5V_SA", "U7", 1)]
for i, (n, pull, uref, unit) in enumerate(CH):
    y = g(50 + i * 11)
    x0 = g(26)
    b.R("1k", x0, y, n + "_IN", n + "_S", src="2026 input filter / ESD series resistor")
    b.Cv("100n", x0 + g(7), y + g(5), n + "_S")
    b.Rv("470k", x0 + g(11), y + g(5), n + "_S", pull,
         src="2026 open-wire detection: pull %s (fault reads out of range)" % ("up" if pull != "GND" else "down"))
    b.R("10k", x0 + g(20), y, n + "_S", n + "_BI", src="2026")
    if uref == "U6":
        pp, pm, po = OPA4[unit]
        b.add("Amplifier_Operational:MCP6004", uref, "MCP6004", x0 + g(34), y + g(1),
              {pp: n + "_BI", pm: n + "_BUF", po: n + "_BUF"},
              fp=FP["SOIC14"], unit=unit, src="2026 rail-to-rail buffer (pA input current keeps the 470k pulls valid)")
    else:
        b.add("Amplifier_Operational:MCP6002-xSN", uref, "MCP6002", x0 + g(34), y + g(1),
              {"3": n + "_BI", "2": n + "_BUF", "1": n + "_BUF"}, fp=FP["SOIC8"], unit=unit, src="2026")
    b.R("10k", x0 + g(48), y, n + "_BUF", n + "_ADC")
    b.Rv("20k", x0 + g(55), y + g(5), n + "_ADC", "GND")
    b.Cv("47n", x0 + g(59), y + g(5), n + "_ADC")
    b.TP(n + "_S", x0 + g(66), y + g(2))
# op-amp power units and spare MCP6002 unit B
b.add("Amplifier_Operational:MCP6004", "U6", "MCP6004", g(26), g(106), {"4": "+5V", "11": "GND"}, fp=FP["SOIC14"], unit=5)
b.add("Amplifier_Operational:MCP6002-xSN", "U7", "MCP6002", g(38), g(106), {"8": "+5V", "4": "GND"}, fp=FP["SOIC8"], unit=3)
b.add("Amplifier_Operational:MCP6002-xSN", "U7", "MCP6002", g(52), g(106), {"5": "GND", "6": "U7B_OUT", "7": "U7B_OUT"},
      fp=FP["SOIC8"], unit=2)
b.Cv("100n", g(64), g(106), "+5V")
b.Cv("100n", g(68), g(106), "+5V")
# supply / battery monitors (right-hand column)
for i, (top, net, rt, rb) in enumerate([("+5V_SA", "VSA_ADC", "10k", "20k"), ("+5V_SB", "VSB_ADC", "10k", "20k"),
                                        ("+12V", "VBAT_ADC", "100k", "22k")]):
    y = g(52 + i * 17)
    b.Rv(rt, g(100), y, top, net)
    b.Rv(rb, g(100), y + g(8), net, "GND")
    b.Cv("100n", g(105), y + g(8), net)
b.text("ADC = 0.667 x sensor V (5 V -> 3.33 V). Open wire -> pulled to 0 V or 5 V -> out of the 0.25..4.75 V\n"
       "window -> implausibility (firmware). VBAT = 12V x 22/122.", g(5), g(109))

# =========================================================================== 5. IBT-2 interface
b.box(g(112), g(44), g(160), g(112), "5. IBT-2 (BTS7960) motor driver interface, hardware gated")
b.add("Connector_Generic:Conn_02x04_Top_Bottom", "J5", "IBT-2 (Micro-Fit 2x4)", g(122), g(56),
      {"1": "RPWM", "2": "LPWM", "3": "IBT_EN", "4": "IBT_EN", "5": "R_IS", "6": "L_IS", "7": "+5V", "8": "GND"},
      fp=FP["MF2x4"], src="2018 board photo 'IBT2in' 2x4 header; pin n = IBT-2 module pin n")
gates = [("U8", "MCU_EN", "BSPD_OK", "IBT_EN", "IBT_EN = MCU_EN AND BSPD_OK (erratum 10: pull-down, BSPD cuts the motor)"),
         ("U9", "MCU_RPWM", "IBT_EN", "RPWM", "PWM gated by IBT_EN; 3.3 V -> 5 V level shift (AHCT inputs)"),
         ("U10", "MCU_LPWM", "IBT_EN", "LPWM", "as U9")]
for i, (ref, a, bb, y_, src) in enumerate(gates):
    y = g(73 + i * 11)
    b.add("74xGxx:74AHCT1G08", ref, "74AHCT1G08", g(140), y, {"1": a, "2": bb, "4": y_, "5": "+5V", "3": "GND"},
          fp=FP["SOT235"], src="2026 " + src)
    b.Cv("100n", g(152), y + g(1), "+5V")
b.Rv("10k", g(116), g(72), "MCU_EN", "GND")
b.Rv("100k", g(116), g(82), "MCU_RPWM", "GND")
b.Rv("100k", g(116), g(92), "MCU_LPWM", "GND")
b.Rv("10k", g(128), g(92), "IBT_EN", "GND")
b.R("10k", g(138), g(52), "R_IS", "ISR_ADC")
b.Rv("20k", g(145), g(56), "ISR_ADC", "GND")
b.Cv("100n", g(149), g(56), "ISR_ADC")
b.R("10k", g(138), g(62), "L_IS", "ISL_ADC")
b.Rv("20k", g(145), g(66), "ISL_ADC", "GND")
b.Cv("100n", g(149), g(66), "ISL_ADC")
b.text("Motor current flows IBT-2 -> DV-E5 only (never through this board).\nIBT-2 B+ from its own fused 12 V feed.",
       g(113), g(106))

# =========================================================================== 6. BSPD
b.box(g(4), g(114), g(160), g(161), "6. BSPD: non-programmable, independent of the MCU (own 5 V, comparators, NAND logic, RC timer, SR latch, relay K1)")
# references (multi-turn trimmers, as 2018) + timer reference
for i, (net, src) in enumerate([("BREF", "2018 R100 BSEREF trimmer"), ("T1REF", "2018 R101 TPSREF1 trimmer"),
                                ("T2REF", "2018 R102 TPSREF2 trimmer")]):
    x = g(10 + i * 12)
    b.add("Device:R_Potentiometer_Trim", "RV%d" % (i + 1), "10k 3296W", x, g(122),
          {"1": "+5V_BSPD", "3": "GND", "2": net}, fp=FP["TRIM"], src=src)
    b.Cv("100n", x + g(4), g(129), net)
    b.TP(net, x + g(4), g(134))
b.Rv("10k", g(46), g(120), "+5V_BSPD", "DREF")
b.Rv("10k", g(46), g(129), "DREF", "GND")
b.Cv("100n", g(50), g(129), "DREF")
# sensor taps (series resistors from the filtered sensor nodes)
b.R("10k", g(62), g(120), "BSE_S", "BSE_B", src="2026 BSPD taps the same filtered node, before the MCU buffer")
b.R("10k", g(62), g(126), "TPS1_S", "TPS1_B")
b.R("10k", g(62), g(132), "TPS2_S", "TPS2_B")
# comparators (MCP6569: quad, rail-to-rail input, open-drain)
cm = [(1, {"3": "BSE_B", "2": "BREF", "1": "BRAKE"}, "BRAKE: BSE > BREF (hard braking) -> high"),
      (2, {"5": "T1REF", "6": "TPS1_B", "7": "T1OPEN_N"}, "T1OPEN_N: TPS1 > T1REF -> low"),
      (3, {"10": "TPS2_B", "9": "T2REF", "8": "T2OPEN_N"}, "T2OPEN_N: TPS2 < T2REF -> low (DV-E5 TPS2 falls)"),
      (4, {"12": "DREF", "13": "DLY", "14": "TRIP_N"}, "TRIP_N: timer cap > DREF -> low")]
for i, (unit, nets, src) in enumerate(cm):
    y = g(119 + i * 9)
    b.add("Comparator:MCP6569", "U11", "MCP6569", g(82), y, nets, fp=FP["SOIC14"], unit=unit,
          src="2026 erratum 6: rail-to-rail CMOS comparator replaces uA741. " + src)
    out = list(nets.values())[2]
    b.Rv("10k", g(94), y + g(3), "+5V_BSPD", out)
# hysteresis (positive feedback onto the + input)
b.R("1M", g(106), g(118), "BRAKE", "BSE_B", src="2026 hysteresis ~50 mV")
b.R("1M", g(106), g(122), "T1OPEN_N", "T1REF", src="2026 hysteresis")
b.R("1M", g(106), g(126), "T2OPEN_N", "TPS2_B", src="2026 hysteresis")
b.R("1M", g(106), g(130), "TRIP_N", "DREF", src="2026 hysteresis")
# NAND logic: THR = T1open OR T2open ; FAULT = BRAKE AND THR
lg = [(1, {"1": "T1OPEN_N", "2": "T2OPEN_N", "3": "THR"}, "THR = NAND(T1OPEN_N, T2OPEN_N) = T1 open OR T2 open"),
      (2, {"4": "BRAKE", "5": "THR", "6": "FAULT_N"}, "FAULT_N = NAND(BRAKE, THR)"),
      (3, {"9": "FAULT_N", "10": "FAULT_N", "8": "FAULT"}, "FAULT = NOT FAULT_N"),
      (4, {"12": "GND", "13": "GND", "11": None}, "spare gate, inputs tied (erratum 7)")]
for i, (unit, nets, src) in enumerate(lg):
    y = g(141 + (i % 2) * 9)
    x = g(14 + (i // 2) * 22)
    b.add("74xx:74HC00", "U12", "74HC00", x, y, nets, fp=FP["SOIC14"], unit=unit, src="2026 CMOS logic (was 74LS08/74LS32). " + src)
# persistence timer on the combined condition (erratum 8)
b.R("430k", g(62), g(141), "FAULT", "DLY", src="2026 erratum 8: delay the AND of brake and throttle; t = 0.69 RC = 0.30 s")
b.Cv("1u X7R", g(70), g(147), "DLY", fp=FP["C0805"], src="2026 timer capacitor")
b.add("Diode:BAT54W", b.ref("D"), "BAT54W", g(62), g(152), {"1": "DLY", "3": "FAULT", "2": None}, r=180, fp=FP["SOT323"],
      src="2018 D100 idea: fast reset of the timer when the condition clears")
b.TP("DLY", g(76), g(141))
b.TP("FAULT", g(52), g(136))
# latch: 74HC74 used as an SR latch (PRE = trip, CLR = power-on reset)
b.add("74xx:74HC74", "U13", "74HC74", g(122), g(140),
      {"2": "GND", "3": "GND", "4": "TRIP_N", "1": "POR_N", "5": "BSPD_TRIPPED", "6": "BSPD_OK"},
      fp=FP["SOIC14"], unit=1,
      src="2026 erratum 7: asynchronous set (S = TRIP_N) / reset (R = POR_N); D and C tied low, no race")
b.add("74xx:74HC74", "U13", "74HC74", g(146), g(140),
      {"12": "GND", "11": "GND", "10": "+5V_BSPD", "13": "+5V_BSPD", "9": None, "8": None},
      fp=FP["SOIC14"], unit=2, src="2026 erratum 7: unused flip-flop tied off")
b.add("Power_Supervisor:MCP100-450D", "U14", "MCP100-450DI/TT", g(104), g(150), {"2": "+5V_BSPD", "3": "GND", "1": "POR_N"},
      fp=FP["SOT23"], src="2026 erratum 7: power-on reset (latch clears only at power-up / brown-out)")
b.LED(g(132), g(120), "BSPD_TRIPPED", "BSPD TRIPPED", "red")
for i, n in enumerate(["TRIP_N", "BSPD_OK", "+5V_BSPD"]):
    b.TP(n, g(124 + i * 8), g(127))
# IC power units + decoupling (bottom row)
for i, (ref, sym, pins, unit) in enumerate([("U11", "Comparator:MCP6569", {"4": "+5V_BSPD", "11": "GND"}, 5),
                                            ("U12", "74xx:74HC00", {"14": "+5V_BSPD", "7": "GND"}, 5),
                                            ("U13", "74xx:74HC74", {"14": "+5V_BSPD", "7": "GND"}, 3)]):
    x = g(118 + i * 12)
    b.add(sym, ref, sym.split(":")[1], x, g(150), pins, fp=FP["SOIC14"], unit=unit)
    b.Cv("100n", x + g(5), g(150), "+5V_BSPD")
b.text("Trip: (BSE > BREF) AND (TPS1 > T1REF OR TPS2 < T2REF) held ~0.3 s (RC 430k x 1uF, DREF = Vcc/2).\n"
       "Latched by U13A until power-cycled (MCP100 POR). Open sensor wires fail toward trip (pulls, section 4).\n"
       "BSPD_OK low -> K1 opens the shutdown circuit AND IBT_EN goes low (motor off).", g(5), g(156))

# =========================================================================== 7. shutdown circuit relays
b.box(g(162), g(64), g(228), g(112), "7. Shutdown circuit: K1 (BSPD) and K2 (ETC MCU) contacts in series (erratum 9)")
b.add("Connector_Generic:Conn_01x02", "J6", "SDC (Micro-Fit 2)", g(168), g(76), {"1": "SDC_IN", "2": "SDC_OUT"},
      fp=FP["MF2"], src="2018 P5 'Shutdown' (was a diode-OR logic output)")
for i, (k, q, gate, src) in enumerate([("K1", "Q1", "BSPD_OK", "BSPD relay: driven only by the BSPD latch"),
                                       ("K2", "Q2", "MCU_SDC_OK", "ETC relay: opened by the MCU on throttle/target deviation > 0.5 s")]):
    x = g(186 + i * 24)
    com, no = ("SDC_IN", "SDC_MID") if i == 0 else ("SDC_MID", "SDC_OUT")
    b.add("Relay:G5Q-1", k, "G5Q-1 DC12", x, g(76), {"5": "+12V", "1": "%s_COIL" % k, "2": com, "3": no, "4": None},
          fp=FP["RELAY"], src="2026 " + src)
    b.add("Diode:1N4148W", b.ref("D"), "1N4148W", x - g(4), g(90), {"1": "+12V", "2": "%s_COIL" % k}, r=90,
          fp=FP["SOD123"], src="2026 flyback")
    b.add("Transistor_FET:2N7002", q, "2N7002", x + g(4), g(96), {"1": "%s_G" % q, "3": "%s_COIL" % k, "2": "GND"},
          fp=FP["SOT23"], src="2026 coil driver")
    b.R("100R", x - g(6), g(100), gate, "%s_G" % q)
    b.Rv("100k", x + g(2), g(104), "%s_G" % q, "GND")
b.TP("SDC_MID", g(170), g(90))
b.text("Both coils de-energised (BSPD tripped, BSPD supply lost, MCU in reset or\nfirmware fault) -> shutdown circuit open. "
       "Contacts 10 A rated, design 5 A.", g(163), g(108))

# =========================================================================== 8. test points, holes, flags
b.box(g(162), g(114), g(228), g(146), "8. Test points, mounting, ERC flags")
for i, n in enumerate(["+12V", "+5V", "+3V3", "+5V_SA", "+5V_SB", "GND", "GND", "IBT_EN"]):
    b.TP(n, g(166 + i * 7), g(121))
for i in range(4):
    b.hole(g(168 + i * 8), g(133))
b.flags(["GND", "+12V", "VIN_T32", "+12V_IN"], g(200), g(129), dx=g(7))

nets = b.write(OUT, date="2026-12-05")
