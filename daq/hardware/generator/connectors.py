"""Write <board>/connectors.yaml: harness connector pinouts for the harness design.

Pin -> net comes from the exported netlist (so it always matches the schematic).
Part numbers, ratings and design currents are listed here.
Usage: connectors.py <board-dir>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kinet import read_netlist, pin_nets  # noqa: E402

MF = "Molex Micro-Fit 3.0"
MF_RATING = 5.0      # A per contact, 43030 crimp on 18-20 AWG (Molex derates for 24 AWG)
PH_RATING = 2.0      # JST PH, 24 AWG
XH_RATING = 3.0      # JST XH, 22 AWG
IDC_RATING = 1.0     # 2.54 mm IDC header + 28 AWG ribbon, per conductor

CAN4 = {  # pinout shared by every CAN node connector (pinmap.yaml can_connector_pinout)
    "1": ("CAN low", 0.1), "2": ("CAN high", 0.1), "3": ("ground / node supply return", 1.1),
    "4": ("+12 V node supply (fed through the 1.1 A PTC F1 on the main board)", 1.1)}

META = {
    "wheel-sensor-board": dict(
        mcu="Teensy 3.2", instances="4 (FL, FR, RL, RR)",
        conns={
            "J1": dict(function="CAN1 + 12 V in (from main board or previous wheel board)",
                       part=f"{MF} 43650-0415, 1x4, 3.00 mm, vertical THT",
                       mating="Molex 43645-0400 receptacle + 43030-0001 crimp (20-24 AWG)", rating=MF_RATING,
                       pins=CAN4),
            "J2": dict(function="CAN1 + 12 V daisy-chain out (same pinout as J1, pins wired 1:1)",
                       part=f"{MF} 43650-0415, 1x4, 3.00 mm, vertical THT",
                       mating="Molex 43645-0400 receptacle + 43030-0001 crimp", rating=MF_RATING, pins=CAN4),
            "J3": dict(function="Wheel-speed Hall sensor Cherry GS101201 (open collector, 4.7k pull-up on board)",
                       part=f"{MF} 43650-0315, 1x3, 3.00 mm, vertical THT",
                       mating="Molex 43645-0300 receptacle + 43030-0001 crimp", rating=MF_RATING,
                       pins={"1": ("+5 V sensor supply", 0.03), "2": ("Hall output (open collector)", 0.005),
                             "3": ("ground", 0.03)}),
            "J4": dict(function="Damper position potentiometer / LVDT, ratiometric 3.3 V excitation",
                       part=f"{MF} 43650-0315, 1x3, 3.00 mm, vertical THT",
                       mating="Molex 43645-0300 receptacle + 43030-0001 crimp", rating=MF_RATING,
                       pins={"1": ("+3.3 V analog excitation (10R from +3V3)", 0.01), "2": ("wiper", 0.001),
                             "3": ("ground", 0.01)}),
            "J5": dict(function="Grid-EYE tyre-temperature camera (I2C 0x69; AMG8834 pod, 2018: AMG8833)",
                       part="JST PH B5B-PH-K-S, 1x5, 2.00 mm, vertical THT",
                       mating="JST PHR-5 + SPH-002T-P0.5S crimp (24-30 AWG)", rating=PH_RATING,
                       pins={"1": ("+3.3 V", 0.01), "2": ("ground", 0.01), "3": ("I2C SDA", 0.003),
                             "4": ("I2C SCL", 0.003), "5": ("Grid-EYE INT (open drain, 10k pull-up)", 0.001)}),
            "J6": dict(function="Brake-disc IR sensor TMP007 (0x40) or MLX90614 (0x5A), I2C",
                       part="JST PH B4B-PH-K-S, 1x4, 2.00 mm, vertical THT",
                       mating="JST PHR-4 + SPH-002T-P0.5S crimp", rating=PH_RATING,
                       pins={"1": ("+3.3 V", 0.003), "2": ("ground", 0.003), "3": ("I2C SDA", 0.003),
                             "4": ("I2C SCL", 0.003)}),
            "J7": dict(function="AIO auxiliary analog inputs (A1, A2, A6, A7), 0-3.3 V",
                       part="JST PH B6B-PH-K-S, 1x6, 2.00 mm, vertical THT",
                       mating="JST PHR-6 + SPH-002T-P0.5S crimp", rating=PH_RATING,
                       pins={"1": ("+3.3 V analog supply (shared with J4, 10R source)", 0.03),
                             "2": ("analog in A1 (Teensy pin 15)", 0.001), "3": ("analog in A2 (pin 16)", 0.001),
                             "4": ("analog in A6 (pin 20)", 0.001), "5": ("analog in A7 (pin 21)", 0.001),
                             "6": ("ground", 0.03)}),
        }),
    "main-control-board": dict(
        mcu="Teensy 3.6", instances="1",
        conns={
            "J1": dict(function="CAN0: ECU bus (Haltech Elite 1500). 120R termination on JP1",
                       part=f"{MF} 43650-0415, 1x4, 3.00 mm, vertical THT",
                       mating="Molex 43645-0400 receptacle + 43030-0001 crimp", rating=MF_RATING, pins=CAN4),
            "J2": dict(function="CAN1: aux bus (dash, ETC, gear control, 4x wheel boards). 120R termination on JP2",
                       part=f"{MF} 43650-0415, 1x4, 3.00 mm, vertical THT",
                       mating="Molex 43645-0400 receptacle + 43030-0001 crimp", rating=MF_RATING, pins=CAN4),
            "J3": dict(function="J_PWR from power-management board J4 (straight-through ribbon, pin n to pin n)",
                       part="2x5 IDC box header, 2.54 mm, vertical THT (e.g. Wurth 61201021621)",
                       mating="2x5 IDC socket (e.g. 3M 89110-0101) + 1.27 mm 28 AWG ribbon", rating=IDC_RATING,
                       pins={"1": ("+12 V filtered (12VFIL)", 0.6), "2": ("+12 V filtered (12VFIL)", 0.6),
                             "3": ("+5 V (XTend TX peak ~0.8 A)", 0.5), "4": ("+5 V", 0.5),
                             "5": ("+3.3 V (CAN transceivers, LEDs)", 0.1), "6": ("ground", 1.0), "7": ("ground", 1.0),
                             "8": ("ALT_CURRENT analog 0.5-4.5 V (ACS713)", 0.001),
                             "9": ("TOT_CURRENT analog 0.5-4.5 V (ACS713)", 0.001),
                             "10": ("ALT_CUT 3.3 V logic out, high = open alternator relay", 0.001)}),
        }),
    "power-management-board": dict(
        mcu="none", instances="1",
        conns={
            "J1": dict(function="Battery input (Antigravity AG-801). Through U1/U2 current paths",
                       part="AMASS XT60PB-M (XT60 male, vertical PCB). Harness side: XT60-F (female)",
                       mating="AMASS XT60H-F with 12 AWG", rating=30.0,
                       pins={"1": ("battery - (GND). Pin 1 = - as marked on the KiCad AMASS footprints; check the housing", 30.0), "2": ("battery + (VBAT_RAW)", 30.0)}),
            "J2": dict(function="Alternator / charging input, measured by U1 (ALT_CURRENT)",
                       part="AMASS XT60PB-M (XT60 male, vertical PCB). Harness side: XT60-F (female)",
                       mating="AMASS XT60H-F with 12 AWG", rating=30.0,
                       pins={"1": ("ground (-), pin 1 as on J1", 30.0), "2": ("alternator + (ALT_IN)", 30.0)}),
            "J3": dict(function="ECU supply out (Haltech Elite 1500), fused 15 A (F1)",
                       part="AMASS XT30UPB-F (XT30 female, vertical PCB)",
                       mating="AMASS XT30U-M with 14-16 AWG", rating=15.0,
                       pins={"1": ("ground (-), pin 1 as on J1", 15.0), "2": ("+12 V ECU (after F1 15 A)", 15.0)}),
            "J4": dict(function="To main board J3 J_PWR (straight-through ribbon, pin n to pin n)",
                       part="2x5 IDC box header, 2.54 mm, vertical THT (e.g. Wurth 61201021621)",
                       mating="2x5 IDC socket (e.g. 3M 89110-0101) + 1.27 mm 28 AWG ribbon", rating=IDC_RATING,
                       pins={"1": ("+12 V filtered (12VFIL)", 0.6), "2": ("+12 V filtered (12VFIL)", 0.6),
                             "3": ("+5 V (LT3501 ch2)", 0.5), "4": ("+5 V", 0.5), "5": ("+3.3 V (LT3501 ch1)", 0.1),
                             "6": ("ground", 1.0), "7": ("ground", 1.0),
                             "8": ("ALT_CURRENT analog out", 0.001), "9": ("TOT_CURRENT analog out", 0.001),
                             "10": ("ALT_CUT logic in (100R + 100k to AO3400A gate)", 0.001)}),
            "J5": dict(function="External alternator-cut relay coil (low-side switched by Q2, SS14 flyback on board)",
                       part=f"{MF} 43650-0215, 1x2, 3.00 mm, vertical THT",
                       mating="Molex 43645-0200 receptacle + 43030-0001 crimp", rating=MF_RATING,
                       pins={"1": ("+12 V filtered to relay coil", 0.25), "2": ("relay coil low side (Q2 drain)", 0.25)}),
            "J6": dict(function="Linear analog rails out (5VA, 3.3VA) for external sensors",
                       part="JST XH B3B-XH-A, 1x3, 2.50 mm, vertical THT",
                       mating="JST XHP-3 + SXH-001T-P0.6 crimp", rating=XH_RATING,
                       pins={"1": ("+5 V analog (LT1084-5, also feeds U1/U2 on board; TO-220 without heatsink: 0.1 A max)", 0.1),
                             "2": ("+3.3 V analog (LT1084-3.3, 0.1 A max: 0.9 W in the LDO)", 0.1), "3": ("ground", 0.2)}),
        }),
}


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(bdir):
    board = os.path.basename(os.path.normpath(bdir))
    comps, nets = read_netlist(os.path.join(bdir, "exports", board + ".net"))
    pn = pin_nets(nets)
    m = META[board]
    out = [f"# {board}: harness connector pinout. GENERATED by daq/hardware/generator/connectors.py",
           "# from exports/" + board + ".net (pin -> net) plus the part data in connectors.py. Do not edit by hand.",
           "# net = KiCad net name (leading slash of local labels removed). max_current_a = design worst case on that contact; rating_a = connector per-contact rating.",
           "# 2026 reconstruction: connector types are 2026 choices (see README Provenance).",
           f"board: {board}", f"mcu: {q(m['mcu'])}", f"instances: {q(m['instances'])}", "connectors:"]
    for ref, c in m["conns"].items():
        if ref not in comps:
            raise SystemExit(f"{board}: {ref} not in netlist")
        out += [f"  {ref}:", f"    function: {q(c['function'])}", f"    value: {q(comps[ref]['value'])}",
                f"    footprint: {q(comps[ref]['footprint'])}", f"    part_number: {q(c['part'])}",
                f"    mating: {q(c['mating'])}", f"    rating_a: {c['rating']}", "    pins:"]
        npins = sorted({p for (r, p) in pn if r == ref}, key=int)
        if sorted(npins, key=int) != sorted(c["pins"], key=int):
            raise SystemExit(f"{board} {ref}: pins {npins} vs metadata {list(c['pins'])}")
        for p in npins:
            sig, imax = c["pins"][p]
            if imax > c["rating"]:
                raise SystemExit(f"{board} {ref}.{p}: {imax} A above rating")
            out.append(f"      {p}: {{net: {q(pn[(ref, p)].lstrip('/'))}, signal: {q(sig)}, max_current_a: {imax}}}")
    with open(os.path.join(bdir, "connectors.yaml"), "w") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
