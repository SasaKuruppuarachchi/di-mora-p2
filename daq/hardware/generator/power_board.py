import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parts import *  # noqa

OUT = sys.argv[1]
S2018 = "2018 TSR work.pdf Fig.27 (PDF p.35) TSR_ES_MB_01_Pwr"

b = Board("power-management-board", "Power Management Board (TSR_ES_MB_01_Pwr, 2026 reconstruction)", paper="A3",
          rev="R1-2026",
          comments=["DI-MORA P2 DAQ, 2026 reconstruction, K.A.S. Kuruppuarachchi",
                    "From TSR_ES_MB_01_Pwr (27/9/2017), TSR work.pdf Fig.27; original files lost",
                    "2018: a sheet of the main board. 2026: own board, harness J4 -> main J_PWR",
                    "NOT the original design: see daq/hardware/README.md"])
b.add_custom(lt3501())

# ------------------------------------------------------------- inputs + current sense
b.box(g(4), g(6), g(78), g(48), "1. Battery / alternator inputs, ACS713 current sensing (30 A path)")
b.add("Connector_Generic:Conn_01x02", "J1", "BATTERY (XT60)", g(12), g(14), {"1": "GND", "2": "VBAT_RAW"},
      fp=FP["XT60"], src=S2018 + " P1 BatINPUT")
b.add("Connector_Generic:Conn_01x02", "J2", "ALTERNATOR (XT60)", g(12), g(32), {"1": "GND", "2": "ALT_IN"},
      fp=FP["XT60"], src=S2018 + " P3 Alternator")
b.add("Sensor_Current:ACS713xLCTR-30A", "U1", "ACS713ELCTR-30A-T", g(34), g(16), {
    1: "ALT_IN", 2: "ALT_IN", 3: "VBAT_RAW", 4: "VBAT_RAW", 8: "+5VA", 5: "GND", 7: "ALT_CURRENT", 6: "ALT_FILT"},
    src=S2018 + " UP1 ACS713 (alternator / charging current); 30 A grade 2026")
b.add("Sensor_Current:ACS713xLCTR-30A", "U2", "ACS713ELCTR-30A-T", g(34), g(36), {
    1: "VBAT_RAW", 2: "VBAT_RAW", 3: "VLOAD", 4: "VLOAD", 8: "+5VA", 5: "GND", 7: "TOT_CURRENT", 6: "TOT_FILT"},
    src=S2018 + " UP2 ACS713 (total circuit current); 30 A grade 2026")
b.Cv("100n", g(52), g(14), "ALT_FILT", src=S2018 + " C7")
b.Cv("100n", g(57), g(14), "TOT_FILT", src=S2018 + " C8")
b.Cv("100n", g(62), g(14), "+5VA")
b.Cv("100n", g(67), g(14), "+5VA")
b.text("FILTER cap 100 nF (2018 value): ~1 kHz bandwidth.\nIP+/IP- carry battery current: 2 oz copper,\n"
       "short wide pours, XT60 on both ends.", g(48), g(22))
b.text("ALT_IN -> U1 -> battery node -> U2 -> VLOAD (all loads)", g(48), g(30))

# ------------------------------------------------------------- outputs
b.box(g(80), g(6), g(162), g(26), "2. Fused outputs, power LEDs, ERC flags")
b.add("Device:Fuse", "F1", "15A ATO", g(94), g(12), {"1": "VLOAD", "2": "ECU_12V"}, r=90, fp=FP["ATO"],
      src="2026 (2018 'ECUout' P2 was unfused)")
b.add("Connector_Generic:Conn_01x02", "J3", "ECU OUT (XT30)", g(112), g(12), {"1": "GND", "2": "ECU_12V"},
      fp=FP["XT30"], src=S2018 + " P2 ECUout")
b.add("Device:Fuse", "F2", "3A mini", g(94), g(22), {"1": "VLOAD", "2": "VFUSED"}, r=90, fp=FP["MINI"],
      src="2026 electronics branch fuse")
b.text("ECU (Haltech Elite 1500) has its own\nloom fusing; F1 protects this board.", g(122), g(9))

# ------------------------------------------------------------- reverse + TVS + LC
b.box(g(80), g(28), g(162), g(52), "3. Reverse-polarity P-FET, TVS, 12 V LC filter (12VFIL)")
b.add("Transistor_FET:AO3401A", "Q1", "AO3401A", g(92), g(40), {"D": "VFUSED", "S": "VPROT", "G": "Q1_G"},
      r=0, src="2026 reverse-polarity ideal diode")
b.Rv("100k", g(84), g(44), "Q1_G", "GND")
b.add("Diode:BZX84Cxx", b.ref("D"), "BZX84C10", g(98), g(43), {"3": "VPROT", "1": "Q1_G", "2": None}, r=270,
      fp=FP["SOT23"], src="2026 Vgs clamp (SOT-23: 1 A, 3 K)")
b.D("Device:D_TVS", "SMBJ16CA", g(105), g(43), "VPROT", "GND", r=270, fp=FP["SMB"], src="2026")
b.Cv("100u 25V", g(111), g(43), "VPROT", pol=True, src=S2018 + " C1")
b.Cv("10u 25V", g(116), g(43), "VPROT", fp=FP["C1206"], src=S2018 + " C2")
b.Cv("10u 25V", g(121), g(43), "VPROT", fp=FP["C1206"], src=S2018 + " C3")
b.Lh("10uH 3A", g(130), g(36), "VPROT", "+12V", src=S2018 + " L1", fp=FP["L10"])
b.Cv("100p", g(140), g(43), "+12V", src=S2018 + " C4")
b.Cv("10u 25V", g(145), g(43), "+12V", fp=FP["C1206"], src=S2018 + " C5")
b.Cv("100u 25V", g(150), g(43), "+12V", pol=True, src=S2018 + " C6")
b.text("+12V = 12VFIL in 2018", g(138), g(31))

# ------------------------------------------------------------- LT3501
b.box(g(4), g(54), g(110), g(100), "4. LT3501 dual 3 A buck: VOUT1 = 3.3 V, VOUT2 = 5 V")
b.add("LT3501", "U3", "LT3501EFE", g(42), g(76), {
    1: "+12V", 10: "+12V", 15: "LT_SHDN", 16: "LT_RT", 19: "SS1", 12: "SS2", 18: "VC1", 13: "VC2",
    5: None, 6: None, 21: "GND",
    20: "BST1", 2: "SW1", 3: "IND1", 4: "+3V3", 17: "FB1",
    11: "BST2", 9: "SW2", 8: "IND2", 7: "+5V", 14: "FB2"}, custom=True, fp=FP["LT3501"],
    src=S2018 + " B1 LT3501EFE#PBF")
b.R("100k", g(12), g(58), "+12V", "LT_SHDN")
b.Rv("10k", g(8), g(66), "LT_RT", "GND", src=S2018 + " R4")
b.Cv("100n", g(12), g(66), "SS1", src=S2018 + " C17")
b.Cv("100n", g(16), g(66), "SS2", src=S2018 + " C19")
for i, (vc, x) in enumerate([("VC1", 6), ("VC2", 18)]):
    b.Rv("10k", g(x), g(89), vc, f"~{vc}Z", src=S2018 + (" R6" if i == 0 else " R7"))
    b.Cv("1n", g(x), g(89) + 12.7, f"~{vc}Z", src="2026 (2018: 0.1uF)")
    b.Cv("22p", g(x + 5), g(89), vc, src="2026 (2018: 0.1uF)")
# channel outputs
for i, (ch, out, rtop, y) in enumerate([("1", "+3V3", "31.6k", 60), ("2", "+5V", "52.3k", 79)]):
    b.add("Device:C", b.ref("C"), "100n", g(66), g(y), {"1": f"SW{ch}", "2": f"BST{ch}"}, r=90, fp=FP["C"],
          src=S2018 + (" C18" if ch == "1" else " C21"))
    b.D("Device:D_Schottky", "BAT54W", g(77), g(y), f"BST{ch}", out, fp=FP["SOD123"],
        src="2026 (2018: 10TQ040)")
    b.D("Diode:B340A" if False else "Device:D_Schottky", "B340A", g(66), g(y + 7), f"SW{ch}", "GND", r=270,
        fp=FP["SMA"], src="2026 (2018: 10TQ040 TO-220)")
    b.Lh("4.7uH", g(76), g(y + 6), f"SW{ch}", f"IND{ch}", src=S2018 + (" L3" if ch == "1" else " L4"),
         fp=FP["L47"])
    b.divider(g(87), g(y + 1), out, f"FB{ch}", rtop, "10k")
    b.Cv("100u 10V", g(98), g(y + 7), out, pol=True, fp=FP["CP63"], src=S2018 + (" C10" if ch == "1" else " C14"))
    b.Cv("10u", g(103), g(y + 7), out, fp=FP["C1206"])
    b.Cv("100n", g(107), g(y + 7), out, src=S2018 + (" C11" if ch == "1" else " C15"))
b.text("FB: VOUT = 0.8 V x (1 + Rtop/10k) -> 3.33 V / 4.98 V (2018 drew 10k/10k).\n"
       "Pinout (incl. IND = sense-resistor input from L, VOUT = its output) checked: LT3501 datasheet rev D.\n"
       "2018 had 10 mH(?) post-filter chokes L2/L5 on the outputs - omitted.", g(28), g(93))

# ------------------------------------------------------------- LDO analog rails
b.box(g(112), g(58), g(162), g(78), "5. LT1084 linear analog rails (5VA for ACS713)")
b.add("Regulator_Linear:LT1084-5.0", "U4", "LT1084CT-5", g(124), g(63), {"3": "+12V", "2": "+5VA", "1": "GND"},
      fp=FP["TO220"], src=S2018 + " U2")
b.add("Regulator_Linear:LT1084-3.3", "U5", "LT1084CT-3.3", g(124), g(72), {"3": "+12V", "2": "+3.3VA", "1": "GND"},
      fp=FP["TO220"], src=S2018 + " U1")
b.Cv("100u", g(137), g(67), "+5VA", pol=True, fp=FP["CP63"], src=S2018 + " C25")
b.Cv("100u", g(142), g(67), "+3.3VA", pol=True, fp=FP["CP63"], src=S2018 + " C23")
b.add("Connector_Generic:Conn_01x03", "J6", "Analog rails (XH-3)", g(155), g(66),
      {"1": "+5VA", "2": "+3.3VA", "3": "GND"}, fp="Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical")

# ------------------------------------------------------------- harness, relay, leds
b.box(g(112), g(80), g(162), g(98), "6. Harness to main board, alternator relay driver")
b.add("Connector_Generic:Conn_02x05_Odd_Even", "J4", "To main J_PWR (IDC 2x5)", g(124), g(87), {
    1: "+12V", 2: "+12V", 3: "+5V", 4: "+5V", 5: "+3V3", 6: "GND", 7: "GND", 8: "ALT_CURRENT",
    9: "TOT_CURRENT", 10: "ALT_CUT"}, fp=FP["IDC10"], src="2026 (pinout in daq/spec/pinmap.yaml)")
b.R("100R", g(140), g(84), "ALT_CUT", "Q2_G")
b.Rv("100k", g(146), g(92), "Q2_G", "GND")
b.add("Transistor_FET:AO3400A", "Q2", "AO3400A", g(154), g(90), {"G": "Q2_G", "S": "GND", "D": "RELAY_K"},
      src="2026 (implements TSR p.43 'cut alternator load')")
b.add("Connector_Generic:Conn_01x02", "J5", "ALT relay coil", g(157), g(82),
      {"1": "+12V", "2": "RELAY_K"}, fp=FP["MF2"], src="2026")
b.D("Diode:SS14", "SS14", g(134), g(96), "+12V", "RELAY_K", fp=FP["SMA"], src="2026 flyback")

b.LED(g(124), g(17), "+5V", "5V", "green")
b.LED(g(124), g(22), "+3V3", "3V3", "green")
for i in range(4):
    b.hole(g(52 + 5 * i), g(44))
b.flags(["GND", "+12V"], g(146), g(15), dx=g(7))
b.Cv("10u 25V", g(156), g(43), "+12V", fp=FP["C1206"],
     src="2026 (layout: local LT3501 input cap, one 10u at each VIN pin; C9 serves VIN1)")

b.write(OUT)
