"""Project footprints: Teensy 3.2 / 3.6 (DIP-style pad numbering) and the main-board plug-in modules
(XTend, GPS, BNO055) as socketed modules.

  footprints.py <dir.pretty> [name ...]   writes the named footprints (all if none given)
"""
import os
import sys
import uuid


def teensy(name, n, length, descr):
    ns = uuid.uuid5(uuid.NAMESPACE_URL, "di-mora-p2/daq/fp/" + name)
    cnt = [0]

    def u():
        cnt[0] += 1
        return uuid.uuid5(ns, str(cnt[0]))
    pitch, row = 2.54, 15.24
    w = 17.78
    x0 = -row / 2
    y0 = -(n - 1) * pitch / 2
    pads = []
    for i in range(n):
        y = y0 + i * pitch
        shape = "rect" if i == 0 else "circle"
        pads.append((i + 1, x0, y, shape))
        pads.append((2 * n - i, -x0, y, "circle"))
    top = y0 - pitch / 2 - (length - n * pitch) / 2 - 0.0
    top = -length / 2
    bot = length / 2
    out = [f'(footprint "{name}"', '\t(version 20241229)', '\t(generator "daq_fpgen")', '\t(generator_version "9.0")',
           '\t(layer "F.Cu")', f'\t(descr "{descr}")', '\t(tags "Teensy PJRC module socket")',
           f'\t(property "Reference" "REF**" (at {x0:.2f} {y0 - pitch / 2 - 1.6:.2f} 0) (layer "F.SilkS") (uuid "{u()}") '
           '(effects (font (size 1 1) (thickness 0.15))))',
           f'\t(property "Value" "{name}" (at 0 {bot + 1.5:.2f} 0) (layer "F.Fab") (uuid "{u()}") '
           '(effects (font (size 1 1) (thickness 0.15))))',
           '\t(attr through_hole)']

    def line(x1, y1, x2, y2, layer, wdt):
        out.append(f'\t(fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width {wdt}) (type solid)) '
                   f'(layer "{layer}") (uuid "{u()}"))')

    def rect(x1, y1, x2, y2, layer, wdt):
        line(x1, y1, x2, y1, layer, wdt)
        line(x2, y1, x2, y2, layer, wdt)
        line(x2, y2, x1, y2, layer, wdt)
        line(x1, y2, x1, y1, layer, wdt)
    # Module outline on Fab only. Courtyard and silk cover the two socket rows, so low-profile SMD
    # parts (< 5 mm, the socket height) may sit between the rows under the module.
    rect(-w / 2, top, w / 2, bot, "F.Fab", 0.1)
    rect(-4, top, 4, top + 5.0, "F.Fab", 0.1)
    ry0, ry1 = y0 - pitch / 2, y0 + (n - 1) * pitch + pitch / 2
    for sx in (x0, -x0):
        rect(sx - 1.27, ry0, sx + 1.27, ry1, "F.SilkS", 0.12)
        rect(sx - 1.6, ry0 - 0.35, sx + 1.6, ry1 + 0.35, "F.CrtYd", 0.05)
    line(x0 - 1.27, ry0 - 0.5, x0 + 1.27, ry0 - 0.5, "F.SilkS", 0.12)   # pin-1 bar
    out.append(f'\t(fp_text user "USB" (at 0 {ry0 + 0.2:.2f} 0) (layer "F.Fab") (uuid "{u()}") '
               '(effects (font (size 1 1) (thickness 0.15))))')
    for num, x, y, shape in pads:
        out.append(f'\t(pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size 1.7 1.7) (drill 1.0) '
                   f'(layers "*.Cu" "*.Mask") (remove_unused_layers no) (uuid "{u()}"))')
    out.append('\t(embedded_fonts no)')
    out.append(')')
    return "\n".join(out) + "\n"


class Mod:
    """Small writer for the plug-in module footprints (socket pads, F.Fab body, courtyard on the sockets)."""

    def __init__(self, name, descr, tags):
        ns = uuid.uuid5(uuid.NAMESPACE_URL, "di-mora-p2/daq/fp/" + name)
        self.cnt = 0
        self.u = lambda: (setattr(self, "cnt", self.cnt + 1), uuid.uuid5(ns, str(self.cnt)))[1]
        self.name = name
        self.out = [f'(footprint "{name}"', '\t(version 20241229)', '\t(generator "daq_fpgen")',
                    '\t(generator_version "9.0")', '\t(layer "F.Cu")', f'\t(descr "{descr}")', f'\t(tags "{tags}")']

    def props(self, rx, ry, vx, vy):
        self.out += [f'\t(property "Reference" "REF**" (at {rx:.2f} {ry:.2f} 0) (layer "F.SilkS") (uuid "{self.u()}") '
                     '(effects (font (size 1 1) (thickness 0.15))))',
                     f'\t(property "Value" "{self.name}" (at {vx:.2f} {vy:.2f} 0) (layer "F.Fab") (uuid "{self.u()}") '
                     '(effects (font (size 1 1) (thickness 0.15))))', '\t(attr through_hole)']

    def line(self, x1, y1, x2, y2, layer, w):
        self.out.append(f'\t(fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width {w}) (type solid)) '
                        f'(layer "{layer}") (uuid "{self.u()}"))')

    def rect(self, x1, y1, x2, y2, layer, w):
        self.line(x1, y1, x2, y1, layer, w)
        self.line(x2, y1, x2, y2, layer, w)
        self.line(x2, y2, x1, y2, layer, w)
        self.line(x1, y2, x1, y1, layer, w)

    def circle(self, x, y, r, layer="F.Fab", w=0.1):
        self.out.append(f'\t(fp_circle (center {x:.3f} {y:.3f}) (end {x + r:.3f} {y:.3f}) (stroke (width {w}) (type solid)) '
                        f'(fill no) (layer "{layer}") (uuid "{self.u()}"))')

    def text(self, s, x, y, size=1.0, layer="F.Fab"):
        self.out.append(f'\t(fp_text user "{s}" (at {x:.3f} {y:.3f} 0) (layer "{layer}") (uuid "{self.u()}") '
                        f'(effects (font (size {size} {size}) (thickness {size * 0.15:.2f}))))')

    def strip(self, pads, pad, drill, pitch):
        """socket strip: pads = [(num, x, y)] on one row or a 2-row block; silk + courtyard around it"""
        xs = [x for _, x, _ in pads]
        ys = [y for _, _, y in pads]
        h = pitch / 2
        self.rect(min(xs) - h, min(ys) - h, max(xs) + h, max(ys) + h, "F.SilkS", 0.12)
        self.rect(min(xs) - h - 0.35, min(ys) - h - 0.35, max(xs) + h + 0.35, max(ys) + h + 0.35, "F.CrtYd", 0.05)
        for num, x, y in pads:
            shape = "rect" if num == 1 else "circle"
            self.out.append(f'\t(pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size {pad} {pad}) (drill {drill}) '
                            f'(layers "*.Cu" "*.Mask") (remove_unused_layers no) (uuid "{self.u()}"))')

    def done(self):
        return "\n".join(self.out + ['\t(embedded_fonts no)', ')']) + "\n"


def xtend():
    """Digi XTend 900 MHz OEM module on a 2x10 2 mm socket (module shield side down, header pins down).
    Digi XTend RF Module User Guide 90000958 rev H, 'Mechanical drawings' and 'Pin signals': board 37.0 x 61.0 mm,
    4x 3.3 mm holes 4.0 mm from the edges, header rows 3.0 / 5.0 mm from the edge opposite the RF connector,
    pin 1 column 9.5 mm from the side edge, odd pins in the row next to the edge.
    Drawn as seen from above (TOP view of the drawing turned 90 deg clockwise): header on the left,
    RF connector on the right, pin 1 at the bottom. Socket numbering mirrors a header (as KiCad PinSocket)."""
    m = Mod("XTend_900_Socket",
            "Digi XTend 900 MHz OEM RF module on a 2x10 2.00 mm socket. Module 61.0 x 37.0 mm, from the Digi XTend "
            "User Guide 90000958 rev H mechanical drawing; pin numbers as its Pin signals table",
            "Digi XTend 900MHz module socket")
    # module frame: x 0..61 (RF connector at x = 61), y 0..37; pin 1 at (3.0, 27.5)
    x0, y0 = 3.0, 27.5
    pads = []
    for i in range(10):
        pads.append((2 * i + 1, 3.0 - x0, 27.5 - 2 * i - y0))
        pads.append((2 * i + 2, 5.0 - x0, 27.5 - 2 * i - y0))
    m.props(-x0 + 3.0, -y0 - 1.6, 30.5 - x0, 39.0 - y0)
    m.rect(-x0, -y0, 61.0 - x0, 37.0 - y0, "F.Fab", 0.1)
    for hx, hy in ((4, 4), (57, 4), (4, 33), (57, 33)):
        m.circle(hx - x0, hy - y0, 1.65)
    m.rect(61.0 - x0, 18.49 - 3.2 - y0, 61.0 + 9.0 - x0, 18.49 + 3.2 - y0, "F.Fab", 0.1)   # RPSMA, approx.
    m.text("XTend 900 (pins down)", 30.5 - x0, 18.5 - y0)
    m.text("RPSMA", 66.0 - x0, 18.49 - y0, 0.8)
    m.strip(pads, 1.35, 0.8, 2.0)
    m.line(-2.0 - 0.5, 1.0, -2.0 - 0.5, -1.0, "F.SilkS", 0.12)   # pin-1 mark
    return m.done()


def gps():
    """Adafruit Ultimate GPS breakout (746, MTK3339; 4279 is the PA1616S successor on the same board) on a 1x9
    2.54 mm socket. Adafruit-Ultimate-GPS 'Adafruit Ultimate GPS.brd': board 25.40 x 34.29 mm, header along a
    25.4 mm edge, pad centres 2.03 mm from it, pins 3.3V EN VBAT FIX TX RX GND VIN PPS from left (top view).
    Drawn as seen from above: header vertical on the right, pin 1 (3.3V) at the bottom, antenna/body to the left."""
    m = Mod("Adafruit_Ultimate_GPS_Socket",
            "Adafruit Ultimate GPS breakout (746 / 4279) on a 1x9 2.54 mm socket. Board 25.4 x 34.29 mm and header "
            "position from Adafruit's Eagle board file (github.com/adafruit/Adafruit-Ultimate-GPS)",
            "Adafruit GPS MTK3339 PA1616S module socket")
    pads = [(k, 0.0, -2.54 * (k - 1)) for k in range(1, 10)]
    m.props(0, 4.2, -15.1, -24.4)
    m.rect(-34.29 + 2.032, -22.86, 2.032, 2.54, "F.Fab", 0.1)
    m.circle(-34.29 + 2.032 + 2.54, 0.0, 1.25)          # 2.5 mm holes, 2.54 mm from the far edge
    m.circle(-34.29 + 2.032 + 2.54, -20.32, 1.25)
    m.text("GPS (antenna up)", -15.1, -10.16)
    m.strip(pads, 1.7, 1.0, 2.54)
    m.line(-1.27, 1.77, 1.27, 1.77, "F.SilkS", 0.12)
    return m.done()


def bno055():
    """Adafruit BNO055 breakout (product 2472, the original version) on a 1x6 + 1x4 2.54 mm socket pair.
    Adafruit-BNO055-Breakout-PCB 'Adafruit BNO055.brd': board 26.67 x 20.32 mm; 6-pin row VIN 3VO GND SDA SCL RST
    1.27 mm from one long edge, 4-pin row PS0 PS1 INT ADR 1.27 mm from the other, rows 17.78 mm apart, PS0 above
    3VO. Drawn as seen from above (component side up). Pads 1-6 = 6-pin row, 7-10 = PS0, PS1, INT, ADR.
    Not for the STEMMA QT version (4646), whose pin order differs."""
    m = Mod("Adafruit_BNO055_Socket",
            "Adafruit BNO055 breakout (2472) on 1x6 + 1x4 2.54 mm sockets, rows 17.78 mm apart. Board 26.67 x 20.32 mm "
            "and pad positions from Adafruit's Eagle board file (github.com/adafruit/Adafruit-BNO055-Breakout-PCB). "
            "Not for the STEMMA QT version 4646",
            "Adafruit BNO055 IMU module socket")
    row6 = [(k, 2.54 * (k - 1), 0.0) for k in range(1, 7)]
    row4 = [(7 + k, 2.54 * (k + 1), -17.78) for k in range(4)]
    m.props(-3.6, 0.0, 6.35, 3.0)
    m.rect(-6.985, -19.05, 19.685, 1.27, "F.Fab", 0.1)
    for hx, hy in ((2.54, 2.54), (2.54, 17.78), (24.13, 2.54), (24.13, 17.78)):
        m.circle(hx - 6.985, 1.27 - hy, 1.25)
    m.text("BNO055 (2472)", 6.35, -8.9)
    m.strip(row6, 1.7, 1.0, 2.54)
    m.strip(row4, 1.7, 1.0, 2.54)
    m.line(-1.77, -1.27, -1.77, 1.27, "F.SilkS", 0.12)
    return m.done()


FOOTPRINTS = {
    "Teensy32_Module": lambda: teensy("Teensy32_Module", 14, 35.56,
                                      "PJRC Teensy 3.2 on 2x14 2.54 mm sockets, rows 15.24 mm apart; pad n = DIP order "
                                      "(1 = GND next to USB, 28 = VIN)"),
    "Teensy36_Module": lambda: teensy("Teensy36_Module", 24, 60.96,
                                      "PJRC Teensy 3.6 on 2x24 2.54 mm sockets (long edges only), rows 15.24 mm apart; "
                                      "pad n = DIP order (1 = GND next to USB, 48 = VIN)"),
    "XTend_900_Socket": xtend,
    "Adafruit_Ultimate_GPS_Socket": gps,
    "Adafruit_BNO055_Socket": bno055,
}


def write(d, names=None):
    os.makedirs(d, exist_ok=True)
    for n in names or FOOTPRINTS:
        with open(os.path.join(d, n + ".kicad_mod"), "w") as f:
            f.write(FOOTPRINTS[n]())


if __name__ == "__main__":
    write(sys.argv[1], sys.argv[2:])
