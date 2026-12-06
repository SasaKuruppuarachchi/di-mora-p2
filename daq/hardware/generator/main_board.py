import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts import *  # noqa

OUT = sys.argv[1]
S2018 = "2018 TSR work.pdf Fig.17 (PDF p.28) main board HL schematic"

b = Board("main-control-board", "Main Control Board (TSR_ES_MB, 2026 reconstruction)", paper="A3", rev="R1-2026",
          comments=["DI-MORA P2 DAQ, 2026 reconstruction, K.A.S. Kuruppuarachchi",
                    "From TSR work.pdf Fig.17 + Fig.13 (2018); original files lost",
                    "CAN0 = ECU bus, CAN1 = aux bus. Pins: daq/spec/pinmap.yaml",
                    "NOT the original design: see daq/hardware/README.md"])
b.add_custom(teensy36())
b.add_custom(xtend())
b.add_custom(gps())
b.add_custom(bno055())

# ------------------------------------------------------------- power in
b.box(g(4), g(6), g(60), g(44), "1. Power from power-management board")
b.add("Connector_Generic:Conn_02x05_Odd_Even", "J3", "J_PWR (IDC 2x5)", g(20), g(17), {
    1: "+12V", 2: "+12V", 3: "+5V", 4: "+5V", 5: "+3V3", 6: "GND", 7: "GND", 8: "ALT_CURRENT",
    9: "TOT_CURRENT", 10: "ALT_CUT"}, fp=FP["IDC10"], src="2026 (2018 power stage was a sheet of this board)")
b.Cv("100u 10V", g(38), g(14), "+5V", pol=True, fp=FP["CP63"])
b.Cv("10u", g(43), g(14), "+5V", fp=FP["C1206"])
b.Cv("10u", g(48), g(14), "+3V3", fp=FP["C1206"])
b.Cv("10u 25V", g(53), g(14), "+12V", fp=FP["C1206"])
b.D("Diode:MBR0520", "MBR0520", g(14), g(31), "VIN_T36", "+5V", fp=FP["SOD123"], src="2026 (VIN/VUSB isolation)")
b.add("Device:Polyfuse", "F1", "1.1A PTC", g(36), g(31), {"1": "+12V", "2": "12V_NODES"}, r=90, fp=FP["PTC"],
      src="2026 (2018 fed 12VFIL straight to the CAN headers)")
b.Cv("10u 25V", g(46), g(35), "12V_NODES", fp=FP["C1206"])
b.text("Cut the Teensy VIN-VUSB link. 12V_NODES feeds pin 4 of both CAN\nheaders (node supply), as 12VFIL did in 2018.",
       g(5), g(39))

# ------------------------------------------------------------- CAN0
for i, (x0, bus, jp, src_rs) in enumerate([(62, "CAN0", "JP1", "28"), (112, "CAN1", "JP2", "35")]):
    b.box(g(x0), g(6), g(x0 + 48), g(44), f"{2 + i}. {bus} transceiver ({'ECU bus' if bus == 'CAN0' else 'aux bus'})")
    b.add("Interface_CAN_LIN:SN65HVD230", f"U{i + 1}", "SN65HVD230", g(x0 + 14), g(20), {
        "D": f"{bus}_TXD", "R": f"{bus}_RXD", "Vref": None, "Rs": f"{bus}_RS", "VCC": "+3V3", "GND": "GND",
        "CANH": f"{bus}_H", "CANL": f"{bus}_L"}, fp=FP["SOIC8"],
        src=S2018 + " 'Dual CAN adapter' (3.3 V, Rs pins) - part inferred")
    b.Rv("10k", g(x0 + 5), g(36), f"{bus}_RS", "GND")
    b.Cv("100n", g(x0 + 22), g(36), "+3V3")
    b.add("Connector_Generic:Conn_01x04", f"J{i + 1}", f"{bus} (Micro-Fit 4)", g(x0 + 42), g(14), {
        "1": f"{bus}_L", "2": f"{bus}_H", "3": "GND", "4": "12V_NODES"}, fp=FP["MF4"],
        src=S2018 + f" P{4 + i} (1 CANL, 2 CANH, 3 GND, 4 12VFIL)")
    b.add("Jumper:SolderJumper_2_Open", jp, "120R TERM", g(x0 + 32), g(27), {"1": f"{bus}_H", "2": f"~{bus}_T"},
          fp=FP["SJ"], src="2026")
    b.R("120R", g(x0 + 32 + 5), g(27), f"~{bus}_T", f"{bus}_L")
    b.text("Rs LOW = high speed (default via 10k),\nHIGH = standby (MCU pin " + src_rs + ")", g(x0 + 1), g(40))

# ------------------------------------------------------------- MCU
b.box(g(56), g(46), g(112), g(84), "4. Teensy 3.6 (on-module SDIO microSD = data log)")
b.add("Teensy3.6", "A1", "Teensy 3.6", g(84), g(64), {
    1: "GND", 2: "XTEND_DO_3V3", 3: "XTEND_DI", 4: "ALT_CUT_MCU", 5: None, 6: None, 7: "LED_CAN0", 8: "LED_CAN1",
    9: None, 10: None, 11: "GPS_TXD", 12: "GPS_RXD", 13: None, 14: None, 15: None,
    16: "XTEND_SHDN", 17: "GPS_FIX", 18: "GPS_PPS", 19: None, 20: "CAN0_RS", 21: "CAN0_TXD", 22: "CAN0_RXD",
    23: None, 24: None,
    48: "VIN_T36", 47: "GND", 46: None, 45: None, 44: None, 43: "IMU_RST", 42: "IMU_INT", 41: "I2C_SCL",
    40: "I2C_SDA", 39: None, 38: "ADC_VBAT", 37: "ADC_TOT_I", 36: "ADC_ALT_I", 35: None, 34: "GND", 33: None,
    32: None, 31: None, 30: None, 29: None, 28: "LED_LOG", 27: "CAN1_RS", 26: "CAN1_RXD", 25: "CAN1_TXD"},
    custom=True, fp=FP["T36"], src="2018 MCU (TSR p.16-17, Fig.17); pins per daq/spec/pinmap.yaml")
b.text("Teensy 3.6 is NOT 5 V tolerant: every input is <= 3.3 V.\nGPS moved from 26/27 (Serial1 ALT, clashed with XTend) to Serial2 9/10.",
       g(57), g(79))

# ------------------------------------------------------------- XTend
b.box(g(114), g(46), g(162), g(76), "5. Telemetry: Digi XTend 900 MHz (UART, Serial1)")
b.add("XTend_900_OEM", "U3", "XTend 900 MHz 1 W", g(136), g(58), {
    1: "GND", 2: "+5V", 5: "XTEND_DI", 6: "XTEND_DO", 7: "XTEND_SHDN", 8: None, 9: None,
    3: None, 4: None, 10: None, 11: None}, custom=True, fp=FP["XTEND"], src=S2018 + " U3 XTend900")
b.divider(g(119), g(68), "XTEND_DO", "XTEND_DO_3V3", "1k", "1.8k")
b.R("10k", g(138), g(68), "+3V3", "XTEND_SHDN")
b.Cv("220u 10V", g(150), g(72), "+5V", pol=True, fp="Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D",
     src="2026 (polymer tantalum, e.g. KEMET T520D227M010ATE015: 3.1 mm tall, fits under the XTend)")
b.Cv("100n", g(156), g(72), "+5V")

# ------------------------------------------------------------- GPS + IMU
b.box(g(114), g(78), g(162), g(98), "6. GPS (Serial2) + absolute-orientation IMU (I2C)")
b.add("GPS_Breakout_MTK3339", "U4", "GPS (MTK3339)", g(126), g(86), {
    "VIN": "+5V", "GND": "GND", "TX": "GPS_TXD", "RX": "GPS_RXD", "3.3V": None, "EN": None, "VBAT": None,
    "FIX": "GPS_FIX", "PPS": "GPS_PPS"}, custom=True, fp=FP["GPS"], src=S2018 + " 'GPS Backpack' (part 2026)")
b.add("BNO055_Breakout", "U5", "BNO055 breakout", g(150), g(86), {
    "Vin": "+5V", "GND": "GND", "SDA": "I2C_SDA", "SCL": "I2C_SCL", "3Vo": None, "~{RST}": "IMU_RST",
    "INT": "IMU_INT", "ADR": None, "PS0": None, "PS1": None}, custom=True, fp=FP["BNO"],
    src=S2018 + " 'AbsOrientIMU' on SDA0/SCL0 (BNO055 inferred)")

# ------------------------------------------------------------- ADC + ALT_CUT
b.box(g(4), g(46), g(54), g(84), "7. Power-board sense inputs (ADC) + alternator cut")
b.divider(g(13), g(52), "ALT_CURRENT", "ADC_ALT_I", "10k", "20k", "100n")
b.divider(g(13), g(62), "TOT_CURRENT", "ADC_TOT_I", "10k", "20k", "100n")
b.divider(g(13), g(72), "+12V", "ADC_VBAT", "47k", "10k", "100n")
b.text("ACS713-30A: 0.5 V + 133 mV/A (0.5..4.5 V)\n10k/20k -> x2/3: 30 A = 3.0 V at the pin\n"
       "VBAT: 47k/10k -> x0.175 (16 V = 2.8 V)", g(28), g(50))
b.R("100R", g(36), g(66), "ALT_CUT_MCU", "ALT_CUT")
b.text("ALT_CUT HIGH = open alternator relay\n(power board Q2). Intent: TSR p.43", g(28), g(70))

# ------------------------------------------------------------- LEDs, holes, flags
b.box(g(4), g(86), g(112), g(98), "8. Status LEDs, mounting, ERC power flags")
b.LED(g(12), g(91), "LED_CAN0", "CAN0", "green")
b.LED(g(12), g(96), "LED_CAN1", "CAN1", "green")
b.LED(g(30), g(91), "LED_LOG", "LOG", "yellow")
b.LED(g(30), g(96), "+3V3", "PWR", "red")
for i in range(4):
    b.hole(g(46 + 4 * i), g(93))
b.flags(["GND", "+12V", "+5V", "+3V3", "VIN_T36"], g(66), g(90), dx=g(8))

b.write(OUT)
