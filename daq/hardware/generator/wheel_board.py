import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts import *  # noqa

OUT = sys.argv[1]
S2018 = "2018 TSR work.pdf Fig.19 (PDF p.30) TSR_ES_WB_01"

b = Board("wheel-sensor-board", "Wheel Sensor Board (TSR_ES_WB, 2026 reconstruction)", paper="A3", rev="R1-2026",
          comments=["DI-MORA P2 DAQ, 2026 reconstruction, K.A.S. Kuruppuarachchi",
                    "From TSR_ES_WB_01 (1/11/2017), TSR work.pdf Fig.19; original files lost",
                    "One per upright, CAN1 (aux). Pins: daq/spec/pinmap.yaml",
                    "NOT the original design: see daq/hardware/README.md"])
b.add_custom(teensy32())

# ---------------------------------------------------------------- power
b.box(g(4), g(6), g(118), g(34), "1. Harness, protection, 12 V LC filter, 5 V LDO")
b.add("Connector_Generic:Conn_01x04", "J1", "CAN1 + 12V in (Micro-Fit 4)", g(14), g(14),
      {"1": "CAN_L", "2": "CAN_H", "3": "GND", "4": "+12V_IN"}, fp=FP["MF4"], src="2018 P3 'CAN' (pin order 2026, = main board P4/P5)")
b.add("Connector_Generic:Conn_01x04", "J2", "CAN1 + 12V daisy-chain out", g(14), g(26),
      {"1": "CAN_L", "2": "CAN_H", "3": "GND", "4": "+12V_IN"}, fp=FP["MF4"], src="2026")
b.D("Diode:SS14", "SS14", g(30), g(13), "12V_PROT", "+12V_IN", fp=FP["SMA"], src="2026 reverse polarity")
b.D("Device:D_TVS", "SMBJ16CA", g(38), g(19), "12V_PROT", "GND", r=270, fp=FP["SMB"], src="2026")
b.Cv("100u 25V", g(44), g(19), "12V_PROT", pol=True, fp=FP["CP63"], src=S2018 + " C6")
b.Cv("10u 25V", g(49), g(19), "12V_PROT", fp=FP["C1206"], src=S2018 + " C5")
b.Cv("100p", g(54), g(19), "12V_PROT", src=S2018 + " C4")
b.Lh("10uH", g(61), g(13), "12V_PROT", "+12V", src=S2018 + " L1", fp=FP["L47"])
b.Cv("100u 25V", g(69), g(19), "+12V", pol=True, fp=FP["CP63"], src=S2018 + " C1")
b.Cv("10u 25V", g(74), g(19), "+12V", fp=FP["C1206"], src=S2018 + " C2")
b.Cv("10u 25V", g(79), g(19), "+12V", fp=FP["C1206"], src=S2018 + " C3")
b.add("Regulator_Linear:LT1084-5.0", "U1", "LT1084CT-5", g(90), g(14), {"3": "+12V", "2": "+5V", "1": "GND"},
      fp=FP["TO220"], src=S2018 + " U2 (was net 5VA)")
b.Cv("100u 10V", g(101), g(19), "+5V", pol=True, fp=FP["CP63"], src=S2018 + " C25")
b.Cv("100n", g(106), g(19), "+5V")
b.D("Diode:MBR0520", "MBR0520", g(96), g(29), "VIN_T32", "+5V", fp=FP["SOD123"], src="2026 (VIN/VUSB isolation)")
b.text("Cut the VIN-VUSB pad link on the Teensy 3.2:\nMBR0520 keeps USB 5 V off the 12 V-derived rail.", g(34), g(27))

# ------------------------------------------------------------- damper
b.box(g(120), g(6), g(162), g(34), "5. Damper position (pot / LVDT, ratiometric)")
b.add("Connector_Generic:Conn_01x03", "J4", "Damper pot (Micro-Fit 3)", g(130), g(14),
      {"1": "+3.3VA", "2": "DAMPER_WIPER", "3": "GND"}, fp=FP["MF3"], src="2018 'SD_OUT' header signal; 3V3 excitation 2026")
b.R("1k", g(140), g(14), "DAMPER_WIPER", "DAMPER_ADC")
b.Cv("1u", g(148), g(18), "DAMPER_ADC")
b.add("Diode:BAT54S", b.ref("D"), "BAT54S", g(150), g(28), {"1": "GND", "2": "+3V3", "3": "DAMPER_ADC"},
      fp=FP["SOT23"], src="2026 ADC clamp")
b.R("10R", g(130), g(27), "+3V3", "+3.3VA")
b.Cv("10u", g(140), g(30), "+3.3VA", fp=FP["C1206"])
b.text("RC 1k / 1uF: fc ~ 160 Hz", g(145), g(9))

# ------------------------------------------------------------- CAN
b.box(g(4), g(36), g(56), g(70), "2. CAN1 transceiver (3.3 V logic)")
b.add("Interface_CAN_LIN:MCP2562-E-SN", "U2", "MCP2562-E/SN", g(22), g(50),
      {"TXD": "CAN_TXD", "RXD": "CAN_RXD", "Vio": "+3V3", "STBY": "CAN_STBY", "VDD": "+5V", "VSS": "GND",
       "CANH": "CAN_H", "CANL": "CAN_L"}, src="2026 (2018 used MCP2551-I/SN: TXD VIH=3.5 V is above Teensy 3.3 V logic)")
b.Rv("10k", g(10), g(64), "CAN_STBY", "GND")
b.Cv("100n", g(30), g(64), "+5V")
b.Cv("100n", g(35), g(64), "+3V3")
b.add("Jumper:SolderJumper_2_Open", "JP1", "TERM (far-end node only)", g(44), g(46), {"1": "CAN_H", "2": "CAN_TERM"},
      fp=FP["SJ"], src="2026 (2018 drew 1k across CANH/CANL)")
b.R("120R", g(44), g(55), "CAN_TERM", "CAN_L")

# ------------------------------------------------------------- MCU
b.box(g(58), g(36), g(118), g(76), "3. Teensy 3.2")
b.add("Teensy3.2", "A1", "Teensy 3.2", g(88), g(54), {
    1: "GND", 2: None, 3: None, 4: "WS_SIG", 5: "CAN_TXD", 6: "CAN_RXD", 7: "CAN_STBY", 8: "LED_STATUS",
    9: None, 10: None, 11: None, 12: None, 13: "BOARD_ID0", 14: "BOARD_ID1",
    28: "VIN_T32", 27: "GND", 26: "+3V3", 25: None, 24: "AMG_INT", 23: "AUX_A7", 22: "AUX_A6",
    21: "I2C_SCL", 20: "I2C_SDA", 19: None, 18: "AUX_A2", 17: "AUX_A1", 16: "DAMPER_ADC", 15: None},
    custom=True, fp=FP["T32"], src="2018 MCU choice (TSR p.16-17); pin use per daq/spec/pinmap.yaml")
b.text("Teensy 3.3V pin is the 3V3 source (~100 mA budget).\nPins: daq/spec/pinmap.yaml (wheel_sensor_board).",
       g(60), g(71))

# ------------------------------------------------------------- I2C sensors
b.box(g(120), g(36), g(162), g(76), "6. I2C: AMG8833 tyre camera + brake-disc IR")
b.R("4.7k", g(128), g(42), "+3V3", "I2C_SDA")
b.R("4.7k", g(128), g(46), "+3V3", "I2C_SCL")
b.R("10k", g(128), g(50), "+3V3", "AMG_INT")
b.add("Connector_Generic:Conn_01x05", "J5", "AMG8833 Grid-EYE (JST-PH 5)", g(150), g(46),
      {"1": "+3V3", "2": "GND", "3": "I2C_SDA", "4": "I2C_SCL", "5": "AMG_INT"}, fp=FP["PH5"],
      src="2018 sensor AMG8833 (TSR Table 3); 2018 header P2 had SDA/SCL on pins 16/17")
b.add("Connector_Generic:Conn_01x04", "J6", "Brake IR: TMP007 / MLX90614 (JST-PH 4)", g(150), g(63),
      {"1": "+3V3", "2": "GND", "3": "I2C_SDA", "4": "I2C_SCL"}, fp=FP["PH4"],
      src="2018 U4 TMP007 on pins 18/19 (TSR Fig.19); MLX90614 option 2026")
b.text("Addresses: AMG8833 0x69, TMP007 0x40 (MLX90614 0x5A)", g(122), g(72))

# ------------------------------------------------------------- wheel speed
b.box(g(4), g(72), g(56), g(100), "4. Wheel speed: Cherry GS101201 Hall (open collector)")
b.add("Connector_Generic:Conn_01x03", "J3", "Hall sensor (Micro-Fit 3)", g(12), g(86),
      {"1": "+5V", "2": "WS_IN", "3": "GND"}, fp=FP["MF3"], src="2018 sensor (TSR Table 3); connector 2026")
b.Rv("4.7k", g(22), g(81), "+5V", "WS_IN")
b.R("1k", g(28), g(87), "WS_IN", "WS_FILT")
b.Cv("1n", g(34), g(92), "WS_FILT")
b.add("74xGxx:74LVC1G17", "U3", "74LVC1G17", g(45), g(87), {"2": "WS_FILT", "4": "WS_SIG", "5": "+3V3", "3": "GND"},
      fp=FP["SOT235"], src="2026 (2018: sensor straight to pin 2)")
b.Cv("100n", g(52), g(94), "+3V3")
b.text("Pull-up to 5 V for noise margin on the upright harness;\n74LVC1G17 inputs are 5 V tolerant. RC 1k/1nF.", g(5), g(96))

# ------------------------------------------------------------- aux / id / leds
b.box(g(58), g(78), g(118), g(100), "7. Aux analog, board ID, LEDs, mounting")
b.add("Connector_Generic:Conn_01x06", "J7", "AIO aux analog (JST-PH 6)", g(68), g(86),
      {"1": "+3.3VA", "2": "AUX_A1", "3": "AUX_A2", "4": "AUX_A6", "5": "AUX_A7", "6": "GND"}, fp=FP["PH6"],
      src="2018 P1 'AIO' (TSR Fig.19); 2018 supplied 5VA, changed to 3.3VA for the 3.3 V ADC")
b.add("Jumper:SolderJumper_2_Open", "JP2", "ID0", g(84), g(83), {"1": "BOARD_ID0", "2": "GND"}, fp=FP["SJ"])
b.add("Jumper:SolderJumper_2_Open", "JP3", "ID1", g(84), g(89), {"1": "BOARD_ID1", "2": "GND"}, fp=FP["SJ"])
b.LED(g(100), g(83), "LED_STATUS", "STATUS", "green")
b.LED(g(100), g(89), "+3V3", "PWR", "red")
b.hole(g(98), g(95))
b.hole(g(103), g(95))
b.hole(g(108), g(95))
b.hole(g(113), g(95))
b.text("ID jumpers: none = FL, ID0 = FR, ID1 = RL, both = RR", g(60), g(97))

# ------------------------------------------------------------- flags
b.box(g(120), g(78), g(162), g(92), "Power flags (ERC)")
b.flags(["GND", "+12V", "+3.3VA", "VIN_T32"], g(126), g(84), dx=g(8))

nets = b.write(OUT)
