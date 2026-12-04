# TSR tyre thermal: AMG8833 Grid-EYE tyre-temperature prototype (Team SHARK Racing, 2017-18)

This is prototype code for the **tyre-temperature channel of the wheel/upright sensor boards** on **DI-MORA P2**,
Team SHARK Racing's Formula Student car (University of Moratuwa, FSUK 2018). It has two parts:

* **firmware/**: Arduino sketches that read a **Panasonic AMG8833 Grid-EYE** (8x8 thermopile array, I2C, 10 Hz),
  show a thresholded heat map and the average temperature on a small OLED, and stream each frame over serial as CSV.
* **viewer/**: a **Processing** sketch that receives the frames and upsamples them 16x with **bicubic
  interpolation**, so the coarse 8x8 image becomes a readable temperature profile.

> **Status: archival prototype (Nov 2017 - Feb 2018).** It was bench-tested on a hand, not on a tyre. The production
> wheel board (Teensy 3.2 on the car's CAN bus) was designed and photographed, but its firmware and PCB files were
> **not** found in the backup.

| Sensor test (2017) | Raw 8x8 view | Bicubic x16 view |
|---|---|---|
| ![hand](docs/img/2017_gridEYE_hand_test.png) | ![raw](docs/img/2017_viewer_8x8_raw.png) | ![bicubic](docs/img/2017_viewer_bicubic_smooth.png) |

## Why tyre temperature

From the 2018 electrical-system report: each upright carries a sensor board that measures **wheel speed** (Cherry
GS101201 Hall sensor), **suspension position**, **tyre temperature** (AMG8833) and **brake-disc temperature** (TI
TMP006), and publishes them on the CAN bus. The temperature spread across the tread (inner, middle, outer) is used to
tune camber and pressure. Brake-disc temperature helps detect fade and set brake bias.

![Wheel board PCB (TSR_V3_WheelBoard)](docs/img/2018_wheelboard_pcb_TSR_V3.png)

*TSR_V3_WheelBoard layout (Teensy 3.2, CAN). Image taken from the 2018 report; the design files are not in this
repository.*

More report images: [wheel-board enclosure](docs/img/2018_wheelboard_enclosure.png), [finished sensor hub](docs/img/2018_sensor_hub.png), [bicubic view with grid](docs/img/2017_viewer_bicubic_grid.png).

## How it works

```mermaid
flowchart LR
  S["AMG8833<br/>8x8 thermopiles, I2C"] --> MCU["Arduino-compatible MCU<br/>(sketch: AMG8833_WithPross)"]
  MCU --> OLED["SSD1325 / SSD1306 OLED<br/>threshold dots + Tavg"]
  MCU -->|"115200 baud CSV, 'N' per frame"| P["Processing viewer<br/>CCInterpolator (bicubic x16)"]
  P --> V["HSB heat map + average temp"]
```

The bicubic step fits a Catmull-Rom patch through each 4x4 neighbourhood of sensor pixels, with edge pixels
replicated. It caches the 16 coefficients per cell and evaluates them on a 16x16 sub-grid. To try it without a sensor:

```
python3 tools/bicubic_demo.py docs/img/bicubic_demo.png
```

![demo](docs/img/bicubic_demo.png)

## Files

| Path | Date | Notes |
|---|---|---|
| `firmware/AMG8833_example/` | 2017-11-13 | First test: OLED dots plus a text dump (not viewer-compatible) |
| `firmware/AMG8833_WithPross/` | 2018-02-01 | SSD1325 OLED and CSV stream for the viewer |
| `firmware/AMG8833_WithProssTiny/` | 2018-02-01 | Same, for an SSD1306 OLED |
| `viewer/sketch_8x8pixels/` | 2017-11-16 to 2017-12-12 | Processing viewer (bicubic) |
| `tools/bicubic_demo.py` | 2026 | Python port of the viewer's interpolation, for documentation |
| `docs/code-review.md` | 2026 | Build notes, known bugs, suitability for tyres |

### Building

* **Firmware:** needs `AMG8833.h`, which was not in the backup. Use the **Adafruit_AMG88xx** library instead
  (`begin()` / `readPixels()`). Also needs Adafruit_GFX plus Adafruit_SSD1306 or Adafruit_SSD1325. See
  [code review](docs/code-review.md).
* **Viewer:** Processing 3 or 4 with the Serial library. Change `"COM3"` to your port, and replace
  `loadFont("EuroStyleNormal-48.vlw")` with `createFont("SansSerif", 48)`. The original .vlw font (a rasterised
  commercial typeface) is not included.

## Known limitations

The AMG8833's measurement range (0-80 C) is marginal for hot slicks. The 8x8 resolution means interpolation smooths
the image but adds no detail. The viewer also has a corner-indexing bug and no protection against partial frames.
Details are in [`docs/code-review.md`](docs/code-review.md).

## Licence

Code: **MIT**, see the top-level [`LICENSE`](../../../LICENSE) and [`LICENSES/MIT.txt`](../../../LICENSES/MIT.txt).
Documentation and images: **CC-BY-4.0**. The bicubic coefficient formulas follow Paul Breeuwsma's public "Cubic
interpolation" example and should stay credited to him (see [`docs/code-review.md`](docs/code-review.md)).
Images in `docs/img/` come from the 2018 Team SHARK Racing report (credit: Team SHARK Racing).

The 2017-18 sources in `firmware/` and `viewer/` are kept exactly as they were found; the 2026 additions are this
README, `docs/` and `tools/bicubic_demo.py`. A 2026 reconstruction of the whole DAQ lives in [`../../`](../../).

## Credits

Sasanka Kuruppuarachchi (Chief Electrical & Systems Engineer), Team SHARK Racing 2017-18, University of Moratuwa.
