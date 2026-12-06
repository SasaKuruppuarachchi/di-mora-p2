"""DI-MORA P2 gear-shift controller (GCU) schematic, 2026 reconstruction.

usage: python3 -I gcu_sch.py <output_dir>
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts import *  # noqa

OUT = sys.argv[1]
S18 = "2018 GCU driver schematic (blog image 31179928_..._n.png)"

b = Board("gear-shift-controller", "Gear-shift controller (GCU), 2026 reconstruction", paper="A1", rev="R1-2026",
          comments=["DI-MORA P2 semi-automatic gearbox (Yamaha MT-07, paddle shift, double-acting solenoid)",
                    "2018 topology: Shift UP/DN -> 330R -> 4N35 -> IRFZ44N, 500 W 12->48 V boost, flyback diodes",
                    "2026: Teensy 3.2 + CAN1, UCC27524 gate drivers, ACS724 Hall current sense, fast-decay clamp",
                    "NOT the original design (lost). See hardware/gear-shift-controller/README.md"])
b.add_custom(teensy32())
b.add_custom(nmos_dpak())
b.add_custom(tlp291_4())

# =============================================================== 1. logic supply
b.box(g(4), g(6), g(84), g(46), "1. 12 V logic supply (CAN harness pin 4), 5 V, sensor 5 V, gate-drive VDRV")
b.add("Connector_Generic:Conn_01x04", "J1", "CAN1 + 12V (Micro-Fit 4)", g(10), g(16),
      {"1": "CAN_L", "2": "CAN_H", "3": "GND", "4": "+12V_IN"}, fp=FP["MF4"],
      src="2026; DI-MORA P2 CAN pinout 1 CANL 2 CANH 3 GND 4 +12V (TSR Fig.17 P4/P5)")
b.D("Diode:SS34", "SS34", g(24), g(13), "+12V", "+12V_IN", fp=FP["SMA"], src="2026 reverse polarity")
b.D("Device:D_TVS", "SMBJ16CA", g(31), g(19), "+12V", "GND", r=270, fp=FP["SMB"], src="2026 load-dump clamp")
b.Cv("22u 25V", g(37), g(19), "+12V", fp=FP["C1210"])
b.Cv("1u 25V", g(42), g(19), "+12V", fp=FP["C0805"])
b.add("Regulator_Linear:LM78M05_TO252", "U1", "L78M05ABDT", g(54), g(14),
      {"1": "+12V", "2": "GND", "3": "+5V"}, fp=FP["DPAK"], src="2026 (logic 5 V, < 150 mA)")
b.Cv("330n", g(47), g(19), "+12V")
b.Cv("10u 10V", g(63), g(19), "+5V", fp=FP["C0805"])
b.Cv("100n", g(68), g(19), "+5V")
b.D("Diode:MBR0520", "MBR0520", g(14), g(31), "VIN_T32", "+5V", fp=FP["SOD123"],
    src="2026 (cut the Teensy VIN-VUSB link)")
b.add("Device:Polyfuse", "F2", "0.1A PTC", g(30), g(31), {"1": "+5V", "2": "+5V_SENS"}, r=90, fp=FP["PTC"],
      src="2026 sensor supply protection")
b.Cv("1u", g(38), g(36), "+5V_SENS")
b.R("0R", g(50), g(31), "+12V", "VDRV", fp=FP["R0805"], src="2026 VDRV link: REMOVE for isolated build")
b.add("Converter_DCDC:IA1212S", "PS1", "IA1212S (isolated build)", g(64), g(32),
      {"1": "+12V", "2": "GND", "6": "VDRV", "4": "PGND", "5": None}, fp=FP["DCDC"],
      src="2026 isolation option (DNP)", dnp=True)
b.text("Teensy 3.3V pin powers +3V3 (MCP2562 Vio, pull-ups, LEDs).\n"
       "Cut the VIN-VUSB pad link on the Teensy 3.2 (MBR0520 then isolates USB 5 V).", g(5), g(40))

# =============================================================== 2. 48 V
b.box(g(86), g(6), g(170), g(46), "2. 48 V solenoid supply (external 500 W 12->48 V boost, 2018)")
b.add("Connector_Generic:Conn_01x02", "J5", "48V IN (XT30)", g(92), g(15),
      {"1": "+48V_IN", "2": "PGND"}, fp=FP["XT30"], src=S18 + ": '500W Boost 48V @ 10A' Out+/Out-")
b.add("Device:Fuse", "F1", "15A 58V MINI blade", g(108), g(14), {"1": "+48V_IN", "2": "+48V"}, r=90, fp=FP["MINI"],
      src="2026", mpn="Littelfuse MINI 58V series, 15 A (verify)")
b.D("Device:D_Zener", "SMCJ51A", g(122), g(21), "+48V", "PGND", r=270, fp=FP["SMC"],
    src="2026 rail clamp; reverse polarity blows F1")
b.Cv("470u 63V", g(130), g(21), "+48V", "PGND", pol=True, fp=FP["CP125"], mpn="Panasonic EEU-FR1J471 (low ESR)")
b.Cv("470u 63V", g(138), g(21), "+48V", "PGND", pol=True, fp=FP["CP125"], mpn="Panasonic EEU-FR1J471 (low ESR)")
b.Cv("2u2 100V", g(146), g(21), "+48V", "PGND", fp=FP["C1210"])
b.Cv("2u2 100V", g(153), g(21), "+48V", "PGND", fp=FP["C1210"])
b.LED(g(150), g(33), "+48V", "48V", "yellow", ret="PGND", rval="47k", rfp=FP["R0805"])
b.R("100k", g(96), g(33), "+48V", "V48_ADC", src="2026 48 V monitor (DNP the 100k for an isolated build)")
b.Rv("4k7", g(108), g(37), "V48_ADC", "GND")
b.Cv("10n", g(114), g(37), "V48_ADC")
b.add("Device:R", "R90", "0R 2512 (star link)", g(130), g(37), {"1": "PGND", "2": "GND"}, r=90, fp=FP["R2512"],
      src="2026: single PGND-GND link at the power/logic boundary. REMOVE for an isolated build")
b.text("Boost module Out- is the 12 V ground in 2018 (non-isolated): R90 star link fitted.\n"
       "Bulk 940 uF covers the coil current step; the boost loop is slow.", g(88), g(42))

# =============================================================== 3. CAN
b.box(g(172), g(6), g(232), g(46), "3. CAN1 transceiver (500 kbit/s)")
b.add("Interface_CAN_LIN:MCP2562-E-SN", "U2", "MCP2562-E/SN", g(190), g(20),
      {"TXD": "CAN_TX", "RXD": "CAN_RX", "Vio": "+3V3", "STBY": "CAN_STBY", "VDD": "+5V", "VSS": "GND",
       "CANH": "CAN_H", "CANL": "CAN_L"}, src="2026, as the DAQ wheel boards")
b.Rv("10k", g(178), g(38), "CAN_STBY", "GND")
b.Cv("100n", g(186), g(38), "+5V")
b.Cv("100n", g(192), g(38), "+3V3")
b.add("Power_Protection:NUP2105L", "D90", "NUP2105L", g(220), g(14), {"1": "CAN_H", "2": "CAN_L", "3": "GND"},
      fp=FP["SOT23"], src="2026 CAN ESD")
b.add("Jumper:SolderJumper_2_Open", "JP1", "TERM (far-end only)", g(216), g(29), {"1": "CAN_H", "2": "CAN_TERM"},
      fp=FP["SJ"])
b.R("120R", g(216), g(38), "CAN_TERM", "CAN_L", fp=FP["R0805"])

# =============================================================== 8. ign cut, LEDs, holes
b.box(g(234), g(6), g(322), g(46), "8. Ignition-cut opto to Haltech, LEDs, power flags, mounting")
b.R("330R", g(242), g(14), "IGN_CUT", "IGN_LED_A", src=S18 + " (330R opto LED resistor)")
b.add("Isolator:TLP291", "U3", "TLP291", g(262), g(17), {"1": "IGN_LED_A", "2": "GND", "3": "IGNCUT_E", "4": "IGNCUT_C"},
      fp=FP["SO4"], src="2026 (backup hard cut to a Haltech DPI)")
b.add("Connector_Generic:Conn_01x02", "J4", "IGN CUT to Haltech (Micro-Fit 2)", g(284), g(17),
      {"1": "IGNCUT_C", "2": "IGNCUT_E"}, fp=FP["MF2"], src="2026")
b.LED(g(242), g(28), "+3V3", "PWR", "green")
b.LED(g(242), g(34), "LED_FAULT", "FAULT", "red")
b.LED(g(242), g(40), "DRV_EN", "ARMED", "yellow")
for k in range(4):
    b.hole(g(300) + k * g(5), g(40))
b.flags(["GND", "+12V", "+48V", "VIN_T32", "+5V_SENS"], g(268), g(28), dx=g(8))

# =============================================================== 4. MCU
b.box(g(4), g(48), g(62), g(120), "4. Teensy 3.2")
b.add("Teensy3.2", "A1", "Teensy 3.2", g(32), g(78), {
    1: "GND", 2: "PAD_UP_IN", 3: "PAD_DN_IN", 4: "NBTN_IN", 5: "CAN_TX", 6: "CAN_RX", 7: "GATE_UP", 8: "GATE_DN",
    9: "NSW_IN", 10: "IGN_CUT", 11: "GATE_CLU", 12: "GATE_AUX", 13: "DRV_EN", 14: "CAN_STBY",
    15: None, 16: "I_UP_ADC", 17: "I_DN_ADC", 18: "I_CLU_ADC", 19: "I_AUX_ADC", 20: "GEAR_POS_ADC",
    21: "CLUTCH_PAD_ADC", 22: "V48_ADC", 23: "V12_ADC", 24: "SENS5_ADC", 25: "LED_FAULT",
    26: "+3V3", 27: "GND", 28: "VIN_T32"},
    custom=True, fp=FP["T32"], src="Teensy 3.2: 2018 MCU family for CAN nodes (TSR Table 2); pin use 2026")
b.text("Pin map = firmware/gear-controller/include/pins.h.\nPWM: D5/D6/D9/D10 (FTM0). D13 = on-module LED (heartbeat).",
       g(6), g(112))

# =============================================================== 7. inputs
b.box(g(64), g(48), g(190), g(120), "7. Paddles, neutral, gear position (ladder), monitors (ESD + RC + clamp)")
b.add("Connector_Generic:Conn_01x06", "J2", "Paddles (Micro-Fit 6)", g(72), g(60),
      {"1": "PAD_UP", "2": "PAD_DN", "3": "NBTN", "4": "CLUTCH_PAD", "5": "+5V_SENS", "6": "GND"}, fp=FP["MF6"],
      src="2018: paddle micro-switches signal the GCU directly (blog; shifter.SLDASM); connector 2026")
b.add("Connector_Generic:Conn_01x04", "J3", "Gear pos + neutral (Micro-Fit 4)", g(72), g(80),
      {"1": "+5V_SENS", "2": "GEAR_POS", "3": "GND", "4": "NSW"}, fp=FP["MF4"],
      src="MT-07 gear position switch (MT07A 2014 service manual p. 8-141) via a harness resistor ladder; neutral to NSW")
b.add("Power_Protection:SP0504BAHT", "U4", "SP0504BAHT", g(70), g(100),
      {"1": "PAD_UP", "3": "PAD_DN", "4": "NBTN", "5": "CLUTCH_PAD", "2": "GND"}, fp=FP["SOT235"], src="2026 ESD")
b.add("Power_Protection:SP0504BAHT", "U5", "SP0504BAHT", g(80), g(100),
      {"1": "GEAR_POS", "3": "NSW", "4": "+5V_SENS", "5": None, "2": "GND"}, fp=FP["SOT235"], src="2026 ESD")


def Ch(val, x, y, a, dnp=False, fp=None):
    """horizontal capacitor: a on the left, GND on the right"""
    r = b.ref("C")
    b.add("Device:C", r, val, x, y, {"1": a, "2": "GND"}, r=90, fp=fp or FP["C"], dnp=dnp)


clamps = []


def cond(y, top, adc, rtop, rbot, cval, pu=None, pu_dnp=False, pd=None, clamp=True):
    x = g(100)
    if pu:
        b.R(pu, x, y, "+5V_SENS", top, dnp=pu_dnp)
    if pd:
        b.R(pd, x, y, top, "GND")
    b.R(rtop, x + g(19), y, top, adc)
    b.R(rbot, x + g(38), y, adc, "GND")
    Ch(cval, x + g(56), y, adc)
    if clamp:
        k = len(clamps)
        b.clamp(g(106) + k * g(14), g(108), adc, r=0)
        clamps.append(adc)


cond(g(54), "PAD_UP", "PAD_UP_IN", "10k", "20k", "100n", pu="2k2")
cond(g(61), "PAD_DN", "PAD_DN_IN", "10k", "20k", "100n", pu="2k2")
cond(g(68), "NBTN", "NBTN_IN", "10k", "20k", "100n", pu="2k2")
cond(g(75), "NSW", "NSW_IN", "10k", "20k", "100n", pu="2k2")
cond(g(82), "GEAR_POS", "GEAR_POS_ADC", "12k", "20k", "100n", pu="4k7")  # ladder pull-up (MT-07 switch)
cond(g(89), "CLUTCH_PAD", "CLUTCH_PAD_ADC", "12k", "20k", "100n", pd="100k")
cond(g(96), "+12V", "V12_ADC", "47k", "10k", "10n", clamp=False)
cond(g(103), "+5V_SENS", "SENS5_ADC", "12k", "20k", "10n", clamp=False)
b.text("Switch inputs (NO to GND): 2k2 wetting pull-up\nto +5V_SENS, 10k/20k (5 V -> 3.3 V), 100n:\n"
       "0.67 ms RC, BAT54S clamp.\nGEAR_POS 4k7 pull-up fitted: the MT-07\nswitch feeds an inline resistor ladder. NSW 2k2: remove\n"
       "if a 12 V lamp shares the neutral line.", g(66), g(106))

# =============================================================== 5. gate command, isolation option, drivers
b.box(g(192), g(48), g(322), g(120), "5. Gate command: direct (0R, default) or opto-isolated (TLP291-4, DNP); UCC27524 drivers")
CH = [("UP", "GATE_UP"), ("DN", "GATE_DN"), ("CLU", "GATE_CLU"), ("AUX", "GATE_AUX")]
opto = {}
for i, (n, gate) in enumerate(CH):
    y = g(56) + i * g(8)
    b.R("0R", g(200), y, gate, "DRV_IN_" + n, src="2026 direct link (fitted); remove for the isolated build")
    b.R("330R", g(217), y + g(3), gate, "OPTO_A_" + n, dnp=True, src=S18 + " 330R")
    b.R("10k", g(234), y, "DRV_IN_" + n, "PGND")
    opto.update({str(1 + 2 * i): "OPTO_A_" + n, str(2 + 2 * i): "GND",
                 str(16 - 2 * i): "VDRV", str(15 - 2 * i): "DRV_IN_" + n})
b.add("TLP291-4", "U6", "TLP291-4 (isolated build)", g(262), g(66), opto, custom=True, fp=FP["SO16"], dnp=True,
      src="2026 isolation option, replaces the 2018 4N35 pair")
y = g(90)
b.R("0R", g(200), y, "DRV_EN", "DRV_EN_P", src="2026 direct link (fitted)")
b.R("330R", g(217), y + g(3), "DRV_EN", "OPTO_A_EN", dnp=True)
b.R("4k7", g(234), y, "DRV_EN_P", "PGND", src="2026: holds ENA/ENB low (drivers off) until the MCU arms")
b.add("Isolator:TLP291", "U7", "TLP291 (isolated build)", g(262), g(92),
      {"1": "OPTO_A_EN", "2": "GND", "4": "VDRV", "3": "DRV_EN_P"}, fp=FP["SO4"], dnp=True)
b.add("Driver_FET:UCC27524D", "U8", "UCC27524D", g(296), g(62),
      {"ENA": "DRV_EN_P", "INA": "DRV_IN_UP", "INB": "DRV_IN_DN", "ENB": "DRV_EN_P", "V_{DD}": "VDRV", "GND": "PGND",
       "OUTA": "DRV_OUT_UP", "OUTB": "DRV_OUT_DN"}, src="2026 (replaces the 4N35 emitter-follower gate drive)")
b.add("Driver_FET:UCC27524D", "U9", "UCC27524D (clutch option)", g(296), g(90),
      {"ENA": "DRV_EN_P", "INA": "DRV_IN_CLU", "INB": "DRV_IN_AUX", "ENB": "DRV_EN_P", "V_{DD}": "VDRV",
       "GND": "PGND", "OUTA": "DRV_OUT_CLU", "OUTB": "DRV_OUT_AUX"}, dnp=True, src="2026 clutch option (DNP)")
b.Cv("1u 25V", g(310), g(74), "VDRV", "PGND")
b.Cv("100n", g(316), g(74), "VDRV", "PGND")
b.Cv("1u 25V", g(310), g(102), "VDRV", "PGND", dnp=True)
b.Cv("100n", g(316), g(102), "VDRV", "PGND", dnp=True)
b.Cv("10u 25V", g(284), g(104), "VDRV", "PGND", fp=FP["C1206"])
b.text("Isolated build: fit U6, U7, PS1 and the 330R; remove the 0R links, the VDRV 0R, R90 (star link) and the V48 100k.\n"
       "Current sense is Hall (ACS724), so it stays valid across the barrier.", g(194), g(114))

# =============================================================== 6. power stages
b.box(g(4), g(122), g(322), g(206), "6. Low-side solenoid drivers CH1-CH4 (CH3/CH4 = clutch option, DNP)")
b.add("Connector_Generic:Conn_02x02_Odd_Even", "J6", "GEAR actuator (Mini-Fit Jr 2x2)", g(14), g(140),
      {"1": "+48V", "2": "COIL_UP", "3": "+48V", "4": "COIL_DN"}, fp=FP["MFJ4"],
      src=S18 + ": T1 'Solenoid', centre tap to Out+, ends to Q1/Q2 drains")
b.add("Connector_Generic:Conn_02x02_Odd_Even", "J7", "CLUTCH/AUX (Mini-Fit Jr 2x2)", g(14), g(170),
      {"1": "+48V", "2": "COIL_CLU", "3": "+48V", "4": "COIL_AUX"}, fp=FP["MFJ4"], dnp=True,
      src="2026 clutch option (TSR p.42: clutch solenoid with linear control)")

for i, (n, gate) in enumerate(CH):
    dnp = i >= 2
    x0 = g(36) + i * g(72)
    y0 = g(128)
    b.text(f"CH{i + 1} {n}" + (" (DNP)" if dnp else ""), x0, y0, size=1.8, bold=True)
    b.R("4R7", x0 + g(8), y0 + g(8), "DRV_OUT_" + n, "G_" + n, dnp=dnp)
    b.Rv("10k", x0 + g(20), y0 + g(14), "G_" + n, "PGND", dnp=dnp)
    q = "Q%d" % (i + 1)
    b.add("NMOS_DPAK", q, "IPD50N10S3L-16", x0 + g(36), y0 + g(9), {"1": "G_" + n, "2": "SW_" + n, "3": "PGND"},
          custom=True, dnp=dnp, src="2026 (2018: IRFZ44N, 55 V, not logic level)")
    u = "U%d" % (10 + i)
    b.add("Sensor_Current:ACS724xLCTR-20AU", u, "ACS724LLCTR-20AU", x0 + g(14), y0 + g(36),
          {"1": "COIL_" + n, "2": "COIL_" + n, "3": "SW_" + n, "4": "SW_" + n, "8": "+5V", "5": "GND",
           "7": "I_" + n + "_RAW", "6": "I_" + n + "_FLT"}, fp=FP["SOIC8"], dnp=dnp,
          src="2026 Hall current sense, isolated (0.5 V + 200 mV/A)")
    b.Cv("1n", x0 + g(4), y0 + g(54), "I_" + n + "_FLT", dnp=dnp)
    b.Cv("100n", x0 + g(10), y0 + g(54), "+5V", dnp=dnp)
    b.R("10k", x0 + g(38), y0 + g(32), "I_" + n + "_RAW", "I_" + n + "_ADC")
    b.Rv("20k", x0 + g(50), y0 + g(38), "I_" + n + "_ADC", "GND")
    b.Cv("10n", x0 + g(56), y0 + g(38), "I_" + n + "_ADC")
    b.D("Device:D", "ES3D", x0 + g(32), y0 + g(52), "CL_" + n, "SW_" + n, fp=FP["SMC"], dnp=dnp,
        src=S18 + " D1/D2 flyback; 2026 200 V 3 A ultrafast")
    b.D("Device:D_Zener", "SMCJ24A", x0 + g(48), y0 + g(58), "CL_" + n, "+48V", r=270, fp=FP["SMC"], dnp=dnp,
        src="2026 fast-decay clamp (Vds peak ~80 V)")
    b.R("0R", x0 + g(32), y0 + g(66), "CL_" + n, "+48V", fp=FP["R1206"], dnp=True,
        src="2026 slow-decay link: fit to short the clamp (2018 behaviour)")
b.text("Coil (Al, 2018 geometry): 6.27 ohm, 78.7 mH, tau 12.5 ms, 7.7 A @ 48 V.  Release (coil current to 0): "
       "fast decay (SMCJ24A, ~30 V) ~12 ms; diode only ~50 ms.\n"
       "Drain peak = 48 V + Vclamp + Vf ~ 80 V < 100 V. Hand-routed 3 mm tracks on 2 oz copper for COIL_x, SW_x, "
       "+48V, PGND (IPC-2221: see README).", g(6), g(200))


nets = b.write(OUT)
print(len(b.parts), "parts,", len(nets), "nets")
