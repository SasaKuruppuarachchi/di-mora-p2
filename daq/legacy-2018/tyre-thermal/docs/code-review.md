# Code review (2026) of the 2017-18 sources

The sources in this repository are unchanged from the backup. This document lists what they do, what is needed to
build them, and the problems found while reading them.

## Firmware (`firmware/*.ino`)

**What it does.** The firmware initialises an SSD1325 (`AMG8833_example`, `AMG8833_WithPross`) or SSD1306
(`AMG8833_WithProssTiny`) OLED on hardware SPI (CS 5, DC 2, RST 6; SCK/MOSI on 13/11) and shows a "TeamSHARK
Racing / UOM" splash. It then reads the AMG8833 Grid-EYE (8x8 thermopile array, I2C) in a loop:

* It draws one dot per pixel on the OLED. Only pixels above a threshold (28 C) are drawn, with the dot radius scaled
  from temperature.
* It shows the average temperature ("Tavg").
* It streams the frame over USB serial at 115200 baud:

```
t00,t01,...,t07,\n      <- 8 lines of 8 comma-terminated floats (deg C), row by row
...
t70,...,t77,\n
N\r\n                   <- frame delimiter used by the Processing viewer (bufferUntil('N'))
```

`AMG8833_example` is the first test (13 Nov 2017). It prints integer "radius" values and the text "New data <avg>"
instead of the CSV frame, so the viewer cannot read it.

**Does it compile?** Not as-is:

1. **`AMG8833.h` is missing.** It is included with quotes, so Arduino expects it in the sketch folder, but it is not in
   the backup. The API it needs (`initialize()`, `readGrid(float[64])`, `readThermistor()`) belongs to a small
   third-party driver. The easiest fix is to switch to the maintained **Adafruit_AMG88xx** library (`begin()`,
   `readPixels(float*)`, `readThermistor()`). Check the pixel order and image orientation after switching.
2. **Display libraries.** The 3-argument `Adafruit_SSD1306(DC, RST, CS)` constructor is the legacy API. It is
   deprecated in Adafruit_SSD1306 2.x (use `Adafruit_SSD1306(128, 64, &SPI, DC, RST, CS)` and
   `begin(SSD1306_SWITCHCAPVCC)`). Adafruit_SSD1325 is an old, unmaintained library. The `BLACK`/`WHITE` names still
   work through compatibility defines.
3. The target board is not recorded. The pin choices fit an Arduino Uno/Nano or a Teensy 3.x (both use 11/13 for
   SPI). The 2018 report says the production wheel board used a Teensy 3.2 on CAN.

**Minor issues.** `message[]` is built but never used; `element_count`, `OLED_CLK` and `OLED_MOSI` are unused; the
OLED average is the previous frame's value; `map()` truncates the float temperature to `long` (harmless here).

## Viewer (`viewer/sketch_8x8pixels/*.pde`, Processing 3)

**What it does.** The viewer opens the serial port, splits each frame at `N`, and parses 64 comma-separated values
into `data[8][8]`. It upsamples the frame with a **cached bicubic (Catmull-Rom) interpolator** (`CCInterpolator`,
scale x16) and draws the result as coloured squares. The hue runs from blue at `MINTEMP` (28 C) to red at `MAXTEMP`
(34 C). The average temperature is shown in large text. Showing `7*scale+1` pixels per axis is deliberate: it
displays exactly the span between the first and last sensor pixel, without the extrapolated edge.
`tools/bicubic_demo.py` is a Python port of the same algorithm that can be run without a sensor.

**Does it run?** Yes, with Processing 3/4 and its Serial library, once these are fixed:

1. **Serial port is hard-coded** as `"COM3"` (Windows). Choose it from `Serial.list()` or a command-line argument.
2. **Font file not included.** `loadFont("EuroStyleNormal-48.vlw")` needs `data/EuroStyleNormal-48.vlw`. That file is a
   rasterised copy of the commercial *Eurostile* typeface, so it was left out of this repository. Replace the call
   with `createFont("SansSerif", 48)`, or generate a .vlw from a freely licensed font.
3. **Corner bug in `cubicInterpolate()`.** In the two mixed corner cases, `data[7][0]` and `data[0][7]` are swapped:
   x < 0 with y > 7 should use `data[0][7]`, and x > 7 with y < 0 should use `data[7][0]`. Only the extreme corner
   cells are affected.
4. **No guard against partial frames.** If the stream starts mid-frame, `indexOf(',')` returns -1 and `substring()`
   throws. Processing then disables `serialEvent()`. Wrap the parse in `try/catch`, check that 64 values arrived, and
   handle `readStringUntil()` returning `null`.
5. **Slow start-up.** `setup()` runs a debug loop that prints all 16,384 interpolated test values and recomputes the
   coefficients on every iteration. Remove it.
6. `Matrix` is replaced in the serial thread while `draw()` reads it. This is benign in practice, but `synchronized`
   or a double buffer would be cleaner.
7. Unused code: `BicubicInterpolator`/`CubicInterpolator` (double-precision versions that the cached class
   replaces), `MovingAverage` (the 3-frame filter call is commented out), and the `GUI_BUILDER_DATA` folder of the G4P
   GUI-builder tool (not included here).

## Suitability for tyre temperature

* The AMG8833 is a **high-gain** part with a stated object range of **0-80 C**. Hot racing slicks can exceed that.
  The low-gain Grid-EYE variants (about -20 to 100 C) or a higher-resolution array such as the MLX90640 would suit
  production use better. The 2017 tests used a hand at about 28-34 C.
* With 8x8 pixels and a 60-degree field of view, mounting distance sets how many pixels cover the tread. That is why
  the bicubic view was useful for inner/middle/outer temperature profiles. The interpolation adds smoothness, not
  information.

## Secrets and personal information

None found: no credentials, keys, URLs, e-mail addresses or network code. Identifying strings are the splash text
`(C)SKcreations` / "TeamSHARK Racing" / "UOM" and the Windows port names (`COM3`). Report images in `docs/img` show a
hand and lab benches, but no faces.

## Provenance and licensing notes

* The cached bicubic coefficient formulas and the `CubicInterpolator`/`BicubicInterpolator` structure match the
  widely copied public example by **Paul Breeuwsma** ("Cubic interpolation", paulinternet.nl). Credit it, and check
  its terms before relicensing that file.
* `MovingAverage` is a generic snippet.
