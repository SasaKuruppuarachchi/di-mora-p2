# DAQ: original 2017-18 material

Only one piece of the 2018 DAQ software was recovered:

| Folder | What | Status |
|---|---|---|
| [`tyre-thermal/`](tyre-thermal/) | AMG8833 Grid-EYE tyre-temperature prototype: Arduino sketches (OLED + serial CSV) and a Processing viewer with bicubic upsampling (Nov 2017 - Feb 2018) | Original code, unchanged, with 2026 review notes in `tyre-thermal/docs/code-review.md` |

Not recovered: the main control board firmware (Teensy 3.6), the wheel-board firmware (Teensy 3.2), the CAN code,
the power-board files and the C# "TSR MINI DAQ Logger". Their schematic and PCB images from the 2018 report are in
[`../../docs/architecture.md`](../../docs/architecture.md).

The 2017-18 code in this folder is MIT-licensed (see the top-level [`LICENSE`](../../LICENSE)).
