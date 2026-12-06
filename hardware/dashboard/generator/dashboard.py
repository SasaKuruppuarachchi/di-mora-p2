"""DI-MORA P2 dashboard schematic, 2026 reconstruction.

usage: KICAD_SYMBOL_DIR=<kicad 9 symbols> python3 -I dashboard.py <outdir>

Every part carries a Provenance field: "2018 ..." when the fact comes from a surviving 2018
source, "2026 ..." when it is a reconstruction choice. Sources (see ../README.md):
  TSR  = TSR work.pdf (training report), PROG = Electrical_Final_Progress.pdf (progress review),
  CAD  = Dash.SLDASM component list (cad_recovery/ref_tree.txt), BLOG = 2018-04-20 dashboard post,
  GCU  = hardware/gear-shift-controller/connectors.yaml (2026 sibling board).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts import *  # noqa

OUT = sys.argv[1]
S_MCU = "2018 Teensy 3.5 for the dash, only 5 V-tolerant MCU of the six compared (TSR p.16-17 Table 2)"
S_CAN1 = "2018 dash is a CAN1 node (TSR Fig.13 PDF p.25; PROG slide 3)"
S_CAD = "2018 part listed in Dash.SLDASM (CAD)"

b = Board("dashboard", "Dashboard (DI-MORA P2, 2026 reconstruction)", paper="A1", rev="R1-2026",
          comments=["DI-MORA P2 dashboard, 2026 reconstruction, K.A.S. Kuruppuarachchi",
                    "2018 facts: Teensy 3.5, CAN1 node, NeoPixel shift lights, Adafruit 4-digit backpack, gear digit, OLED",
                    "Original Altium files and firmware lost; connectors: hardware/dashboard/connectors.yaml",
                    "NOT the original design: see hardware/dashboard/README.md (provenance table)"])
b.add_custom(teensy35())
b.add_custom(oled_module())
b.add_custom(backpack())



class At:
    """block origin helper: P(x, y) in grid units relative to the block origin"""

    def __init__(self, ox, oy):
        self.ox, self.oy = ox, oy

    def __call__(self, x, y):
        return g(self.ox + x), g(self.oy + y)


def R(val, p, a, bb, **k):
    return b.R(val, p[0], p[1], a, bb, **k)


def Rv(val, p, a, bb, **k):
    return b.Rv(val, p[0], p[1], a, bb, **k)


def Cv(val, p, a, bb="GND", **k):
    return b.Cv(val, p[0], p[1], a, bb, **k)


def cond(P, x, y, line, out, rpu, rser, c, pu="+5V"):
    """pull-up rpu from line to pu ; series rser line -> out ; c from out to GND.
    The two resistors share one stub end, so the line label sits once between them."""
    R(rpu, P(x, y), pu, line)
    R(rser, P(x + 5, y), "~" + line, out)
    Cv(c, P(x + 13, y + 2.5), out)


def led(P, x, y, rval, top, mid, bottom_net, label, fp=None):
    """top -[R]- LED -> bottom_net, R and LED joined by a shared stub (no label)"""
    R(rval, P(x, y), top, "~" + mid)
    b.LEDh(*P(x + 5, y), "~" + mid, bottom_net, label, fp=fp)


# =========================================================== 1. power (x 4..132, y 4..60)
P = At(4, 4)
b.box(*P(0, 0), *P(128, 56), "1. 12 V input protection and 5 V / 3 A buck (sized for the NeoPixel worst case)")
b.add("Connector_Generic:Conn_01x04", "J1", "CAN1 + 12V (Micro-Fit 1x4)", *P(8, 14),
      {"1": "CAN_L", "2": "CAN_H", "3": "GND", "4": "+12V_IN"}, fp=FP["MF4"],
      src="2018 CAN node pinout 1 CANL 2 CANH 3 GND 4 +12V (TSR Fig.17 P4/P5); Micro-Fit 2026")
b.add("Device:Polyfuse", "F1", "2.6A hold 16V 1812 PTC", *P(22, 10), {"1": "+12V_IN", "2": "12V_F"}, r=90, fp=FP["PTC"],
      src="2026 (Littelfuse 1812L260/16 product page, Active: 2.6 A hold, 5 A trip, 16 V, 100 A)", mpn="Littelfuse 1812L260/16DR")
b.Q("Transistor_FET:Si2319CDS", "Si2319CDS", *P(34, 11), "Q1_G", "12V_F", "+12V",
    src="2026 reverse-polarity P-FET (-40 V)")
b.D("Device:D_Zener", "BZT52C15", *P(42, 20), "+12V", "Q1_G", r=270, fp=FP["SOD123"], src="2026 Vgs clamp")
Rv("10k", P(34, 22), "Q1_G", "GND")
b.D("Device:D_TVS", "SMBJ20A", *P(50, 20), "+12V", "GND", r=270, fp=FP["SMB"],
    src="2026 TVS (unidirectional, Vc 32 V < LMR33630 36 V)")
Cv("47u 35V", P(56, 20), "+12V", pol=True, fp=FP["CP63"])
Cv("4.7u 50V", P(62, 20), "+12V", fp=FP["C1206"])
Cv("4.7u 50V", P(68, 20), "+12V", fp=FP["C1206"])
Cv("100n 50V", P(74, 20), "+12V")
b.text("Input: 2 A PTC, P-FET reverse protection, SMBJ20A TVS.\nWorst case 1.6 A at 10 V (32 LEDs full white).", *P(4, 30))
led(P, 6, 44, "2.2k", "+5V", "PWRLED_A", "GND", "5V (green)")
R("100k", P(6, 52), "+3V3", "PG_5V")

b.add("Regulator_Switching:LMR33630ADDA", "U1", "LMR33630ADDA", *P(96, 16),
      {"VIN": "+12V", "EN": "BUCK_EN", "VCC": "BUCK_VCC", "GND": "GND", "BOOT": "BUCK_BOOT", "SW": "BUCK_SW",
       "FB": "BUCK_FB", "PG": "PG_5V"}, src="2026 3 A synchronous buck, 400 kHz")
Rv("100k", P(82, 30), "+12V", "BUCK_EN")
Rv("22k", P(82, 35), "BUCK_EN", "GND")
b.text("EN: UVLO ~6.7 V", *P(84, 40))
Cv("1u", P(90, 34), "BUCK_VCC")
Cv("100n", P(112, 30), "BUCK_BOOT", "BUCK_SW")
b.Lh("10uH 6A", *P(118, 10), "BUCK_SW", "+5V", mpn="Bourns SRP7028A-100M",
     src="2026 (Bourns SRP7028A datasheet: Isat 6.0 A at -20 % L, Irms 3.5 A at +40 K, DCR 85 mOhm max)")
Rv("100k 1%", P(100, 34), "+5V", "BUCK_FB")
Rv("24.9k 1%", P(100, 39), "BUCK_FB", "GND")
b.text("Vout = 1.0 V x (1 + 100k/24.9k) = 5.02 V", *P(88, 48))
Cv("22u 16V", P(106, 44), "+5V", fp=FP["C1206"])
Cv("22u 16V", P(111, 44), "+5V", fp=FP["C1206"])
Cv("22u 16V", P(116, 44), "+5V", fp=FP["C1206"])
Cv("470u 10V", P(122, 44), "+5V", pol=True, fp=FP["CP8"], src="2026 NeoPixel bulk (Adafruit guide)")
Cv("100n", P(122, 22), "+5V")
b.text("5 V budget (worst case): 32 NeoPixels x 60 mA = 1.92 A,\n7-seg backpack 0.2 A, Teensy + CAN + LEDs 0.25 A\n"
       "= 2.4 A of 3 A", *P(60, 2))

# =========================================================== 2. CAN (x 136..194, y 4..60)
P = At(136, 4)
b.box(*P(0, 0), *P(58, 56), "2. CAN1 transceiver (5 V bus, 3.3 V logic)")
b.add("Interface_CAN_LIN:MCP2562-E-SN", "U2", "MCP2562-E/SN", *P(18, 18),
      {"TXD": "CAN_TXD", "RXD": "CAN_RXD", "Vio": "+3V3", "STBY": "CAN_STBY", "VDD": "+5V", "VSS": "GND",
       "CANH": "CAN_H", "CANL": "CAN_L"}, src=S_CAN1 + "; transceiver 2026 (as the DAQ wheel board)")
Rv("10k", P(6, 38), "CAN_STBY", "GND")
Cv("100n", P(14, 40), "+5V")
Cv("100n", P(20, 40), "+3V3")
b.add("Power_Protection:NUP2105L", b.ref("D"), "NUP2105L", *P(44, 14), {"1": "CAN_H", "2": "CAN_L", "3": "GND"},
      src="2026 CAN ESD")
b.add("Jumper:SolderJumper_2_Open", "JP1", "TERM (far end only)", *P(38, 36), {"1": "CAN_H", "2": "CAN_TERM"},
      fp=FP["SJ"], src="2026")
R("120R", P(38, 46), "CAN_TERM", "CAN_L")

# =========================================================== 5. displays (x 198..274, y 4..60)
P = At(198, 4)
b.box(*P(0, 0), *P(76, 56), "5. Displays: 4-digit backpack (I2C0, 5 V) and OLED (I2C1, 3.3 V)")
b.add("Adafruit_7seg_Backpack", "J8", "Adafruit 0.56in 4-digit backpack", *P(16, 12),
      {1: "+5V", 2: "GND", 3: "I2C_SDA", 4: "I2C_SCL"}, custom=True, fp=FP["BACKPACK"],
      src=S_CAD + " 'AdafruitRdig7Seg' (HT16K33, I2C 0x70)")
Rv("4.7k", P(40, 12), "+5V", "I2C_SDA")
Rv("4.7k", P(48, 12), "+5V", "I2C_SCL")
b.add("OLED_2.42_SSD1309", "J7", "2.42in OLED 128x64 (SSD1309, I2C 0x3C)", *P(16, 36),
      {1: "GND", 2: "+3V3", 3: "OLED_SCL", 4: "OLED_SDA", 5: "OLED_RST", 6: "GND", 7: "GND"}, custom=True,
      fp=FP["OLED"], src=S_CAD + " 'DisplayOLED' (73 x 42 mm); module type 2026")
Rv("4.7k", P(40, 34), "+3V3", "OLED_SDA")
Rv("4.7k", P(48, 34), "+3V3", "OLED_SCL")
Rv("10k", P(56, 34), "+3V3", "OLED_RST")
Cv("10u", P(64, 36), "+3V3", fp=FP["C1206"])
Cv("100n", P(70, 36), "+3V3")
b.text("Separate buses: a hung OLED cannot stop the 4-digit readout.\nOLED and pull-ups on the Teensy 3V3 regulator "
       "(~100 mA of 250 mA).", *P(2, 50))

# =========================================================== misc (x 278..330, y 4..60)
P = At(278, 4)
b.box(*P(0, 0), *P(50, 56), "Mounting, test points, power flags")
for i in range(5):
    b.hole(*P(6 + 8 * i, 10))
for i, n in enumerate(["+12V", "+5V", "+3V3", "GND"]):
    b.tp(n, *P(6 + 10 * i, 24))
b.flags(["GND", "+12V", "+5V", "VIN_T35"], *P(6, 38), dx=g(10))

# =========================================================== 3. MCU (x 4..96, y 64..140)
P = At(4, 64)
b.box(*P(0, 0), *P(92, 76), "3. Teensy 3.5 (USB on the board edge for flashing)")
b.add("Teensy3.5", "A1", "Teensy 3.5", *P(46, 32), {
    1: "GND", 2: None, 3: None, 4: "SDC_IN", 5: "CAN_TXD", 6: "CAN_RXD", 7: "LED_CAN", 8: "WARN_DRV",
    9: "CAN_STBY", 10: "NEO_3V3", 11: "PBTN1_IN", 12: "PBTN2_IN", 13: "PBTN3_IN", 14: "GREEN_IN", 15: "+3V3",
    16: "SEG_A", 17: "SEG_B", 18: "SEG_C", 19: "SEG_D", 20: "SEG_E", 21: "SEG_F", 22: "SEG_G", 23: "SEG_DP",
    24: "MAP_IN",
    48: "VIN_T35", 47: "GND", 46: None, 45: "GEAR_PWM", 44: "WLED_DRV", 43: "CLUTCH_ADC", 42: "VBAT_ADC",
    41: "I2C_SCL", 40: "I2C_SDA", 39: "WBTNR_IN", 38: "WBTNL_IN", 37: "PADDN_IN", 36: "PADUP_IN", 35: None,
    34: "GND", 33: None, 32: None, 31: "ALS_ADC", 30: "OLED_SDA", 29: "OLED_SCL", 28: "OLED_RST", 27: "PG_5V",
    26: "NBTN_IN", 25: None},
    custom=True, fp=FP["T35"], src=S_MCU + "; pin use 2026 (connectors.yaml / firmware pins.h)")
b.D("Diode:MBR0520", "MBR0520", *P(12, 64), "VIN_T35", "+5V", fp=FP["SOD123"], src="2026 (VIN/VUSB isolation)")
b.text("Cut the VIN-VUSB pad link on the Teensy 3.5:\nMBR0520 keeps USB 5 V off the 12 V-derived rail.\n"
       "Wire (SDA0/SCL0, pins 18/19) runs at 5 V: the Teensy 3.5 digital pins are 5 V tolerant.", *P(22, 64))

# =========================================================== 4. NeoPixels (x 100..196, y 64..140)
P = At(100, 64)
b.box(*P(0, 0), *P(96, 76), "4. Shift lights: 8x WS2812B + expansion (5 V level shift, 330R)")
b.add("74xGxx:74AHCT1G125", "U3", "74AHCT1G125", *P(12, 12),
      {"1": "GND", "2": "NEO_3V3", "4": "NEO_5V", "5": "+5V", "3": "GND"}, fp=FP["SOT235"],
      src="2026 3.3 V -> 5 V data (WS2812B VIH = 0.7 VDD)")
Cv("100n", P(26, 14), "+5V")
R("330R", P(38, 12), "NEO_5V", "NEO_D1", src="2026 series resistor (Adafruit NeoPixel guide)")
for i in range(8):
    x, y = 12 + 22 * (i % 4), 34 if i < 4 else 56
    b.add("LED:WS2812B", b.ref("D"), "WS2812B", *P(x, y),
          {"DIN": f"NEO_D{i + 1}", "DOUT": f"NEO_D{i + 2}", "VDD": "+5V", "VSS": "GND"},
          src=S_CAD + " '8 neopixel' (8 shift LEDs, BLOG); on-board LEDs 2026")
    Cv("100n", P(x + 9, y + 4), "+5V")
R("100R", P(52, 72), "NEO_D9", "NEO_EXT")
b.add("Connector_Generic:Conn_01x03", "J6", "NeoPixel expansion (JST-PH 3)", *P(84, 14),
      {"1": "+5V_EXT", "2": "NEO_EXT", "3": "GND"}, fp=FP["PH3"],
      src="2018 CAD has 4x 8-LED sticks; expansion for the other 24 (2026)")
b.add("Device:Polyfuse", "F2", "1.5A hold 12V 1812 PTC", *P(64, 10), {"1": "+5V", "2": "+5V_EXT"}, r=90, fp=FP["PTC"],
      src="2026 (Littelfuse 1812L datasheet: 1.5 A hold, 3.0 A trip, 12 V, 100 A)", mpn="Littelfuse 1812L150/12DR")

# =========================================================== 6. gear digit (x 200..330, y 64..140)
P = At(200, 64)
b.box(*P(0, 0), *P(130, 76), "6. Gear digit: 1.5 in common-anode 7-segment, ULN2803A sinks, PWM anode switch")
b.add("Display_Character:SA15-11SRWA", "U4", "SA15-11SRWA (1.5 in, red)", *P(16, 30),
      {"A": "SEGK_A", "B": "SEGK_B", "C": "SEGK_C", "D": "SEGK_D", "E": "SEGK_E", "F": "SEGK_F", "G": "SEGK_G",
       "DP": "SEGK_DP", "CA": "GEAR_CA"},
      src="2018 'Gear Digit' (CAD, single large digit; photos); 1.5 in Kingbright part 2026")
segs = ["A", "B", "C", "D", "E", "F", "G", "DP"]
for i, s in enumerate(segs):
    R("680R" if s == "DP" else "560R", P(42, 10 + 6 * i), f"SEGK_{s}", f"SEGO_{s}", fp=FP["R1206"],
      src="2026: (Vbat - 0.8 V - Vf) / R, Vf 3.6 V typ (2 chips) per segment, 1.8 V DP (Kingbright SA15-11SRWA "
          "datasheet): 13.6/13.8 mA at 12 V, 17.9/17.4 mA at 14.4 V (max 30 mA)")
b.add("Transistor_Array:ULN2803A", "U5", "ULN2803A", *P(74, 30),
      dict([(f"I{i + 1}", f"SEG_{s}") for i, s in enumerate(segs)] + [(f"O{i + 1}", f"SEGO_{s}") for i, s in enumerate(segs)] +
           [("GND", "GND"), ("COM", "+12V")]), fp=FP["SOIC18W"], src="2026")
b.Q("Transistor_FET:Si2319CDS", "Si2319CDS", *P(112, 14), "GEAR_G", "GEAR_CA", "+12V", src="2026 anode PWM switch")
Rv("10k", P(104, 22), "+12V", "GEAR_G")
Rv("10k", P(112, 32), "GEAR_G", "GEAR_N")
b.Q("Transistor_FET:2N7002", "2N7002", *P(112, 46), "GEAR_PWM", "GEAR_N", "GND")
Rv("100k", P(102, 52), "GEAR_PWM", "GND")
b.text("Vgs = -Vbat/2. Segment current 14 mA at 12 V, 18 mA at 14.4 V (SA15-11SRWA Vf 3.6 V).\nPWM on GEAR_PWM sets the brightness.", *P(4, 66))

# =========================================================== 7. wheel and GCU (x 4..124, y 144..218)
P = At(4, 144)
b.box(*P(0, 0), *P(120, 74), "7. Steering wheel (J2) and pass-through to the gear-shift controller (J3)")
b.add("Connector_Generic:Conn_02x05_Top_Bottom", "J2", "Steering wheel (Micro-Fit 2x5)", *P(10, 16),
      {"1": "PAD_UP", "2": "PAD_DN", "3": "NBTN", "4": "CLUTCH_PAD", "5": "+5V_SENS", "6": "GND", "7": "WBTN_L",
       "8": "WBTN_R", "9": "WLED", "10": "GND"}, fp=FP["MF2x5"],
      src="2018 wheel has 2 push-buttons and paddle micro-switches (CAD SteeringWheelAssembly); pinout 2026")
b.add("Connector_Generic:Conn_01x06", "J3", "To GCU J2 (Micro-Fit 1x6)", *P(10, 40),
      {"1": "PAD_UP", "2": "PAD_DN", "3": "NBTN", "4": "CLUTCH_PAD", "5": "+5V_SENS", "6": "GND"}, fp=FP["MF6"],
      src="2018 paddles signal the gear controller (BLOG); pinout = GCU J2")
b.add("Power_Protection:SP0504BAHT", "U6", "SP0504BAHT", *P(12, 62),
      {"1": "PAD_UP", "3": "PAD_DN", "4": "NBTN", "5": "CLUTCH_PAD", "2": "GND"}, src="2026 ESD")
b.add("Power_Protection:SP0504BAHT", "U7", "SP0504BAHT", *P(28, 62),
      {"1": "WBTN_L", "3": "WBTN_R", "4": "WLED", "5": "PBTN1", "2": "GND"}, src="2026 ESD")
for i, (ln, out) in enumerate([("PAD_UP", "PADUP_IN"), ("PAD_DN", "PADDN_IN"), ("NBTN", "NBTN_IN")]):
    cond(P, 40, 8 + 9 * i, ln, out, "100k", "10k", "10n")
R("100k", P(40, 36), "CLUTCH_PAD", "CLUTCH_ADC")
Rv("200k", P(50, 42), "CLUTCH_ADC", "GND")
Cv("10n", P(56, 42), "CLUTCH_ADC")
for i, (ln, out) in enumerate([("WBTN_L", "WBTNL_IN"), ("WBTN_R", "WBTNR_IN")]):
    cond(P, 76, 8 + 9 * i, ln, out, "4.7k", "1k", "100n")
b.Q("Transistor_FET:2N7002", "2N7002", *P(84, 36), "WLED_DRV", "WLED", "GND")
Rv("100k", P(76, 42), "WLED_DRV", "GND")
b.text("Paddle / neutral / clutch belong to the GCU (2.2k pull-ups there);\n"
       "the dash only taps them (10k / 100k) and never drives them.", *P(44, 62))

# =========================================================== 8. panel, sense, indicators (x 128..284, y 144..218)
P = At(128, 144)
b.box(*P(0, 0), *P(156, 74), "8. Panel controls, shutdown sense, battery, ambient light, warning LEDs")
b.add("Connector_Generic:Conn_01x07", "J5", "Dash panel (JST-PH 7)", *P(8, 16),
      {"1": "PBTN1", "2": "PBTN2", "3": "PBTN3", "4": "GREEN_BTN", "5": "MAP_SW", "6": "GND", "7": "GND"}, fp=FP["PH7"],
      src="2018 panel parts: 3x Micro Push, 'Boton azul', guarded toggle (CAD); functions 2026")
b.add("Power_Protection:SP0504BAHT", "U8", "SP0504BAHT", *P(10, 40),
      {"1": "PBTN2", "3": "PBTN3", "4": "GREEN_BTN", "5": "MAP_SW", "2": "GND"}, src="2026 ESD")
for i, (ln, out) in enumerate([("PBTN1", "PBTN1_IN"), ("PBTN2", "PBTN2_IN"), ("PBTN3", "PBTN3_IN"),
                               ("GREEN_BTN", "GREEN_IN"), ("MAP_SW", "MAP_IN")]):
    col, row = (30, i) if i < 3 else (58, i - 3)
    cond(P, col, 8 + 12 * row, ln, out, "4.7k", "1k", "100n")
b.add("Connector_Generic:Conn_01x02", "J4", "SDC sense (Micro-Fit 1x2)", *P(8, 58),
      {"1": "SDC_SENSE", "2": "GND"}, fp=FP["MF2"], src="2018 E-stop on the dash (CAD); sense-only input 2026")
R("27k", P(22, 58), "SDC_SENSE", "SDC_IN")
Rv("10k", P(32, 63), "SDC_IN", "GND")
Cv("100n", P(38, 63), "SDC_IN")
b.add("Diode:BAT54S", b.ref("D"), "BAT54S", *P(46, 63), {"1": "GND", "3": "SDC_IN", "2": "+3V3"}, src="2026 clamp")
R("100k 1%", P(92, 8), "+12V", "VBAT_ADC")
Rv("10k 1%", P(100, 13), "VBAT_ADC", "GND")
Cv("100n", P(106, 13), "VBAT_ADC")
b.add("Sensor_Optical:TEPT4400", b.ref("Q"), "TEPT4400", *P(92, 28), {"1": "+3V3", "2": "ALS_ADC"},
      src="2026 ambient light for daylight brightness (BLOG: 'hard to read in daylight')")
Rv("10k", P(100, 33), "ALS_ADC", "GND")
Cv("100n", P(106, 33), "ALS_ADC")
led(P, 120, 8, "150R", "+5V", "WARN_A", "WARN_K", "WARN (red)", fp=FP["LED1206"])
b.Q("Transistor_FET:2N7002", "2N7002", *P(140, 16), "WARN_DRV", "WARN_K", "GND")
Rv("100k", P(132, 22), "WARN_DRV", "GND")
led(P, 120, 40, "330R", "LED_CAN", "CANLED_A", "GND", "CAN (green)")
b.text("SDC sense: 12 V -> 3.24 V, clamped to 3V3; read-only, the E-stop is\nwired in the shutdown circuit, not through "
       "this board.", *P(58, 62))

nets = b.write(OUT)
