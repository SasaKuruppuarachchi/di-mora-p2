"""Project footprints: Teensy 3.2 / 3.6 as socketed modules (DIP-style pad numbering)."""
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


def write(d):
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "Teensy32_Module.kicad_mod"), "w") as f:
        f.write(teensy("Teensy32_Module", 14, 35.56,
                       "PJRC Teensy 3.2 on 2x14 2.54 mm sockets, rows 15.24 mm apart; pad n = DIP order "
                       "(1 = GND next to USB, 28 = VIN)"))
    with open(os.path.join(d, "Teensy36_Module.kicad_mod"), "w") as f:
        f.write(teensy("Teensy36_Module", 24, 60.96,
                       "PJRC Teensy 3.6 on 2x24 2.54 mm sockets (long edges only), rows 15.24 mm apart; "
                       "pad n = DIP order (1 = GND next to USB, 48 = VIN)"))


if __name__ == "__main__":
    write(sys.argv[1])
