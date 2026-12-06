"""Project footprints for the dashboard (2026 reconstruction).

* Teensy35_Module: Teensy 3.5 on 2x24 sockets (same outline and DIP-order pad numbering as the DAQ
  Teensy36_Module in daq/hardware/generator/footprints.py).
* OLED_2.42in_7pin: socket + outline for the generic 2.42 in 128x64 SSD1309 module (70.7 x 43.2 mm,
  7-pin header centred on the top edge). No manufacturer drawing exists for these generic modules, so the
  outline, header position and pin order stay VERIFY (see README, "Sources for the module parts").
* Adafruit_878_Backpack: 1x4 socket + outline of the Adafruit 0.56 in 4-digit 7-segment I2C backpack
  (PID 878). Outline, mounting holes and header pads from Adafruit's Eagle board file
  "Adafruit 0.56 7-Segment QT.brd" (github.com/adafruit/Adafruit-LED-Backpacks), mirrored to the display side.
usage: python3 -I footprints.py <dir.pretty>
"""
import os
import sys
import uuid


class FP:
    def __init__(self, name, descr, tags):
        self.ns = uuid.uuid5(uuid.NAMESPACE_URL, "di-mora-p2/hardware/dashboard/fp/" + name)
        self.cnt = 0
        self.name = name
        self.out = [f'(footprint "{name}"', '\t(version 20241229)', '\t(generator "dash_fpgen")',
                    '\t(generator_version "9.0")', '\t(layer "F.Cu")', f'\t(descr "{descr}")', f'\t(tags "{tags}")']

    def u(self):
        self.cnt += 1
        return uuid.uuid5(self.ns, str(self.cnt))

    def props(self, ref_y, val_y):
        self.out.append(f'\t(property "Reference" "REF**" (at 0 {ref_y:.2f} 0) (layer "F.SilkS") (uuid "{self.u()}") '
                        '(effects (font (size 1 1) (thickness 0.15))))')
        self.out.append(f'\t(property "Value" "{self.name}" (at 0 {val_y:.2f} 0) (layer "F.Fab") (uuid "{self.u()}") '
                        '(effects (font (size 1 1) (thickness 0.15))))')
        self.out.append('\t(attr through_hole)')

    def line(self, x1, y1, x2, y2, layer, w):
        self.out.append(f'\t(fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width {w}) (type solid)) '
                        f'(layer "{layer}") (uuid "{self.u()}"))')

    def rect(self, x1, y1, x2, y2, layer, w):
        self.line(x1, y1, x2, y1, layer, w)
        self.line(x2, y1, x2, y2, layer, w)
        self.line(x2, y2, x1, y2, layer, w)
        self.line(x1, y2, x1, y1, layer, w)

    def text(self, s, x, y, layer="F.SilkS", size=1.0):
        self.out.append(f'\t(fp_text user "{s}" (at {x:.2f} {y:.2f} 0) (layer "{layer}") (uuid "{self.u()}") '
                        f'(effects (font (size {size} {size}) (thickness {size * 0.15:.2f}))))')

    def pad(self, num, x, y, shape="circle", size=1.7, drill=1.0):
        self.out.append(f'\t(pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size {size} {size}) (drill {drill}) '
                        f'(layers "*.Cu" "*.Mask") (remove_unused_layers no) (uuid "{self.u()}"))')

    def model(self, path):
        self.out.append(f'\t(model "{path}" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')

    def text_out(self):
        return "\n".join(self.out + ['\t(embedded_fonts no)', ')']) + "\n"


def teensy35():
    n, length, pitch, row, w = 24, 60.96, 2.54, 15.24, 17.78
    f = FP("Teensy35_Module", "PJRC Teensy 3.5 on 2x24 2.54 mm sockets (long edges only), rows 15.24 mm apart; "
           "pad n = DIP order (1 = GND next to USB, 48 = VIN)", "Teensy PJRC module socket")
    top, bot = -length / 2, length / 2
    f.props(top - 1.5, bot + 1.5)
    f.rect(-w / 2, top, w / 2, bot, "F.SilkS", 0.12)
    f.rect(-w / 2, top, w / 2, bot, "F.Fab", 0.1)
    f.rect(-w / 2 - 0.5, top - 1.7, w / 2 + 0.5, bot + 0.5, "F.CrtYd", 0.05)
    f.rect(-4, top - 1.2, 4, top + 4.0, "F.SilkS", 0.12)
    f.text("USB", 0, top + 2)
    y0 = -(n - 1) * pitch / 2
    for i in range(n):
        y = y0 + i * pitch
        f.pad(i + 1, -row / 2, y, "rect" if i == 0 else "circle")
        f.pad(2 * n - i, row / 2, y)
    return f


def header_module(name, descr, tags, npins, labels, w, h, hdr_y, fab_window=None):
    """Module on a 1xN 2.54 mm socket. Origin = pad 1. Header centred on the module's width,
    hdr_y = distance of the pin row from the module's top edge."""
    f = FP(name, descr, tags)
    span = (npins - 1) * 2.54
    x0 = -(w - span) / 2          # module left edge relative to pad 1
    y0 = -hdr_y                   # module top edge
    f.props(y0 - 1.5, y0 + h + 1.5)
    f.rect(x0, y0, x0 + w, y0 + h, "F.Fab", 0.1)
    f.rect(x0, y0, x0 + w, y0 + h, "F.SilkS", 0.12)
    f.rect(x0 - 0.25, y0 - 0.25, x0 + w + 0.25, y0 + h + 0.25, "F.CrtYd", 0.05)
    if fab_window:
        wx, wy, ww, wh = fab_window
        f.rect(x0 + wx, y0 + wy, x0 + wx + ww, y0 + wy + wh, "F.Fab", 0.1)
    for i in range(npins):
        f.pad(i + 1, i * 2.54, 0, "rect" if i == 0 else "circle")
        f.text(labels[i], i * 2.54, 2.0, size=0.7)
    f.text("VERIFY PINOUT", x0 + w / 2, y0 + h / 2, layer="F.Fab", size=1.2)
    return f


def adafruit_878():
    """Adafruit PID 878 backpack seen from the display side (the side that faces the driver; the header pins
    leave the other side into the socket on this board). Eagle board (HT16K33 side up, origin = board centre):
    outline +/-25.019 x +/-13.335 mm, 4 holes (2.0 mm drill) at (+/-21.844, +/-11.43), header CN1 at y = +11.43
    (1.905 mm below the top edge), pads x = -3.556 C/SCL, -1.016 D/SDA, +1.524 -/GND, +4.064 +/VDD.
    Mirrored about the vertical axis for the display side: + at -4.064, - at -1.524, D at +1.016, C at +3.556.
    Footprint origin = pad 1 (+)."""
    w, h = 50.038, 26.67
    xs = [-4.064, -1.524, 1.016, 3.556]          # display-side x of pads 1..4 (+, -, D, C), board centre = 0
    y_hdr = -h / 2 + 1.905                       # header row, from the board centre (top edge = -h/2)
    f = FP("Adafruit_878_Backpack", "Adafruit 0.56 in 4-digit 7-segment display with HT16K33 I2C backpack (PID 878, "
           "50.04 x 26.67 mm) on a 1x4 2.54 mm socket, seen from the display side; pins + - D C; header 1.905 mm "
           "below the top edge, 0.254 mm right of centre. Source: Adafruit Eagle file 'Adafruit 0.56 7-Segment QT.brd'",
           "Adafruit 7-segment backpack HT16K33 878")
    ox, oy = -xs[0], -y_hdr                      # board centre relative to pad 1
    x0, y0 = ox - w / 2, oy - h / 2
    f.props(y0 - 1.5, y0 + h + 1.5)
    f.rect(x0, y0, x0 + w, y0 + h, "F.Fab", 0.1)
    f.rect(x0, y0, x0 + w, y0 + h, "F.SilkS", 0.12)
    f.rect(x0 - 0.25, y0 - 0.25, x0 + w + 0.25, y0 + h + 0.25, "F.CrtYd", 0.05)
    for hx in (-21.844, 21.844):                 # backpack mounting holes (2.0 mm), for reference only
        for hy in (-11.43, 11.43):
            cx, cy = ox + hx, oy + hy
            f.out.append(f'\t(fp_circle (center {cx:.3f} {cy:.3f}) (end {cx + 1.0:.3f} {cy:.3f}) (stroke (width 0.1) '
                         f'(type solid)) (fill no) (layer "F.Fab") (uuid "{f.u()}"))')
    for i, (x, lab) in enumerate(zip(xs, ["+", "-", "D", "C"])):
        f.pad(i + 1, x - xs[0], 0, "rect" if i == 0 else "circle")
        f.text(lab, x - xs[0], 2.0, size=0.7)
    f.text("PID 878 (display side)", ox, oy, layer="F.Fab", size=1.2)
    return f


def write(d):
    os.makedirs(d, exist_ok=True)
    mods = [
        teensy35(),
        header_module("OLED_2.42in_7pin", "2.42 in 128x64 SSD1309 OLED module (70.7 x 43.2 mm) on a 1x7 2.54 mm socket, "
                      "header centred on the top edge; I2C mode (DC=addr, CS low). Generic module, no manufacturer drawing: "
                      "VERIFY outline and pin order",
                      "OLED SSD1309 2.42 module", 7, ["GND", "VCC", "SCL", "SDA", "RES", "DC", "CS"],
                      70.7, 43.2, 2.5, fab_window=(5.0, 6.0, 60.7, 30.4)),
        adafruit_878(),
    ]
    for f in mods:
        with open(os.path.join(d, f.name + ".kicad_mod"), "w") as fh:
            fh.write(f.text_out())


if __name__ == "__main__":
    write(sys.argv[1])
