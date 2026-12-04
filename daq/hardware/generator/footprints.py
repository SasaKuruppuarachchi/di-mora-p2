"""Project footprints: Teensy 3.2 / 3.6 as socketed modules (DIP-style pad numbering)."""
import os
import sys
import uuid


def teensy(name, n, length, descr):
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
           f'\t(property "Reference" "REF**" (at 0 {top - 1.5:.2f} 0) (layer "F.SilkS") (uuid "{uuid.uuid4()}") '
           '(effects (font (size 1 1) (thickness 0.15))))',
           f'\t(property "Value" "{name}" (at 0 {bot + 1.5:.2f} 0) (layer "F.Fab") (uuid "{uuid.uuid4()}") '
           '(effects (font (size 1 1) (thickness 0.15))))',
           '\t(attr through_hole)']

    def line(x1, y1, x2, y2, layer, wdt):
        out.append(f'\t(fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width {wdt}) (type solid)) '
                   f'(layer "{layer}") (uuid "{uuid.uuid4()}"))')

    def rect(x1, y1, x2, y2, layer, wdt):
        line(x1, y1, x2, y1, layer, wdt)
        line(x2, y1, x2, y2, layer, wdt)
        line(x2, y2, x1, y2, layer, wdt)
        line(x1, y2, x1, y1, layer, wdt)
    rect(-w / 2, top, w / 2, bot, "F.SilkS", 0.12)
    rect(-w / 2, top, w / 2, bot, "F.Fab", 0.1)
    rect(-w / 2 - 0.5, top - 0.5, w / 2 + 0.5, bot + 0.5, "F.CrtYd", 0.05)
    # USB connector end marker
    rect(-4, top - 1.2, 4, top + 4.0, "F.SilkS", 0.12)
    out.append(f'\t(fp_text user "USB" (at 0 {top + 2:.2f} 0) (layer "F.SilkS") (uuid "{uuid.uuid4()}") '
               '(effects (font (size 1 1) (thickness 0.15))))')
    for num, x, y, shape in pads:
        out.append(f'\t(pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size 1.7 1.7) (drill 1.0) '
                   f'(layers "*.Cu" "*.Mask") (remove_unused_layers no) (uuid "{uuid.uuid4()}"))')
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
