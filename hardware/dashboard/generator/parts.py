"""Custom symbols, footprints and helpers for the dashboard (2026 reconstruction).

The Board helper is the same as daq/hardware/generator/parts.py, so the dashboard schematic
looks and builds like the DAQ boards.
"""
from schgen import make_box_symbol, Sheet

G = 2.54


def g(n):
    return round(n * G, 4)


FP = dict(
    R="Resistor_SMD:R_0805_2012Metric",
    R1206="Resistor_SMD:R_1206_3216Metric",
    C="Capacitor_SMD:C_0805_2012Metric",
    C1206="Capacitor_SMD:C_1206_3216Metric",
    CP8="Capacitor_SMD:CP_Elec_8x10",
    CP63="Capacitor_SMD:CP_Elec_6.3x7.7",
    LED="LED_SMD:LED_0805_2012Metric",
    LED1206="LED_SMD:LED_1206_3216Metric",
    SOD123="Diode_SMD:D_SOD-123",
    SMB="Diode_SMD:D_SMB",
    SOT23="Package_TO_SOT_SMD:SOT-23",
    SOT235="Package_TO_SOT_SMD:SOT-23-5",
    SOIC18W="Package_SO:SOIC-18W_7.5x11.6mm_P1.27mm",
    SJ="Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
    MF2="Connector_Molex:Molex_Micro-Fit_3.0_43650-0215_1x02_P3.00mm_Vertical",
    MF4="Connector_Molex:Molex_Micro-Fit_3.0_43650-0415_1x04_P3.00mm_Vertical",
    MF6="Connector_Molex:Molex_Micro-Fit_3.0_43650-0615_1x06_P3.00mm_Vertical",
    MF2x5="Connector_Molex:Molex_Micro-Fit_3.0_43045-1012_2x05_P3.00mm_Vertical",
    PH3="Connector_JST:JST_PH_B3B-PH-K_1x03_P2.00mm_Vertical",
    PH7="Connector_JST:JST_PH_B7B-PH-K_1x07_P2.00mm_Vertical",
    PTC="Fuse:Fuse_1812_4532Metric",
    L7028="Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm",
    HOLE="MountingHole:MountingHole_3.2mm_M3",
    TP="TestPoint:TestPoint_Pad_D1.5mm",
    T35="DASH_2026:Teensy35_Module",
    OLED="DASH_2026:OLED_2.42in_7pin",
    BACKPACK="DASH_2026:Adafruit_878_Backpack",
)

BI, PI, PO, PA, IN, OUT, NCT = "bidirectional", "power_in", "power_out", "passive", "input", "output", "no_connect"


def teensy35():
    """Teensy 3.5 outer pins, DIP-order pad numbers (same layout as the DAQ Teensy 3.6 symbol)."""
    left = [(1, "GND", PI)] + [(i + 2, n, BI) for i, n in enumerate([
        "D0/RX1", "D1/TX1", "D2", "D3/CAN0TX", "D4/CAN0RX", "D5", "D6", "D7/RX3", "D8/TX3",
        "D9/RX2", "D10/TX2", "D11/MOSI0", "D12/MISO0"])] + [(15, "3.3V", PO)] + \
        [(i + 16, n, BI) for i, n in enumerate([
            "D24", "D25", "D26", "D27", "D28", "D29", "D30", "D31/A12", "D32/A13"])]
    right = [(48, "VIN", PI), (47, "AGND", PA), (46, "3.3V", PO)] + \
        [(45 - i, n, BI) for i, n in enumerate([
            "D23/A9", "D22/A8", "D21/A7", "D20/A6", "D19/A5/SCL0", "D18/A4/SDA0", "D17/A3",
            "D16/A2", "D15/A1", "D14/A0", "D13/LED"])] + [(34, "GND", PI), (33, "A22/DAC1", BI), (32, "A21/DAC0", BI)] + \
        [(31 - i, n, BI) for i, n in enumerate([
            "D39/A20", "D38/SDA1/A19", "D37/SCL1/A18", "D36/A17", "D35/A16", "D34/A15", "D33/A14"])]
    return make_box_symbol("Teensy3.5", left, right, width=40.64, ref="A",
                           footprint=FP["T35"], value="Teensy 3.5",
                           descr="PJRC Teensy 3.5 (MK64FX512, 120 MHz, 1x FlexCAN, 5 V tolerant digital I/O) on 2x24 "
                                 "sockets; header pad numbers follow DIP order",
                           datasheet="https://www.pjrc.com/teensy/card8a_rev2.pdf")


def oled_module():
    left = [(1, "GND", PI), (2, "VCC", PI), (3, "SCL", IN), (4, "SDA", BI), (5, "RES", IN), (6, "DC/SA0", IN),
            (7, "CS", IN)]
    return make_box_symbol("OLED_2.42_SSD1309", left, [], width=25.4, ref="J", value="2.42in OLED 128x64 (SSD1309)",
                           footprint=FP["OLED"],
                           descr="2.42 in 128x64 OLED module (SSD1309), I2C mode, on a 1x7 socket. 2018 CAD part "
                                 "'DisplayOLED' (73 x 42 mm envelope); the exact 2018 module is not recorded")


def backpack():
    left = [(1, "+", PI), (2, "-", PI), (3, "D(SDA)", BI), (4, "C(SCL)", IN)]
    return make_box_symbol("Adafruit_7seg_Backpack", left, [], width=27.94, ref="J",
                           value="Adafruit 0.56in 4-digit 7-seg backpack",
                           footprint=FP["BACKPACK"],
                           descr="Adafruit 0.56 in 4-digit 7-segment display with HT16K33 I2C backpack (PID 878), "
                                 "I2C 0x70, on a 1x4 socket (pins + - D C). 2018 CAD part 'AdafruitRdig7Seg'",
                           datasheet="https://learn.adafruit.com/adafruit-led-backpack/downloads")


class Board(Sheet):
    """Sheet with auto-numbered references and part helpers (as in the DAQ generator)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.cnt = {}

    def ref(self, p):
        self.cnt[p] = self.cnt.get(p, 0) + 1
        return f"{p}{self.cnt[p]}"

    def R(self, val, x, y, a, b, src="2026", mpn="", fp=None):
        r = self.ref("R")
        self.add("Device:R", r, val, x, y, {"1": a, "2": b}, r=90, fp=fp or FP["R"], src=src, mpn=mpn)
        return r

    def Rv(self, val, x, y, a, b, src="2026", fp=None):
        r = self.ref("R")
        self.add("Device:R", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["R"], src=src)
        return r

    def Cv(self, val, x, y, a, b="GND", src="2026", fp=None, pol=False, mpn=""):
        r = self.ref("C")
        if pol:
            self.add("Device:C_Polarized", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["CP8"], src=src, mpn=mpn)
        else:
            self.add("Device:C", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["C"], src=src, mpn=mpn)
        return r

    def Lh(self, val, x, y, a, b, src="2026", fp=None, mpn=""):
        r = self.ref("L")
        self.add("Device:L", r, val, x, y, {"1": a, "2": b}, r=90, fp=fp or FP["L7028"], src=src, mpn=mpn)
        return r

    def D(self, sym, val, x, y, k, a, r=180, fp=None, src="2026", mpn=""):
        ref = self.ref("D")
        self.add(sym, ref, val, x, y, {"1": k, "2": a}, r=r, fp=fp, src=src, mpn=mpn)
        return ref

    def Q(self, sym, val, x, y, gate, drain, source, src="2026", mpn=""):
        ref = self.ref("Q")
        self.add(sym, ref, val, x, y, {"1": gate, "3": drain, "2": source}, fp=FP["SOT23"], src=src, mpn=mpn)
        return ref

    def LEDh(self, x, y, anode, cathode, label, fp=None, src="2026"):
        ref = self.ref("D")
        self.add("Device:LED", ref, label, x, y, {"1": cathode, "2": anode}, r=180, fp=fp or FP["LED"], src=src)
        return ref

    def hole(self, x, y):
        ref = self.ref("H")
        self.add("Mechanical:MountingHole", ref, "M3", x, y, {}, fp=FP["HOLE"], src="2026")

    def tp(self, net, x, y):
        ref = self.ref("TP")
        self.add("Connector:TestPoint", ref, net, x, y, {"1": net}, fp=FP["TP"], src="2026")

    def flags(self, nets, x, y, dx=g(5)):
        for i, n in enumerate(nets):
            self.pwr_flag(n, x + i * dx, y)
