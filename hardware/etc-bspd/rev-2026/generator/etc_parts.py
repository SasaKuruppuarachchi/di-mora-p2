"""Footprints, custom symbols and helpers for the ETC/BSPD rev 2026 board.

Style follows daq/hardware/generator/parts.py (2026 DAQ reconstruction).
"""
from schgen import make_box_symbol, Sheet

G = 2.54


def g(n):
    return round(n * G, 4)


FP = dict(
    R="Resistor_SMD:R_0603_1608Metric",
    C="Capacitor_SMD:C_0603_1608Metric",
    C0805="Capacitor_SMD:C_0805_2012Metric",
    C1206="Capacitor_SMD:C_1206_3216Metric",
    CP63="Capacitor_SMD:CP_Elec_6.3x7.7",
    LED="LED_SMD:LED_0603_1608Metric",
    SOD123="Diode_SMD:D_SOD-123",
    SOD323="Diode_SMD:D_SOD-323",
    SMA="Diode_SMD:D_SMA",
    SMB="Diode_SMD:D_SMB",
    SOT23="Package_TO_SOT_SMD:SOT-23",
    SOT235="Package_TO_SOT_SMD:SOT-23-5",
    SOT323="Package_TO_SOT_SMD:SOT-323_SC-70",
    SOT89="Package_TO_SOT_SMD:SOT-89-3",
    SOIC8="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
    SOIC14="Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
    R78E="Converter_DCDC:Converter_DCDC_RECOM_R-78E-0.5_THT",
    PTC="Fuse:Fuse_1206_3216Metric",
    L47="Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm",
    TRIM="Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical",
    RELAY="Relay_THT:Relay_SPDT_Omron-G5Q-1",
    SW="Button_Switch_SMD:SW_SPST_TL3342",
    SJ="Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
    TP="TestPoint:TestPoint_THTPad_D1.5mm_Drill0.7mm",
    MF2="Connector_Molex:Molex_Micro-Fit_3.0_43650-0215_1x02_P3.00mm_Vertical",
    MF3="Connector_Molex:Molex_Micro-Fit_3.0_43650-0315_1x03_P3.00mm_Vertical",
    MF4="Connector_Molex:Molex_Micro-Fit_3.0_43650-0415_1x04_P3.00mm_Vertical",
    MF6="Connector_Molex:Molex_Micro-Fit_3.0_43650-0615_1x06_P3.00mm_Vertical",
    MF2x4="Connector_Molex:Molex_Micro-Fit_3.0_43045-0812_2x04_P3.00mm_Vertical",
    HOLE="MountingHole:MountingHole_3.2mm_M3",
    T32="ETC_2026:Teensy32_Module",
)

BI, PI, PO, PA, IN, OUT, NCT = "bidirectional", "power_in", "power_out", "passive", "input", "output", "no_connect"


def teensy32():
    """Same symbol as the DAQ wheel board (daq/hardware/generator/parts.py), DIP-order pad numbers."""
    left = [(1, "GND", PI)] + [(i + 2, n, BI) for i, n in enumerate([
        "D0/RX1", "D1/TX1", "D2", "D3/CAN_TX", "D4/CAN_RX", "D5/PWM", "D6/PWM", "D7/RX3", "D8/TX3",
        "D9/PWM", "D10/PWM", "D11/MOSI", "D12/MISO"])]
    right = [(28, "VIN", PI), (27, "AGND", PA), (26, "3.3V", PO)] + \
        [(25 - i, n, BI) for i, n in enumerate([
            "D23/A9", "D22/A8", "D21/A7", "D20/A6", "D19/A5/SCL0", "D18/A4/SDA0", "D17/A3",
            "D16/A2", "D15/A1", "D14/A0", "D13/LED"])]
    return make_box_symbol("Teensy3.2", left, right, width=35.56, ref="A",
                           footprint=FP["T32"], value="Teensy 3.2",
                           descr="PJRC Teensy 3.2 (MK20DX256, 72 MHz, 1x FlexCAN on pins 3/4) on 2x14 sockets; "
                                 "pad numbers in DIP order (1 = GND next to USB, 28 = VIN)",
                           datasheet="https://www.pjrc.com/teensy/card7a_rev1.pdf")


class Board(Sheet):
    """Sheet with auto-numbered references and two-pin part helpers."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.cnt = {}

    def ref(self, p):
        self.cnt[p] = self.cnt.get(p, 0) + 1
        return f"{p}{self.cnt[p]}"

    def R(self, val, x, y, a, b, src="2026", fp=None):
        """horizontal resistor, pin1 left"""
        r = self.ref("R")
        self.add("Device:R", r, val, x, y, {"1": a, "2": b}, r=90, fp=fp or FP["R"], src=src)
        return r

    def Rv(self, val, x, y, a, b, src="2026", fp=None):
        """vertical resistor, pin1 top"""
        r = self.ref("R")
        self.add("Device:R", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["R"], src=src)
        return r

    def Cv(self, val, x, y, a, b="GND", src="2026", fp=None, pol=False):
        """vertical capacitor, pin1 top"""
        r = self.ref("C")
        if pol:
            self.add("Device:C_Polarized", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["CP63"], src=src)
        else:
            self.add("Device:C", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["C"], src=src)
        return r

    def LED(self, x, y, sig, label, color="green", src="2026", rval="1k"):
        """sig -> R -> LED -> GND, horizontal"""
        self.R(rval, x, y, sig, "~" + sig + "_LED", src=src)
        ref = self.ref("D")
        self.add("Device:LED", ref, f"{label} ({color})", x + g(5), y, {"1": "GND", "2": "~" + sig + "_LED"}, r=180,
                 fp=FP["LED"], src=src)
        return ref

    def TP(self, net, x, y):
        ref = self.ref("TP")
        self.add("Connector:TestPoint", ref, net, x, y, {"1": net}, fp=FP["TP"], src="2026 test point")
        return ref

    def hole(self, x, y):
        ref = self.ref("H")
        self.add("Mechanical:MountingHole", ref, "M3", x, y, {}, fp=FP["HOLE"], src="2026")

    def flags(self, nets, x, y, dx=g(6)):
        for i, n in enumerate(nets):
            self.pwr_flag(n, x + i * dx, y)
