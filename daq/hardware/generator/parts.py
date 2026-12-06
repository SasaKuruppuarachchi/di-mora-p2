"""Custom symbols, footprints and small helpers shared by the three DAQ boards."""
from schgen import make_box_symbol, Sheet

G = 2.54


def g(n):
    return round(n * G, 4)


FP = dict(
    R="Resistor_SMD:R_0805_2012Metric",
    C="Capacitor_SMD:C_0805_2012Metric",
    C1206="Capacitor_SMD:C_1206_3216Metric",
    CP8="Capacitor_SMD:CP_Elec_8x10",
    CP63="Capacitor_SMD:CP_Elec_6.3x7.7",
    LED="LED_SMD:LED_0805_2012Metric",
    SOD123="Diode_SMD:D_SOD-123",
    SMA="Diode_SMD:D_SMA",
    SMB="Diode_SMD:D_SMB",
    SOT23="Package_TO_SOT_SMD:SOT-23",
    SOT235="Package_TO_SOT_SMD:SOT-23-5",
    SOIC8="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
    TO220="Package_TO_SOT_THT:TO-220-3_Vertical",
    TO220_2="Package_TO_SOT_THT:TO-220-2_Vertical",
    SJ="Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
    MF2="Connector_Molex:Molex_Micro-Fit_3.0_43650-0215_1x02_P3.00mm_Vertical",
    MF3="Connector_Molex:Molex_Micro-Fit_3.0_43650-0315_1x03_P3.00mm_Vertical",
    MF4="Connector_Molex:Molex_Micro-Fit_3.0_43650-0415_1x04_P3.00mm_Vertical",
    PH4="Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical",
    PH5="Connector_JST:JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical",
    PH6="Connector_JST:JST_PH_B6B-PH-K_1x06_P2.00mm_Vertical",
    IDC10="Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical",
    XT60="Connector_AMASS:AMASS_XT60-M_1x02_P7.20mm_Vertical",  # male on the board: the live harness side is female
    XT30="Connector_AMASS:AMASS_XT30U-F_1x02_P5.0mm_Vertical",
    ATO="Fuse:Fuseholder_Blade_ATO_Littelfuse_Pudenz_2_Pin",
    MINI="Fuse:Fuseholder_Blade_Mini_Keystone_3568",
    PTC="Fuse:Fuse_1812_4532Metric",
    L10="Inductor_SMD:L_Bourns_SRR1260",
    L47="Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm",
    HOLE="MountingHole:MountingHole_3.2mm_M3",
    T36="DAQ_2026:Teensy36_Module",
    T32="DAQ_2026:Teensy32_Module",
    # plug-in modules: socket footprints drawn from the vendor drawings (footprints.py)
    XTEND="DAQ_2026:XTend_900_Socket",
    GPS="DAQ_2026:Adafruit_Ultimate_GPS_Socket",
    BNO="DAQ_2026:Adafruit_BNO055_Socket",
    LT3501="Package_SO:HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP2.74x3.86mm",
)

BI, PI, PO, PA, IN, OUT, NCT = "bidirectional", "power_in", "power_out", "passive", "input", "output", "no_connect"


def teensy36():
    left = [(1, "GND", PI)] + [(i + 2, n, BI) for i, n in enumerate([
        "D0/RX1", "D1/TX1", "D2", "D3/CAN0TX", "D4/CAN0RX", "D5", "D6", "D7/RX3", "D8/TX3",
        "D9/RX2", "D10/TX2", "D11/MOSI0", "D12/MISO0"])] + [(15, "3.3V", PO)] + \
        [(i + 16, n, BI) for i, n in enumerate([
            "D24", "D25", "D26", "D27", "D28", "D29/CAN0TX_ALT", "D30/CAN0RX_ALT", "D31/RX4/A12", "D32/TX4/A13"])]
    right_td = [(48, "VIN", PI), (47, "AGND", PA), (46, "3.3V", PO)] + \
        [(45 - i, n, BI) for i, n in enumerate([
            "D23/A9", "D22/A8", "D21/A7", "D20/A6", "D19/A5/SCL0", "D18/A4/SDA0", "D17/A3",
            "D16/A2", "D15/A1", "D14/A0", "D13/LED"])] + [(34, "GND", PI), (33, "A22/DAC1", BI), (32, "A21/DAC0", BI)] + \
        [(31 - i, n, BI) for i, n in enumerate([
            "D39/A20", "D38/A19", "D37/A18", "D36/A17", "D35/A16", "D34/CAN1RX/A15", "D33/CAN1TX/A14"])]
    return make_box_symbol("Teensy3.6", left, right_td, width=40.64, ref="A",
                           footprint=FP["T36"], value="Teensy 3.6",
                           descr="PJRC Teensy 3.6 (MK66FX1M0, 180 MHz, 2x FlexCAN, SDIO microSD) on 2x24 sockets; "
                                 "header pad numbers follow DIP order",
                           datasheet="https://www.pjrc.com/teensy/card9a_rev1.pdf")


def teensy32():
    left = [(1, "GND", PI)] + [(i + 2, n, BI) for i, n in enumerate([
        "D0/RX1", "D1/TX1", "D2", "D3/CAN_TX", "D4/CAN_RX", "D5", "D6", "D7/RX3", "D8/TX3",
        "D9/RX2", "D10/TX2", "D11/MOSI", "D12/MISO"])]
    right_td = [(28, "VIN", PI), (27, "AGND", PA), (26, "3.3V", PO)] + \
        [(25 - i, n, BI) for i, n in enumerate([
            "D23/A9", "D22/A8", "D21/A7", "D20/A6", "D19/A5/SCL0", "D18/A4/SDA0", "D17/A3",
            "D16/A2", "D15/A1", "D14/A0", "D13/LED"])]
    return make_box_symbol("Teensy3.2", left, right_td, width=35.56, ref="A",
                           footprint=FP["T32"], value="Teensy 3.2",
                           descr="PJRC Teensy 3.2 (MK20DX256, 72 MHz, 1x FlexCAN) on 2x14 sockets; pad numbers as TSR_ES_WB_01",
                           datasheet="https://www.pjrc.com/teensy/card7a_rev1.pdf")


def xtend():
    # Pin numbers/names: Digi XTend RF Module User Guide 90000958 rev H (2016), "Pin signals" table
    left = [(1, "GND", PI), (2, "VCC", PI), (5, "DI", IN), (6, "DO", OUT), (7, "~{SHDN}", IN),
            (8, "GPI2/SLEEP", IN), (10, "GPI1/~{RTS}/CMD", IN)]
    right = [(3, "GPO2/RX_LED", OUT), (4, "TX_PWR", OUT), (9, "GPO1/~{CTS}/TX_EN", OUT), (11, "CONFIG/RSSI", BI)] + \
        [(n, f"RSVD{n}", NCT) for n in range(12, 21)]
    return make_box_symbol("XTend_900_OEM", left, right, width=30.48, ref="U", value="Digi XTend 900 MHz",
                           footprint=FP["XTEND"],
                           descr="Digi XTend 900 MHz 1 W OEM RF module, 20-pin 2 mm header (2x10 socket). Pins 1,2,5,6,7 "
                                 "as TSR Fig.17; all pin names/numbers per Digi XTend User Guide 90000958 rev H",
                           datasheet="https://www.digi.com/resources/documentation/digidocs/pdfs/90000958.pdf")


def gps():
    # Pin order: Adafruit Eagle board 'Adafruit Ultimate GPS.brd' (github.com/adafruit/Adafruit-Ultimate-GPS), 1x9 header
    left = [(8, "VIN", PI), (7, "GND", PI), (5, "TX", OUT), (6, "RX", IN)]
    right = [(1, "3.3V", PO), (2, "EN", IN), (3, "VBAT", PA), (4, "FIX", OUT), (9, "PPS", OUT)]
    return make_box_symbol("GPS_Breakout_MTK3339", left, right, width=25.4, ref="U", value="GPS breakout (MTK3339)",
                           footprint=FP["GPS"],
                           descr="Adafruit Ultimate GPS breakout (746, MTK3339; 4279 PA1616S has the same pinout) on 1x9 "
                                 "socket. 2018 schematic only says 'GPS Backpack' with GND/TX/RX/LED - part is a 2026 "
                                 "assumption. Pin order from Adafruit's board file",
                           datasheet="https://learn.adafruit.com/adafruit-ultimate-gps/pinouts")


def bno055():
    # Pin numbers: footprint pads, from Adafruit 'Adafruit BNO055.brd' (github.com/adafruit/Adafruit-BNO055-Breakout-PCB):
    # 6-pin row VIN 3VO GND SDA SCL RST = 1-6, 4-pin row PS0 PS1 INT ADR = 7-10
    left = [(1, "Vin", PI), (3, "GND", PI), (4, "SDA", BI), (5, "SCL", IN)]
    right = [(2, "3Vo", PO), (6, "~{RST}", IN), (9, "INT", OUT), (10, "ADR", IN), (7, "PS0", IN), (8, "PS1", IN)]
    return make_box_symbol("BNO055_Breakout", left, right, width=20.32, ref="U", value="BNO055 breakout",
                           footprint=FP["BNO"],
                           descr="Adafruit BNO055 absolute-orientation IMU breakout (2472, two header rows: 1x6 + 1x4) "
                                 "('AbsOrientIMU' in TSR Fig.17). Not the STEMMA QT version 4646",
                           datasheet="https://learn.adafruit.com/adafruit-bno055-absolute-orientation-sensor/pinouts")


def lt3501():
    left = [(1, "VIN1", PI), (10, "VIN2", PI), (15, "SHDN", IN), (16, "RT/SYNC", PA),
            (19, "SS/TRACK1", PA), (12, "SS/TRACK2", PA), (18, "VC1", PA), (13, "VC2", PA),
            (5, "PG1", OUT), (6, "PG2", OUT), (21, "GND(EP)", PI)]
    right = [(20, "BST1", PA), (2, "SW1", PO), (3, "IND1", PA), (4, "VOUT1", PO), (17, "FB1", IN), None,
             (11, "BST2", PA), (9, "SW2", PO), (8, "IND2", PA), (7, "VOUT2", PO), (14, "FB2", IN)]
    # Pin numbers/names checked against the LT3501 datasheet rev D (LT 0612), FE20 (CB) package, pin 21 = exposed pad GND
    return make_box_symbol("LT3501", left, right, width=25.4, ref="U", value="LT3501EFE",
                           footprint=FP["LT3501"],
                           descr="LT3501 dual 3 A step-down, FE20 TSSOP with exposed pad (pin 21 = GND). Pinout as the "
                                 "2018 Altium symbol, checked against the ADI/LTC datasheet rev D",
                           datasheet="https://www.analog.com/en/products/lt3501.html")


class Board(Sheet):
    """Sheet with auto-numbered references and part helpers."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.cnt = {}

    def ref(self, p):
        self.cnt[p] = self.cnt.get(p, 0) + 1
        return f"{p}{self.cnt[p]}"

    # horizontal two-pin parts (pin1 left)
    def R(self, val, x, y, a, b, src="2026", mpn="", fp=None):
        r = self.ref("R")
        self.add("Device:R", r, val, x, y, {"1": a, "2": b}, r=90, fp=fp or FP["R"], src=src, mpn=mpn)
        return r

    def Cv(self, val, x, y, a, b="GND", src="2026", fp=None, pol=False):
        """vertical capacitor, pin1 top"""
        r = self.ref("C")
        if pol:
            self.add("Device:C_Polarized", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["CP8"], src=src)
        else:
            self.add("Device:C", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["C"], src=src)
        return r

    def Rv(self, val, x, y, a, b, src="2026", fp=None):
        r = self.ref("R")
        self.add("Device:R", r, val, x, y, {"1": a, "2": b}, fp=fp or FP["R"], src=src)
        return r

    def Lh(self, val, x, y, a, b, src="2026", fp=None, mpn=""):
        r = self.ref("L")
        self.add("Device:L", r, val, x, y, {"1": a, "2": b}, r=90, fp=fp or FP["L10"], src=src, mpn=mpn)
        return r

    def D(self, sym, val, x, y, k, a, r=180, fp=None, src="2026", mpn=""):
        """diode; r=180: anode left, cathode right. r=270: cathode top (vertical clamp)"""
        ref = self.ref("D")
        self.add(sym, ref, val, x, y, {"1": k, "2": a}, r=r, fp=fp, src=src, mpn=mpn)
        return ref

    def LED(self, x, y, sig, label, color="green", src="2026"):
        """sig -> 1k -> LED -> GND, laid out horizontally"""
        self.R("1k", x, y, sig, "~" + sig + "_A", src=src)
        ref = self.ref("D")
        # LED symbol: pin1 K, pin2 A ; r=180 puts A left, K right
        self.add("Device:LED", ref, f"{label} ({color})", x + g(5), y, {"1": "GND", "2": "~" + sig + "_A"}, r=180,
                 fp=FP["LED"], src=src)
        return ref

    def divider(self, x, y, top, mid, rtop, rbot, cval=None, src="2026"):
        """top -[rtop]- mid ; mid -[rbot]- GND ; optional cap mid-GND. (x,y) = rtop centre"""
        self.R(rtop, x, y, top, mid, src=src)
        nx = x + 6.35
        self.Rv(rbot, nx, y + 6.35, "~", "GND", src=src)
        if cval:
            self.wire(nx, y, nx + 10.16, y)
            self.Cv(cval, nx + 10.16, y + 6.35, "~", src=src)

    def hole(self, x, y):
        ref = self.ref("H")
        self.add("Mechanical:MountingHole", ref, "M3", x, y, {}, fp=FP["HOLE"], src="2026")

    def flags(self, nets, x, y, dx=g(5)):
        for i, n in enumerate(nets):
            self.pwr_flag(n, x + i * dx, y)
