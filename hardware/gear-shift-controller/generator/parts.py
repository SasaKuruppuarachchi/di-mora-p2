"""Custom symbols, footprint names and part helpers for the gear-shift controller.

Board helper class follows daq/hardware/generator/parts.py (same conventions), with
0603 passives by default and DNP support.
"""
from schgen import make_box_symbol, Sheet

G = 2.54


def g(n):
    return round(n * G, 4)


FP = dict(
    R="Resistor_SMD:R_0603_1608Metric",
    R0805="Resistor_SMD:R_0805_2012Metric",
    R1206="Resistor_SMD:R_1206_3216Metric",
    R2512="Resistor_SMD:R_2512_6332Metric",
    C="Capacitor_SMD:C_0603_1608Metric",
    C0805="Capacitor_SMD:C_0805_2012Metric",
    C1206="Capacitor_SMD:C_1206_3216Metric",
    C1210="Capacitor_SMD:C_1210_3225Metric",
    CP125="Capacitor_THT:CP_Radial_D12.5mm_P5.00mm",
    CP63="Capacitor_SMD:CP_Elec_6.3x7.7",
    LED="LED_SMD:LED_0603_1608Metric",
    SOD123="Diode_SMD:D_SOD-123",
    SMA="Diode_SMD:D_SMA",
    SMB="Diode_SMD:D_SMB",
    SMC="Diode_SMD:D_SMC",
    SOT23="Package_TO_SOT_SMD:SOT-23",
    SOT235="Package_TO_SOT_SMD:SOT-23-5",
    SOIC8="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
    SO16="Package_SO:SOIC-16_4.55x10.3mm_P1.27mm",
    SO4="Package_SO:SOIC-4_4.55x2.6mm_P1.27mm",
    DPAK="Package_TO_SOT_SMD:TO-252-2",
    SJ="Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
    MF2="Connector_Molex:Molex_Micro-Fit_3.0_43650-0215_1x02_P3.00mm_Vertical",
    MF4="Connector_Molex:Molex_Micro-Fit_3.0_43650-0415_1x04_P3.00mm_Vertical",
    MF6="Connector_Molex:Molex_Micro-Fit_3.0_43650-0615_1x06_P3.00mm_Vertical",
    MFJ4="Connector_Molex:Molex_Mini-Fit_Jr_5566-04A2_2x02_P4.20mm_Vertical",
    XT30="Connector_AMASS:AMASS_XT30U-F_1x02_P5.0mm_Vertical",
    MINI="Fuse:Fuseholder_Blade_Mini_Keystone_3568",
    PTC="Fuse:Fuse_1206_3216Metric",
    DCDC="Converter_DCDC:Converter_DCDC_XP_POWER-IAxxxxS_THT",
    HOLE="MountingHole:MountingHole_3.2mm_M3",
    T32="GCU_2026:Teensy32_Module",
)

BI, PI, PO, PA, IN, OUT, NCT = "bidirectional", "power_in", "power_out", "passive", "input", "output", "no_connect"


def teensy32():
    left = [(1, "GND", PI)] + [(i + 2, n, BI) for i, n in enumerate([
        "D0/RX1", "D1/TX1", "D2", "D3/CAN_TX", "D4/CAN_RX", "D5/PWM", "D6/PWM", "D7/RX3", "D8/TX3",
        "D9/PWM", "D10/PWM", "D11/MOSI", "D12/MISO"])]
    right_td = [(28, "VIN", PI), (27, "AGND", PA), (26, "3.3V", PO)] + \
        [(25 - i, n, BI) for i, n in enumerate([
            "D23/A9", "D22/A8", "D21/A7", "D20/A6", "D19/A5/SCL0", "D18/A4/SDA0", "D17/A3",
            "D16/A2", "D15/A1", "D14/A0", "D13/LED"])]
    return make_box_symbol("Teensy3.2", left, right_td, width=35.56, ref="A",
                           footprint=FP["T32"], value="Teensy 3.2",
                           descr="PJRC Teensy 3.2 (MK20DX256, 72 MHz, 1x FlexCAN) on 2x14 sockets; pad numbers in DIP order",
                           datasheet="https://www.pjrc.com/teensy/card7a_rev1.pdf")


def nmos_dpak():
    """Logic-level N-MOSFET in TO-252 (DPAK): pad 1 G, pad 2 (tab) D, pad 3 S."""
    return make_box_symbol("NMOS_DPAK", [(1, "G", IN)], [(2, "D", PA), None, (3, "S", PA)], width=10.16,
                           ref="Q", value="IPD50N10S3L-16", footprint=FP["DPAK"],
                           descr="N-MOSFET 100 V, 50 A, 16 mOhm @ 10 V, logic level, AEC-Q101, TO-252 "
                                 "(Infineon IPD50N10S3L-16 or equivalent)",
                           datasheet="https://www.infineon.com/dgdl/Infineon-IPD50N10S3L_16-DS-v01_00-en.pdf")


def tlp291_4():
    """Quad phototransistor opto (TLP291-4, SO16): LEDs on 1..8, transistors on 9..16."""
    left = []
    right = []
    for ch in range(4):
        left += [(1 + 2 * ch, f"A{ch + 1}", PA), (2 + 2 * ch, f"K{ch + 1}", PA)]
        right += [(16 - 2 * ch, f"C{ch + 1}", PA), (15 - 2 * ch, f"E{ch + 1}", PA)]
    return make_box_symbol("TLP291-4", left, right, width=15.24, ref="U", value="TLP291-4",
                           footprint=FP["SO16"],
                           descr="Toshiba TLP291-4 quad transistor-output optocoupler, SO16 (pin 16 = C1, 15 = E1). "
                                 "Isolation option: replaces the 2018 4N35s",
                           datasheet="https://toshiba.semicon-storage.com/info/TLP291-4_datasheet_en_20190617.pdf")


class Board(Sheet):
    """Sheet with auto-numbered references and part helpers."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.cnt = {}

    def ref(self, p):
        self.cnt[p] = self.cnt.get(p, 0) + 1
        return f"{p}{self.cnt[p]}"

    def R(self, val, x, y, a, b, src="2026", mpn="", fp=None, dnp=False):
        """horizontal resistor, pin1 left"""
        r = self.ref("R")
        self.add("Device:R", r, val, x, y, {"1": a, "2": b}, r=90, fp=fp or FP["R"], src=src, mpn=mpn, dnp=dnp)
        return r

    def Rv(self, val, x, y, a, b, src="2026", fp=None, dnp=False, mpn=""):
        """vertical resistor, pin1 top"""
        r = self.ref("R")
        self.add("Device:R", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["R"], src=src, dnp=dnp, mpn=mpn)
        return r

    def Cv(self, val, x, y, a, b="GND", src="2026", fp=None, pol=False, dnp=False, mpn=""):
        """vertical capacitor, pin1 top"""
        r = self.ref("C")
        if pol:
            self.add("Device:C_Polarized", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["CP125"], src=src, dnp=dnp,
                     mpn=mpn)
        else:
            self.add("Device:C", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["C"], src=src, dnp=dnp, mpn=mpn)
        return r

    def D(self, sym, val, x, y, k, a, r=180, fp=None, src="2026", mpn="", dnp=False):
        """diode; r=180: anode left, cathode right. r=270: cathode top"""
        ref = self.ref("D")
        self.add(sym, ref, val, x, y, {"1": k, "2": a}, r=r, fp=fp, src=src, mpn=mpn, dnp=dnp)
        return ref

    def LED(self, x, y, sig, label, color="green", ret="GND", rval="1k", src="2026", rfp=None):
        """sig -> R -> LED -> ret, horizontal"""
        self.R(rval, x, y, sig, "~" + sig + "_A", src=src, fp=rfp)
        ref = self.ref("D")
        self.add("Device:LED", ref, f"{label} ({color})", x + g(5), y, {"1": ret, "2": "~" + sig + "_A"}, r=180,
                 fp=FP["LED"], src=src)
        return ref

    def clamp(self, x, y, net, r=270):
        """BAT54S: net clamped between GND and +3V3 (r=270: COM to the left)"""
        ref = self.ref("D")
        self.add("Diode:BAT54S", ref, "BAT54S", x, y, {"1": "GND", "2": "+3V3", "3": net}, r=r, fp=FP["SOT23"],
                 src="2026 ADC/GPIO clamp")
        return ref

    def hole(self, x, y):
        ref = self.ref("H")
        self.add("Mechanical:MountingHole", ref, "M3", x, y, {}, fp=FP["HOLE"], src="2026")

    def flags(self, nets, x, y, dx=g(6)):
        for i, n in enumerate(nets):
            self.pwr_flag(n, x + i * dx, y)
